"""Aggregate MCP tools with namespacing and filtering."""

from __future__ import annotations

from typing import Dict, Iterable, List, Optional

from agentforge.mcp.client_pool import MCPClientPool
from agentforge.mcp.policy import MCPPolicyEngine
from agentforge.mcp.types import MCPAgentSettings, MCPToolDescriptor


class MCPToolRegistry:
    def __init__(self, pool: MCPClientPool):
        self.pool = pool
        self._tools: Dict[str, MCPToolDescriptor] = {}

    def refresh(self) -> None:
        self._tools = {t.namespaced_name: t for t in self.pool.sync_list_all_tools()}

    def all_tools(self) -> List[MCPToolDescriptor]:
        return list(self._tools.values())

    def get(self, namespaced_name: str) -> Optional[MCPToolDescriptor]:
        return self._tools.get(namespaced_name)

    def resolve_for_agent(
        self,
        agent_settings: Optional[MCPAgentSettings],
        policy: MCPPolicyEngine,
    ) -> List[MCPToolDescriptor]:
        tools = self.all_tools()
        if agent_settings and agent_settings.servers:
            allowed_servers = set(agent_settings.servers)
            tools = [t for t in tools if t.server_id in allowed_servers]
        if agent_settings and agent_settings.tools:
            wanted = set(agent_settings.tools)
            tools = [t for t in tools if t.namespaced_name in wanted]
        return policy.filter_tools(tools)

    def split_namespaced(self, namespaced_name: str) -> tuple[str, str]:
        if "__" not in namespaced_name:
            raise ValueError(f"Invalid namespaced tool: {namespaced_name}")
        server_id, tool_name = namespaced_name.split("__", 1)
        return server_id, tool_name