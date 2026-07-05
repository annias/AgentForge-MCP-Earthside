"""Execute MCP tool calls with policy + audit hooks."""

from __future__ import annotations

import hashlib
import json
import time
import uuid
from typing import Callable, Optional

from agentforge.mcp.errors import MCPToolDeniedError
from agentforge.mcp.policy import MCPPolicyEngine
from agentforge.mcp.tool_registry import MCPToolRegistry
from agentforge.mcp.types import MCPToolCall, MCPToolResult


class MCPExecutor:
    def __init__(
        self,
        registry: MCPToolRegistry,
        policy: MCPPolicyEngine,
        default_timeout_sec: int = 30,
        on_tool_call: Optional[Callable[[dict], None]] = None,
    ):
        self.registry = registry
        self.policy = policy
        self.default_timeout_sec = default_timeout_sec
        self.on_tool_call = on_tool_call

    @staticmethod
    def _hash_args(args: dict) -> str:
        payload = json.dumps(args or {}, sort_keys=True, default=str)
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]

    def execute(self, call: MCPToolCall, timeout_sec: Optional[int] = None) -> MCPToolResult:
        tool = self.registry.get(call.namespaced_name)
        if tool is None:
            raise MCPToolDeniedError(f"Unknown tool: {call.namespaced_name}")

        args = self.policy.validate_call(tool, call.arguments or {})
        server_id, tool_name = self.registry.split_namespaced(call.namespaced_name)
        call_id = call.call_id or str(uuid.uuid4())
        started = time.perf_counter()

        try:
            result = self.registry.pool.sync_call_tool(
                server_id,
                tool_name,
                args,
                timeout_sec or self.default_timeout_sec,
            )
            result.call_id = call_id
            result.content = self.policy.truncate_output(result.content)
            result.duration_ms = int((time.perf_counter() - started) * 1000)
        except Exception as exc:
            result = MCPToolResult(
                call_id=call_id,
                success=False,
                content=str(exc),
                error=str(exc),
                duration_ms=int((time.perf_counter() - started) * 1000),
            )

        if self.on_tool_call:
            self.on_tool_call(
                {
                    "call_id": call_id,
                    "namespaced_tool": call.namespaced_name,
                    "arguments_hash": self._hash_args(args),
                    "success": result.success,
                    "duration_ms": result.duration_ms,
                    "output_preview": (result.content or "")[:500],
                    "error": result.error,
                }
            )
        return result