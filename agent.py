"""Agent core: ReAct loop with tool calling."""

import json
import os
from datetime import datetime
from openai import OpenAI

from tools import ToolRegistry

# Global token stats for the last response
last_token_stats = {"prompt": 0, "completion": 0, "total": 0}


class Agent:
    """ReAct agent with tool calling support."""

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
        self.show_thought = True  # Toggle thought display

        # Conversation history (without system prompt)
        self.messages: list[dict] = []

    def chat(self, user_message: str, verbose: bool = False) -> str:
        """Process a user message and return the assistant's response."""
        global last_token_stats
        last_token_stats = {"prompt": 0, "completion": 0, "total": 0}

        self.messages.append({"role": "user", "content": user_message})

        tool_defs = self.tool_registry.get_definitions()

        for i in range(self.max_iterations):
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "system", "content": self.system_prompt}] + self.messages,
                tools=tool_defs,
                max_tokens=self.max_tokens,
                temperature=self.temperature,
            )

            # Collect token usage
            usage = getattr(response, "usage", None)
            if usage:
                last_token_stats["prompt"] += usage.prompt_tokens
                last_token_stats["completion"] += usage.completion_tokens
                last_token_stats["total"] += usage.total_tokens

            choice = response.choices[0]
            message = choice.message

            # If there are tool calls, execute them
            if message.tool_calls:
                # Print the thinking step
                if self.show_thought or verbose:
                    print(f"\n{'='*50}")
                    print(f"  Thought [{i+1}]: Deciding what to do...")
                    if message.content:
                        print(f"  {message.content}")

                assistant_msg = {"role": "assistant", "tool_calls": []}
                for tc in message.tool_calls:
                    assistant_msg["tool_calls"].append({
                        "id": tc.id,
                        "type": "function",
                        "function": {"name": tc.function.name, "arguments": tc.function.arguments},
                    })
                self.messages.append(assistant_msg)

                for tc in message.tool_calls:
                    name = tc.function.name
                    try:
                        args = json.loads(tc.function.arguments)
                    except json.JSONDecodeError:
                        args = {"_raw": tc.function.arguments}

                    if self.show_thought or verbose:
                        print(f"  Tool Call: {name}({json.dumps(args, ensure_ascii=False, indent=2)})")

                    result = self.tool_registry.execute(name, args)

                    self.messages.append({
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "content": str(result),
                    })

                    if self.show_thought or verbose:
                        result_preview = str(result)[:300]
                        print(f"  Tool Result: {result_preview}")

                if self.show_thought or verbose:
                    print(f"{'='*50}")

                # Continue loop to let LLM process tool results
                continue
            else:
                # No tool calls, this is the final response
                content = message.content or ""
                self.messages.append({"role": "assistant", "content": content})
                return content

        return "(Max iterations reached without a final response)"

    def get_token_stats(self) -> dict:
        """Return token usage stats for the last response."""
        return dict(last_token_stats)

    def save_session(self, name: str = "default", session_dir: str = "sessions") -> str:
        """Save current session (messages + model) to a JSON file."""
        os.makedirs(session_dir, exist_ok=True)
        filepath = os.path.join(session_dir, f"{name}.json")
        data = {
            "messages": self.messages,
            "model": self.model,
            "saved_at": datetime.now().isoformat(),
            "turn_count": sum(1 for m in self.messages if m.get("role") == "assistant" and "tool_calls" not in m),
        }
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return filepath

    def load_session(self, name: str = "default", session_dir: str = "sessions") -> bool:
        """Load a session from file. Returns True if successful."""
        filepath = os.path.join(session_dir, f"{name}.json")
        if not os.path.exists(filepath):
            return False
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
        self.messages = data.get("messages", [])
        self.model = data.get("model", self.model)
        return True

    def list_sessions(self, session_dir: str = "sessions") -> list[dict]:
        """List all saved sessions."""
        if not os.path.exists(session_dir):
            return []
        sessions = []
        for fname in sorted(os.listdir(session_dir)):
            if not fname.endswith(".json"):
                continue
            filepath = os.path.join(session_dir, fname)
            try:
                with open(filepath, "r", encoding="utf-8") as f:
                    data = json.load(f)
                sessions.append({
                    "name": fname[:-5],
                    "saved_at": data.get("saved_at", "unknown"),
                    "turn_count": data.get("turn_count", 0),
                })
            except Exception:
                pass
        return sessions

    def reset(self) -> None:
        """Clear conversation history."""
        self.messages = []

    def get_history(self) -> list[dict]:
        """Return conversation history."""
        return list(self.messages)
