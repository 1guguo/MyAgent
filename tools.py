"""Tool registry and built-in tool implementations."""

import json
import os
import subprocess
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


# ============================================================
# Built-in tool implementations
# ============================================================

def register_builtins(registry: ToolRegistry) -> None:
    """Register all built-in tools."""

    registry.register(
        name="read_file",
        description="Read the contents of a file at the given path.",
        func=_read_file,
        parameters={
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Path to the file to read"}
            },
            "required": ["path"],
        }
    )

    registry.register(
        name="write_file",
        description="Write content to a file. Creates the file or overwrites existing content.",
        func=_write_file,
        parameters={
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Path to the file to write"},
                "content": {"type": "string", "description": "Content to write to the file"}
            },
            "required": ["path", "content"],
        }
    )

    registry.register(
        name="http_request",
        description="Send an HTTP request and return the response body.",
        func=_http_request,
        parameters={
            "type": "object",
            "properties": {
                "method": {"type": "string", "enum": ["GET", "POST", "PUT", "DELETE", "PATCH"], "description": "HTTP method"},
                "url": {"type": "string", "description": "URL to send the request to"},
                "headers": {"type": "object", "description": "Request headers as key-value pairs"},
                "body": {"type": "string", "description": "Request body (for POST/PUT/PATCH)"}
            },
            "required": ["method", "url"],
        }
    )

    registry.register(
        name="search_web",
        description="Search the web and return summarized results.",
        func=_search_web,
        parameters={
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Search query"},
                "num_results": {"type": "integer", "description": "Number of results to return (default 5)", "default": 5}
            },
            "required": ["query"],
        }
    )

    registry.register(
        name="run_command",
        description="Execute a shell command and return the output.",
        func=_run_command,
        parameters={
            "type": "object",
            "properties": {
                "command": {"type": "string", "description": "Command to execute"}
            },
            "required": ["command"],
        }
    )

    registry.register(
        name="list_directory",
        description="List files and directories in the given path.",
        func=_list_directory,
        parameters={
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Directory path to list (default current directory)"}
            },
            "required": [],
        }
    )


# --- Tool implementations ---

def _read_file(path: str) -> str:
    path = os.path.expanduser(path)
    if not os.path.exists(path):
        return f"File not found: {path}"
    if os.path.isdir(path):
        return f"Path is a directory, not a file: {path}"
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        content = f.read()
    # Truncate very large files
    if len(content) > 50000:
        return content[:50000] + f"\n... (truncated, {len(content)} total chars)"
    return content


def _write_file(path: str, content: str) -> str:
    path = os.path.expanduser(path)
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    return f"Written {len(content)} chars to {path}"


def _http_request(method: str, url: str, headers: dict | None = None, body: str | None = None) -> str:
    import urllib.request
    import urllib.error

    data = body.encode("utf-8") if body else None
    req = urllib.request.Request(url, data=data, method=method)
    if headers:
        for k, v in headers.items():
            req.add_header(k, v)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            result = resp.read().decode("utf-8", errors="replace")
            status = resp.status
    except urllib.error.HTTPError as e:
        result = e.read().decode("utf-8", errors="replace")
        status = e.code
    except Exception as e:
        return f"Request failed: {type(e).__name__}: {e}"
    return f"[{status}]\n{result}"


def _search_web(query: str, num_results: int = 5) -> str:
    """Search using DuckDuckGo."""
    try:
        from duckduckgo_search import DDGS  # type: ignore
    except ImportError:
        return "Error: duckduckgo-search package not installed. Run: pip install duckduckgo-search"

    results = []
    with DDGS() as ddgs:
        for r in ddgs.text(query, max_results=num_results):
            results.append(f"- {r.get('title', 'N/A')}\n  {r.get('href', 'N/A')}\n  {r.get('body', '')[:200]}")
    if not results:
        return "No results found."
    return "\n\n".join(results)


def _run_command(command: str) -> str:
    """Execute a shell command and return output."""
    try:
        result = subprocess.run(
            command, shell=True, capture_output=True, text=True, timeout=60
        )
        output = result.stdout
        if result.stderr:
            output += f"\n[stderr]\n{result.stderr}"
        if not output:
            output = "(no output)"
        if len(output) > 50000:
            output = output[:50000] + f"\n... (truncated, {len(output)} total chars)"
        return f"[exit code: {result.returncode}]\n{output}"
    except subprocess.TimeoutExpired:
        return f"Command timed out after 60s: {command}"
    except Exception as e:
        return f"Error: {type(e).__name__}: {e}"


def _list_directory(path: str | None = None) -> str:
    path = os.path.expanduser(path or ".")
    if not os.path.exists(path):
        return f"Path not found: {path}"
    if not os.path.isdir(path):
        return f"Not a directory: {path}"
    entries = []
    for entry in sorted(os.listdir(path)):
        full = os.path.join(path, entry)
        prefix = "[DIR] " if os.path.isdir(full) else "      "
        entries.append(f"{prefix}{entry}")
    if not entries:
        return "(empty directory)"
    return "\n".join(entries)
