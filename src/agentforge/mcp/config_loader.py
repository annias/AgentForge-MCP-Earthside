"""Load MCP YAML settings into typed objects."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from agentforge.mcp.types import (
    CogMCPSettings,
    MCPAgentSettings,
    MCPGlobalSettings,
    MCPPolicySettings,
    MCPServerConfig,
)


def load_mcp_settings(raw: Optional[Dict[str, Any]]) -> Optional[MCPGlobalSettings]:
    if not raw:
        return None
    block = raw.get("mcp", raw)
    if not block:
        return None
    servers: List[MCPServerConfig] = []
    for item in block.get("servers", []) or []:
        servers.append(
            MCPServerConfig(
                id=item["id"],
                transport=item.get("transport", "stdio"),
                command=item.get("command"),
                args=list(item.get("args", []) or []),
                env=dict(item.get("env", {}) or {}),
                cwd=item.get("cwd"),
                url=item.get("url"),
                headers=dict(item.get("headers", {}) or {}),
                enabled=item.get("enabled", True),
                timeout_sec=int(item.get("timeout_sec", block.get("default_timeout_sec", 30))),
            )
        )
    return MCPGlobalSettings(
        enabled=bool(block.get("enabled", False)),
        default_timeout_sec=int(block.get("default_timeout_sec", 30)),
        max_tool_rounds=int(block.get("max_tool_rounds", 8)),
        log_tool_args=bool(block.get("log_tool_args", False)),
        servers=servers,
    )


def load_mcp_policy(raw: Optional[Dict[str, Any]]) -> MCPPolicySettings:
    if not raw:
        return MCPPolicySettings()
    block = raw.get("mcp_policy", raw)
    return MCPPolicySettings(
        mode=block.get("mode", "allowlist"),
        max_calls_per_agent_run=int(block.get("max_calls_per_agent_run", 20)),
        max_output_chars=int(block.get("max_output_chars", 32000)),
        allowed_tools=list(block.get("allowed_tools", []) or []),
        denied_tools=list(block.get("denied_tools", []) or []),
        denied_argument_keys=list(block.get("denied_argument_keys", []) or []),
    )


def load_agent_mcp_settings(raw: Optional[Dict[str, Any]]) -> Optional[MCPAgentSettings]:
    if not raw:
        return None
    block = raw.get("mcp", raw)
    if not block:
        return None
    return MCPAgentSettings(
        enabled=bool(block.get("enabled", False)),
        servers=list(block.get("servers", []) or []),
        tools=list(block.get("tools", []) or []),
        max_rounds=int(block.get("max_rounds", 8)),
        tool_mode=block.get("tool_mode", "auto"),
    )


def load_cog_mcp_settings(raw: Optional[Dict[str, Any]]) -> Optional[CogMCPSettings]:
    if not raw:
        return None
    return CogMCPSettings(
        enabled=bool(raw.get("enabled", False)),
        servers=list(raw.get("servers", []) or []),
        inherit_policy=bool(raw.get("inherit_policy", True)),
    )