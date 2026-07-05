# AgentForge MCP Bridge (v0.7.0)

Secure tool execution via [Model Context Protocol](https://modelcontextprotocol.io/). Replaces deprecated `tools/` and `modules/actions.py`.

## Quick start

1. Copy templates from `src/agentforge/setup_files/settings/mcp.yaml` and `mcp_policy.yaml` into `.agentforge/settings/`.
2. Enable MCP on an agent prompt YAML (`mcp.enabled: true`) or use `ToolEnabledAgent` in a cog.
3. List tools: `agentforge mcp list-tools`
4. See `docs/MCP_BRIDGE_IMPLEMENTATION_HANDOFF.md` for full architecture.

## Earthside fork

Built by Earthside Collective for DataBassGit — branch `feat/mcp-bridge-v0.7.0`.