"""Agent core: ReAct loop with SSE streaming support."""

import json
import time
from typing import Any, Callable

from openai import OpenAI

from server.memory.store import MemoryStore
from server.tools.registry import ToolRegistry


class StreamEvent:
    """SSE event types."""
    THOUGHT = "thought"
    TOOL_CALL = "tool_call"
    TOOL_RESULT = "tool_result"
    FINAL = "final"
    DONE = "done"


class Agent:
    """ReAct agent with SSE streaming support."""

    def __init__(self, config: dict, tool_registry: ToolRegistry):
        llm_cfg = config["llm"]
        self.client = OpenAI(
            api_key=llm_cfg.get("api_key", ""),
            base_url=llm_cfg.get("base_url", None),
        )
        self.model = llm_cfg["model"]
        self.max_tokens = llm_cfg.get("max_tokens", 4096)
        self.temperature = llm_cfg.get("temperature", 0.7)
        self.max_iterations = config.get("agent", {}).get("max_tool_iterations", 10)

        self.system_prompt = config.get("agent", {}).get(
            "system_prompt",
            "You are a helpful assistant with access to tools. Use them when needed."
        )
        self.tool_registry = tool_registry

        self.memory_store = None
        self._memory_context = ""

        self.messages: list[dict] = []
        self.total_prompt_tokens = 0
        self.total_completion_tokens = 0

        # Stream callback: yields (event_type, data_dict)
        self._stream_callback: Callable | None = None

    def set_stream_callback(self, callback: Callable) -> None:
        """Set callback for streaming events."""
        self._stream_callback = callback

    def load_memory(self, store) -> None:
        """Attach a memory store to this agent instance."""
        self.memory_store = store

    def _emit(self, event_type: str, data: dict) -> None:
        """Emit a stream event."""
        if self._stream_callback:
            self._stream_callback(event_type, data)

    def chat(self, user_message: str, attachments: list[dict] | None = None) -> str:
        """Process a user message and return the assistant's response.

        Args:
            user_message: User's text message
            attachments: Optional list of attachments with base64 image data
        """
        # Build user message content (supports multimodal)
        if attachments:
            content_parts = [{"type": "text", "text": user_message}]
            for att in attachments:
                if att.get("type") == "image":
                    content_parts.append({
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:{att['mime']};base64,{att['data']}"
                        }
                    })
            user_content = content_parts
        else:
            user_content = user_message

        self.messages.append({"role": "user", "content": user_content})

        tool_defs = self.tool_registry.get_definitions()
        step = 0
        start_time = time.time()

        # Build system prompt with memory context
        system_content = self.system_prompt
        if self.memory_store and not self._memory_context:
            from server.memory.prompt_builder import build_memory_context
            self._memory_context = build_memory_context(self.memory_store, user_message)
        if self._memory_context:
            system_content += "\n" + self._memory_context

        for i in range(self.max_iterations):
            step += 1

            # Emit planning step at the start of each iteration
            if i == 0:
                self._emit(StreamEvent.THOUGHT, {
                    "step": step,
                    "content": "分析用户问题，规划解决步骤",
                    "type": "planning",
                    "label": "规划解决步骤"
                })

            response = self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "system", "content": system_content}] + self.messages,
                tools=tool_defs,
                max_tokens=self.max_tokens,
                temperature=self.temperature,
            )

            # Collect token usage
            usage = getattr(response, "usage", None)
            if usage:
                self.total_prompt_tokens += usage.prompt_tokens
                self.total_completion_tokens += usage.completion_tokens

            choice = response.choices[0]
            message = choice.message

            # If there are tool calls, execute them
            if message.tool_calls:
                # Emit tool decision step
                self._emit(StreamEvent.THOUGHT, {
                    "step": step,
                    "content": message.content or f"第{step}轮工具决策：需要调用工具获取更多信息",
                    "type": "tool_decision",
                    "label": f"第{step}轮工具决策"
                })

                assistant_msg = {"role": "assistant", "tool_calls": []}
                for tc in message.tool_calls:
                    assistant_msg["tool_calls"].append({
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.function.name,
                            "arguments": tc.function.arguments
                        },
                    })
                self.messages.append(assistant_msg)

                for tc in message.tool_calls:
                    name = tc.function.name
                    try:
                        args = json.loads(tc.function.arguments)
                    except json.JSONDecodeError:
                        args = {"_raw": tc.function.arguments}

                    # Emit tool call event
                    self._emit(StreamEvent.TOOL_CALL, {
                        "step": step,
                        "tool": name,
                        "params": args
                    })

                    result = self.tool_registry.execute(name, args)

                    self.messages.append({
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "content": str(result),
                    })

                    # Emit tool result event
                    self._emit(StreamEvent.TOOL_RESULT, {
                        "step": step,
                        "tool": name,
                        "result": str(result)[:1000]  # Limit result size in stream
                    })

                continue
            else:
                # No tool calls, this is the final response
                content = message.content or ""

                # Emit final summary step
                self._emit(StreamEvent.THOUGHT, {
                    "step": step,
                    "content": "信息收集完成，生成最终回答",
                    "type": "final_summary",
                    "label": "开始生成最终总结"
                })

                # Emit final response as streaming chunks
                for chunk in self._stream_text(content):
                    self._emit(StreamEvent.FINAL, {
                        "content": chunk
                    })

                self.messages.append({"role": "assistant", "content": content})

                # Emit done event with stats
                elapsed = time.time() - start_time
                self._emit(StreamEvent.DONE, {
                    "prompt": self.total_prompt_tokens,
                    "completion": self.total_completion_tokens,
                    "total": self.total_prompt_tokens + self.total_completion_tokens,
                    "elapsed_seconds": round(elapsed, 1),
                    "step_count": step
                })

                return content

        # Max iterations reached
        self._emit(StreamEvent.DONE, {
            "prompt": self.total_prompt_tokens,
            "completion": self.total_completion_tokens,
            "total": self.total_prompt_tokens + self.total_completion_tokens,
            "elapsed_seconds": round(time.time() - start_time, 1),
            "step_count": step
        })
        return "(Max iterations reached without a final response)"

    def _stream_text(self, text: str, chunk_size: int = 5) -> list[str]:
        """Split text into streaming chunks."""
        chunks = []
        for i in range(0, len(text), chunk_size):
            chunks.append(text[i:i + chunk_size])
        return chunks

    def get_token_stats(self) -> dict:
        """Return cumulative token usage stats."""
        return {
            "prompt": self.total_prompt_tokens,
            "completion": self.total_completion_tokens,
            "total": self.total_prompt_tokens + self.total_completion_tokens,
        }

    def reset(self) -> None:
        """Clear conversation history and stats."""
        self.messages = []
        self.total_prompt_tokens = 0
        self.total_completion_tokens = 0

    def get_history(self) -> list[dict]:
        """Return conversation history."""
        return list(self.messages)

    REFLECTION_PROMPT = """You are reviewing a conversation between a user and an AI assistant.
Extract any new learnings that should be remembered for future interactions.

Categories:
- **user**: User preferences, habits, or personal context
- **feedback**: Corrections or affirmations the user gave about the agent's behavior
- **skills**: New patterns or strategies that worked well
- **project**: Technical decisions or project-specific information discussed
- **reflection**: Self-assessment of what went well or poorly

Only extract information that is genuinely useful for future conversations.
Skip trivial or one-off details.

Return your findings as a JSON array:
[{"type": "...", "title": "...", "content": "...", "importance": 0.5, "keywords": ["..."]}]

If nothing worth remembering was found, return [].

Conversation:
{conversation_text}
"""

    def reflect_and_save_memories(self, user_message: str, assistant_response: str) -> list[str]:
        """After each turn, reflect on the conversation and save new memories."""
        if not self.memory_store:
            return []

        prompt = self.REFLECTION_PROMPT.format(
            conversation_text=f"User: {user_message}\nAssistant: {assistant_response}"
        )
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "system", "content": prompt}],
                max_tokens=1024,
                temperature=0.3,
            )
            text = response.choices[0].message.content or "[]"
            items = json.loads(text)
        except Exception:
            return []

        from datetime import datetime
        from server.memory.models import MemoryEntry, MemoryType

        saved = []
        for item in items:
            if not isinstance(item, dict) or not item.get("content"):
                continue
            mem_type = item.get("type", "reflection")
            if mem_type not in ("user", "feedback", "skills", "project", "reflection"):
                mem_type = "reflection"
            entry = MemoryEntry(
                id=MemoryStore.generate_id(),
                type=mem_type,  # type: ignore[arg-type]
                title=item.get("title", "Untitled memory")[:100],
                content=item.get("content", ""),
                importance=min(1.0, max(0.0, float(item.get("importance", 0.5)))),
                created_at=datetime.now().isoformat(),
                updated_at=datetime.now().isoformat(),
                keywords=item.get("keywords", []),
            )
            self.memory_store.add(entry)
            saved.append(entry.id)

        return saved

    def generate_title(self) -> str:
        """Generate a session title from the first user message."""
        if self.messages:
            first_user = None
            for msg in self.messages:
                if msg.get("role") == "user":
                    first_user = msg.get("content", "")
                    break
            if first_user:
                if isinstance(first_user, list):
                    # Multimodal: extract text
                    for part in first_user:
                        if isinstance(part, dict) and part.get("type") == "text":
                            first_user = part.get("text", "")
                            break
                return first_user[:50]
        return "Untitled Session"
