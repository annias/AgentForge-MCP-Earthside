"""MCP client pool — stdio transport via official MCP Python SDK."""

from __future__ import annotations

import asyncio
import os
import re
from contextlib import AsyncExitStack
from pathlib import Path
from typing import Dict, List, Optional

from agentforge.mcp.errors import MCPConnectionError, MCPNotEnabledError, MCPTimeoutError
from agentforge.mcp.types import MCPServerConfig, MCPToolDescriptor, MCPToolResult

_ENV_PATTERN = re.compile(r"\$\{([A-Z0-9_]+)\}")


def _resolve_env(value: str) -> str:
    def repl(match: re.Match) -> str:
        return os.environ.get(match.group(1), "")
    return _ENV_PATTERN.sub(repl, value)


def _resolve_env_map(env: dict) -> dict:
    return {k: _resolve_env(str(v)) for k, v in (env or {}).items()}


class _ServerSession:
    def __init__(self, config: MCPServerConfig, project_root: Path):
        self.config = config
        self.project_root = project_root
        self._stack: Optional[AsyncExitStack] = None
        self._session = None

    async def connect(self) -> None:
        if self.config.transport != "stdio":
            raise MCPConnectionError(f"Transport '{self.config.transport}' not implemented in v1")
        if not self.config.command:
            raise MCPConnectionError(f"Server '{self.config.id}' missing command")

        try:
            from mcp import ClientSession, StdioServerParameters
            from mcp.client.stdio import stdio_client
        except ImportError as exc:
            raise MCPConnectionError("Install the 'mcp' package to use MCP bridge") from exc

        cwd = self.project_root
        if self.config.cwd:
            cwd = (self.project_root / self.config.cwd).resolve()

        env = os.environ.copy()
        env.update(_resolve_env_map(self.config.env))

        params = StdioServerParameters(
            command=self.config.command,
            args=list(self.config.args or []),
            env=env,
            cwd=str(cwd),
        )

        self._stack = AsyncExitStack()
        read, write = await self._stack.enter_async_context(stdio_client(params))
        self._session = await self._stack.enter_async_context(ClientSession(read, write))
        await self._session.initialize()

    async def disconnect(self) -> None:
        if self._stack is not None:
            await self._stack.aclose()
        self._stack = None
        self._session = None

    async def list_tools(self) -> List[MCPToolDescriptor]:
        if self._session is None:
            raise MCPConnectionError(f"Server '{self.config.id}' not connected")
        result = await self._session.list_tools()
        tools: List[MCPToolDescriptor] = []
        for tool in result.tools:
            tools.append(
                MCPToolDescriptor(
                    namespaced_name=f"{self.config.id}__{tool.name}",
                    server_id=self.config.id,
                    tool_name=tool.name,
                    description=tool.description or "",
                    input_schema=tool.inputSchema or {"type": "object", "properties": {}},
                )
            )
        return tools

    async def call_tool(self, tool_name: str, arguments: dict, timeout_sec: int) -> MCPToolResult:
        if self._session is None:
            raise MCPConnectionError(f"Server '{self.config.id}' not connected")
        try:
            result = await asyncio.wait_for(
                self._session.call_tool(tool_name, arguments or {}),
                timeout=timeout_sec,
            )
        except asyncio.TimeoutError as exc:
            raise MCPTimeoutError(f"Tool '{tool_name}' timed out after {timeout_sec}s") from exc

        parts = []
        for block in result.content or []:
            text = getattr(block, "text", None)
            if text:
                parts.append(text)
        content = "\n".join(parts) if parts else str(result.content)
        return MCPToolResult(
            call_id="",
            success=not bool(result.isError),
            content=content,
            raw=result,
            error=content if result.isError else None,
        )


class MCPClientPool:
    def __init__(self, servers: List[MCPServerConfig], project_root: Path):
        self.project_root = project_root
        self._servers = {s.id: _ServerSession(s, project_root) for s in servers if s.enabled}
        self._connected = False

    @classmethod
    def from_settings(cls, settings, project_root: Path, server_filter: Optional[List[str]] = None) -> "MCPClientPool":
        if not settings or not settings.enabled:
            raise MCPNotEnabledError("MCP is not enabled in settings")
        servers = []
        for srv in settings.servers:
            if server_filter and srv.id not in server_filter:
                continue
            if srv.enabled:
                servers.append(srv)
        if not servers:
            raise MCPNotEnabledError("No enabled MCP servers match filter")
        return cls(servers, project_root)

    async def connect_all(self) -> None:
        errors = []
        for sid, session in self._servers.items():
            try:
                await session.connect()
            except Exception as exc:
                errors.append(f"{sid}: {exc}")
        if errors and len(errors) == len(self._servers):
            raise MCPConnectionError("; ".join(errors))
        self._connected = True

    async def disconnect_all(self) -> None:
        for session in self._servers.values():
            try:
                await session.disconnect()
            except Exception:
                pass
        self._connected = False

    def sync_connect_all(self) -> None:
        asyncio.run(self.connect_all())

    def sync_disconnect_all(self) -> None:
        asyncio.run(self.disconnect_all())

    async def list_all_tools(self) -> List[MCPToolDescriptor]:
        tools: List[MCPToolDescriptor] = []
        for session in self._servers.values():
            if session._session is None:
                continue
            tools.extend(await session.list_tools())
        return tools

    def sync_list_all_tools(self) -> List[MCPToolDescriptor]:
        return asyncio.run(self.list_all_tools())

    async def call_tool(self, server_id: str, tool_name: str, arguments: dict, timeout_sec: int) -> MCPToolResult:
        session = self._servers.get(server_id)
        if session is None:
            raise MCPConnectionError(f"Unknown MCP server '{server_id}'")
        return await session.call_tool(tool_name, arguments, timeout_sec)

    def sync_call_tool(self, server_id: str, tool_name: str, arguments: dict, timeout_sec: int) -> MCPToolResult:
        return asyncio.run(self.call_tool(server_id, tool_name, arguments, timeout_sec))

    def server_ids(self) -> List[str]:
        return list(self._servers.keys())