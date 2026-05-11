"""Tool registry for agent system."""

import json
from typing import Any, Callable


class ToolRegistry:
    """Register and manage tools for the agent."""

    def __init__(self):
        self._tools: dict[str, dict] = {}

    def register(self, name: str, description: str, func: Callable, parameters: dict) -> None:
        """Register a tool with its metadata and implementation."""
        self._tools[name] = {
            "function": func,
            "definition": {
                "type": "function",
                "function": {
                    "name": name,
                    "description": description,
                    "parameters": parameters,
                }
            }
        }

    def get_definitions(self) -> list[dict]:
        """Get all tool definitions for the LLM."""
        return [t["definition"] for t in self._tools.values()]

    def get_tool_info(self) -> list[dict]:
        """Get tool metadata for API listing."""
        return [
            {
                "name": t["definition"]["function"]["name"],
                "description": t["definition"]["function"]["description"],
                "parameters": t["definition"]["function"]["parameters"],
            }
            for t in self._tools.values()
        ]

    def get_tool(self, name: str) -> dict | None:
        """Get a tool by name."""
        return self._tools.get(name)

    def execute(self, name: str, arguments: dict) -> Any:
        """Execute a tool with the given arguments."""
        tool = self._tools.get(name)
        if not tool:
            return f"Error: Tool '{name}' not found"
        try:
            result = tool["function"](**arguments)
            return result if isinstance(result, str) else json.dumps(result, ensure_ascii=False, indent=2)
        except Exception as e:
            return f"Error executing tool '{name}': {type(e).__name__}: {e}"

    def list_names(self) -> list[str]:
        """List all registered tool names."""
        return list(self._tools.keys())
