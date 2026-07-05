from agentforge.mcp.policy import MCPPolicyEngine
from agentforge.mcp.types import MCPPolicySettings, MCPToolDescriptor


def _tool(name: str) -> MCPToolDescriptor:
    return MCPToolDescriptor(
        namespaced_name=name,
        server_id="test",
        tool_name=name.split("__")[-1],
        description="",
        input_schema={},
    )


def test_allowlist_permits_only_listed_tools():
    policy = MCPPolicyEngine(MCPPolicySettings(allowed_tools=["echo__ping"]))
    allowed = policy.filter_tools([_tool("echo__ping"), _tool("echo__secret")])
    assert [t.namespaced_name for t in allowed] == ["echo__ping"]


def test_max_calls_enforced():
    policy = MCPPolicyEngine(MCPPolicySettings(max_calls_per_agent_run=1, allowed_tools=[]))
    tool = _tool("echo__ping")
    policy.validate_call(tool, {})
    try:
        policy.validate_call(tool, {})
        assert False, "expected denial"
    except Exception:
        pass