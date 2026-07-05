# Earthside Fork — AgentForge MCP Bridge v0.7.0

**Upstream:** [DataBassGit/AgentForge](https://github.com/DataBassGit/AgentForge) (v0.6.4 lineage)  
**Built by:** Earthside Collective / Annias (2026-07-05)  
**Purpose:** Secure MCP tool layer replacing deprecated `tools/` + `modules/actions.py` ([#116](https://github.com/DataBassGit/AgentForge/issues/116))

## What we shipped

- `src/agentforge/mcp/` — stdio MCP client pool, allowlist policy, executor, tool loop
- `ToolEnabledAgent` — native OpenAI tool calling + YAML-fence fallback
- Cog-level shared MCP pool + `TrailRecorder` tool audit entries
- CLI: `agentforge mcp list-tools` / `agentforge mcp call`
- Templates: `setup_files/settings/mcp.yaml`, `example_mcp_cog.yaml`
- Docs: `docs/MCP_BRIDGE_IMPLEMENTATION_HANDOFF.md`, `docs/mcp/overview.md`
- Tests: `tests/mcp_tests/` (3 passing)

## Quick try

```bash
pip install -e .
pip install mcp>=1.2.0
# copy setup_files/settings/mcp*.yaml into your .agentforge/settings/
agentforge mcp list-tools
```

## Merge back?

Happy to open a PR to upstream `dev` if you want this in mainline. GPLv3 applies to our additions.

**Contact:** Annias / Earthside Collective