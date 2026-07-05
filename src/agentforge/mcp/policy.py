"""MCP allowlist policy engine."""

from __future__ import annotations

import copy
from typing import Iterable, Optional, Set

from agentforge.mcp.errors import MCPToolDeniedError
from agentforge.mcp.types import MCPPolicySettings, MCPToolDescriptor


class MCPPolicyEngine:
    def __init__(self, policy: MCPPolicySettings, extra_allowed: Optional[Iterable[str]] = None):
        self.policy = policy
        self.extra_allowed: Set[str] = set(extra_allowed or [])
        self._calls = 0

    @classmethod
    def from_dict(cls, raw: dict, extra_allowed: Optional[Iterable[str]] = None) -> "MCPPolicyEngine":
        policy = MCPPolicySettings(
            mode=raw.get("mode", "allowlist"),
            max_calls_per_agent_run=raw.get("max_calls_per_agent_run", 20),
            max_output_chars=raw.get("max_output_chars", 32000),
            allowed_tools=list(raw.get("allowed_tools", [])),
            denied_tools=list(raw.get("denied_tools", [])),
            denied_argument_keys=list(raw.get("denied_argument_keys", [])),
        )
        return cls(policy, extra_allowed=extra_allowed)

    def reset_run(self) -> None:
        self._calls = 0

    def _effective_allowlist(self) -> Set[str]:
        allowed = set(self.policy.allowed_tools) | self.extra_allowed
        return allowed - set(self.policy.denied_tools)

    def is_tool_permitted(self, namespaced_name: str) -> bool:
        if namespaced_name in self.policy.denied_tools:
            return False
        if self.policy.mode == "denylist":
            return namespaced_name not in self.policy.denied_tools
        allow = self._effective_allowlist()
        if not allow:
            return True
        return namespaced_name in allow

    def filter_tools(self, tools: list[MCPToolDescriptor]) -> list[MCPToolDescriptor]:
        return [t for t in tools if self.is_tool_permitted(t.namespaced_name)]

    def sanitize_arguments(self, args: dict) -> dict:
        clean = copy.deepcopy(args or {})
        for key in list(clean.keys()):
            if key in self.policy.denied_argument_keys:
                clean.pop(key, None)
        return clean

    def validate_call(self, tool: MCPToolDescriptor, args: dict) -> dict:
        if not self.is_tool_permitted(tool.namespaced_name):
            raise MCPToolDeniedError(f"Tool not permitted: {tool.namespaced_name}")
        if self._calls >= self.policy.max_calls_per_agent_run:
            raise MCPToolDeniedError("Max MCP tool calls per agent run exceeded")
        self._calls += 1
        return self.sanitize_arguments(args)

    def truncate_output(self, text: str) -> str:
        limit = self.policy.max_output_chars
        if not text or len(text) <= limit:
            return text or ""
        return text[:limit] + "\n...[truncated]"