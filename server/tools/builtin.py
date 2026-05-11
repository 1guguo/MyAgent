"""Built-in tool implementations."""

import json
import os
import subprocess
from typing import Any

from server.tools.registry import ToolRegistry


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


# Reserved placeholder tools (to be implemented later)
def register_placeholders(registry: ToolRegistry) -> None:
    """Register placeholder tools that will be implemented later."""

    registry.register(
        name="visual_audit",
        description="Visual audit -- analyze image content for safety issues or anomalies.",
        func=lambda **kw: "Placeholder: visual_audit not yet implemented. Connect to knowledge base or vision model.",
        parameters={
            "type": "object",
            "properties": {
                "image_ref": {"type": "string", "description": "Reference to the image to analyze"},
                "focus": {"type": "string", "description": "What aspect to focus on (e.g. safety, compliance)"}
            },
            "required": ["image_ref"],
        }
    )

    registry.register(
        name="verify_image_with_evidence",
        description="Verify image content against evidence from knowledge base or standards.",
        func=lambda **kw: "Placeholder: verify_image_with_evidence not yet implemented.",
        parameters={
            "type": "object",
            "properties": {
                "image_ref": {"type": "string", "description": "Reference to the image"},
                "standard_ref": {"type": "string", "description": "Standard or regulation to verify against"}
            },
            "required": ["image_ref", "standard_ref"],
        }
    )


def register_memory_tools(registry: ToolRegistry) -> None:
    """Register memory management tools."""
    from server.tools.memory_tools import save_memory, search_memory, delete_memory

    registry.register(
        name="save_memory",
        description="Save a new memory entry for future reference. Use to remember user preferences, corrections, learned patterns, or project decisions.",
        func=save_memory,
        parameters={
            "type": "object",
            "properties": {
                "type": {"type": "string", "enum": ["user", "feedback", "skills", "project", "reflection"],
                         "description": "Memory category"},
                "title": {"type": "string", "description": "Short descriptive title"},
                "content": {"type": "string", "description": "Memory content in markdown"},
                "importance": {"type": "number", "description": "Importance 0.0-1.0 (default 0.5)", "default": 0.5},
                "keywords": {"type": "array", "items": {"type": "string"}, "description": "Search keywords"}
            },
            "required": ["type", "title", "content"],
        }
    )

    registry.register(
        name="search_memory",
        description="Search stored memories by keyword query to find relevant past knowledge.",
        func=search_memory,
        parameters={
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Search query"},
                "type": {"type": "string", "enum": ["user", "feedback", "skills", "project", "reflection"],
                         "description": "Filter by type (optional)"},
                "top_k": {"type": "integer", "description": "Number of results", "default": 5}
            },
            "required": ["query"],
        }
    )

    registry.register(
        name="delete_memory",
        description="Delete a memory entry by its ID.",
        func=delete_memory,
        parameters={
            "type": "object",
            "properties": {
                "entry_id": {"type": "string", "description": "Memory ID to delete"}
            },
            "required": ["entry_id"],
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
    try:
        from duckduckgo_search import DDGS
    except ImportError:
        return "Error: duckduckgo-search package not installed. Run: pip install duckduckgo-search"

    results = []
    try:
        with DDGS() as ddgs:
            for r in ddgs.text(query, max_results=num_results):
                results.append(
                    f"- {r.get('title', 'N/A')}\n  {r.get('href', 'N/A')}\n  {r.get('body', '')[:200]}"
                )
    except Exception as e:
        return f"Search failed: {type(e).__name__}: {e}"
    if not results:
        return "No results found."
    return "\n\n".join(results)


def _run_command(command: str) -> str:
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
            output = output[:50000] + f"\n... (truncated)"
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
