"""Tool-enabled agent with MCP bridge."""

from __future__ import annotations

from typing import Any, Optional

from agentforge.agent import Agent
from agentforge.mcp.config_loader import load_agent_mcp_settings
from agentforge.mcp.tool_loop import ToolLoopRunner
from agentforge.mcp.types import MCPAgentSettings


class ToolEnabledAgent(Agent):
    """Agent subclass that can execute MCP tools during model generation."""

    def __init__(self, agent_name: Optional[str] = None, log_file: Optional[str] = "agentforge"):
        super().__init__(agent_name=agent_name, log_file=log_file)
        self.mcp_settings: Optional[MCPAgentSettings] = None
        self.mcp_registry = None
        self.mcp_executor = None
        self.mcp_policy = None
        self.mcp_global = None

    def _initialize_agent_config(self) -> None:
        super()._initialize_agent_config()
        raw = self.config.find_config("prompts", self.agent_name) or {}
        self.mcp_settings = load_agent_mcp_settings(raw)

    def run_model(self) -> None:
        if (
            self.agent_config.settings.system.debug.mode
            or not self.mcp_settings
            or not self.mcp_settings.enabled
            or self.mcp_registry is None
            or self.mcp_executor is None
            or self.mcp_policy is None
        ):
            return super().run_model()

        tools = self.mcp_registry.resolve_for_agent(self.mcp_settings, self.mcp_policy)
        if not tools:
            return super().run_model()

        params = self._build_model_params()
        max_rounds = self.mcp_settings.max_rounds
        if self.mcp_global is not None:
            max_rounds = min(max_rounds, self.mcp_global.max_tool_rounds)

        runner = ToolLoopRunner(
            model=self.model,
            executor=self.mcp_executor,
            tools=tools,
            max_rounds=max_rounds,
            tool_mode=self.mcp_settings.tool_mode,
            params=params,
        )
        self.result = runner.run(self.prompt or {})