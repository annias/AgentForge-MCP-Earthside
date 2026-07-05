"""Parse prompt-mode tool calls from model text."""

from __future__ import annotations

import re
import uuid
from typing import Optional

import yaml

from agentforge.mcp.types import MCPToolCall

_FENCE_RE = re.compile(r"```(?:yaml|yml)?\s*\n(.*?)```", re.DOTALL | re.IGNORECASE)


def parse_tool_call(text: str) -> Optional[MCPToolCall]:
    if not text:
        return None
    for block in _FENCE_RE.findall(text):
        try:
            data = yaml.safe_load(block)
        except yaml.YAMLError:
            continue
        if not isinstance(data, dict):
            continue
        payload = data.get("tool_call") if "tool_call" in data else data
        if not isinstance(payload, dict):
            continue
        name = payload.get("name")
        if not name:
            continue
        return MCPToolCall(
            namespaced_name=str(name),
            arguments=payload.get("arguments") or {},
            call_id=str(payload.get("call_id") or uuid.uuid4()),
        )
    return None


def has_tool_call(text: str) -> bool:
    return parse_tool_call(text) is not None