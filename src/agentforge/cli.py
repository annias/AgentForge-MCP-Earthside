"""AgentForge CLI — MCP bridge commands."""

from __future__ import annotations

import argparse
import json
import sys

from agentforge.config import Config
from agentforge.mcp.client_pool import MCPClientPool
from agentforge.mcp.config_loader import load_mcp_policy
from agentforge.mcp.executor import MCPExecutor
from agentforge.mcp.policy import MCPPolicyEngine
from agentforge.mcp.tool_registry import MCPToolRegistry
from agentforge.mcp.types import MCPToolCall


def _load_runtime(server_filter=None):
    config = Config()
    settings = config.get_mcp_settings()
    if not settings or not settings.enabled:
        raise SystemExit("MCP is disabled. Enable it in .agentforge/settings/mcp.yaml")
    pool = MCPClientPool.from_settings(settings, config.project_root, server_filter=server_filter)
    pool.sync_connect_all()
    registry = MCPToolRegistry(pool)
    registry.refresh()
    policy = MCPPolicyEngine(config.get_mcp_policy())
    executor = MCPExecutor(registry, policy, default_timeout_sec=settings.default_timeout_sec)
    return pool, registry, executor


def cmd_mcp_list_tools(args) -> int:
    pool, registry, _ = _load_runtime(server_filter=[args.server] if args.server else None)
    try:
        for tool in registry.all_tools():
            print(f"{tool.namespaced_name}\t{tool.description}")
    finally:
        pool.sync_disconnect_all()
    return 0


def cmd_mcp_call(args) -> int:
    pool, registry, executor = _load_runtime()
    try:
        arguments = json.loads(args.args or "{}")
        result = executor.execute(MCPToolCall(namespaced_name=args.tool, arguments=arguments))
        print(result.content)
        return 0 if result.success else 1
    finally:
        pool.sync_disconnect_all()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="agentforge")
    sub = parser.add_subparsers(dest="command", required=True)

    mcp = sub.add_parser("mcp", help="MCP bridge commands")
    mcp_sub = mcp.add_subparsers(dest="mcp_command", required=True)

    list_tools = mcp_sub.add_parser("list-tools", help="List namespaced MCP tools")
    list_tools.add_argument("--server", help="Filter by server id")
    list_tools.set_defaults(func=cmd_mcp_list_tools)

    call = mcp_sub.add_parser("call", help="Call a namespaced MCP tool")
    call.add_argument("tool", help="Namespaced tool id, e.g. filesystem__read_file")
    call.add_argument("--args", default="{}", help="JSON arguments")
    call.set_defaults(func=cmd_mcp_call)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())