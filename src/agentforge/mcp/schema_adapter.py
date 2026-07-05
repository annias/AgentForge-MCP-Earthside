"""Convert MCP tool descriptors to provider tool schemas."""

from __future__ import annotations

from typing import Any, Dict, List

from agentforge.mcp.types import MCPToolDescriptor


def to_openai_tools(tools: List[MCPToolDescriptor]) -> List[Dict[str, Any]]:
    payload = []
    for tool in tools:
        payload.append(
            {
                "type": "function",
                "function": {
                    "name": tool.namespaced_name,
                    "description": tool.description or tool.namespaced_name,
                    "parameters": tool.input_schema or {"type": "object", "properties": {}},
                },
            }
        )
    return payload


def model_supports_native_tools(model: Any) -> bool:
    name = getattr(model, "__class__", type(model)).__name__.lower()
    module = getattr(type(model), "__module__", "").lower()
    if "openai" in module or name in {"gpt", "o1series", "codex"}:
        return True
    if "anthropic" in module or name == "claude":
        return True
    return False