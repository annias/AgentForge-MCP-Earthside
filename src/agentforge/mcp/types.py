"""MCP bridge datatypes."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Literal, Optional


@dataclass(frozen=True)
class MCPServerConfig:
    id: str
    transport: Literal["stdio", "sse"] = "stdio"
    command: Optional[str] = None
    args: List[str] = field(default_factory=list)
    env: Dict[str, str] = field(default_factory=dict)
    cwd: Optional[str] = None
    url: Optional[str] = None
    headers: Dict[str, str] = field(default_factory=dict)
    enabled: bool = True
    timeout_sec: int = 30


@dataclass(frozen=True)
class MCPGlobalSettings:
    enabled: bool = False
    default_timeout_sec: int = 30
    max_tool_rounds: int = 8
    log_tool_args: bool = False
    servers: List[MCPServerConfig] = field(default_factory=list)


@dataclass(frozen=True)
class MCPPolicySettings:
    mode: Literal["allowlist", "denylist"] = "allowlist"
    max_calls_per_agent_run: int = 20
    max_output_chars: int = 32000
    allowed_tools: List[str] = field(default_factory=list)
    denied_tools: List[str] = field(default_factory=list)
    denied_argument_keys: List[str] = field(default_factory=list)


@dataclass(frozen=True)
class MCPAgentSettings:
    enabled: bool = False
    servers: List[str] = field(default_factory=list)
    tools: List[str] = field(default_factory=list)
    max_rounds: int = 8
    tool_mode: Literal["auto", "native", "prompt"] = "auto"


@dataclass(frozen=True)
class CogMCPSettings:
    enabled: bool = False
    servers: List[str] = field(default_factory=list)
    inherit_policy: bool = True


@dataclass(frozen=True)
class MCPToolDescriptor:
    namespaced_name: str
    server_id: str
    tool_name: str
    description: str
    input_schema: dict


@dataclass
class MCPToolCall:
    namespaced_name: str
    arguments: dict
    call_id: str = ""


@dataclass
class MCPToolResult:
    call_id: str
    success: bool
    content: str
    raw: Any = None
    error: Optional[str] = None
    duration_ms: int = 0