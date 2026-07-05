"""MCP bridge exceptions."""


class MCPError(Exception):
    """Base MCP bridge error."""


class MCPConnectionError(MCPError):
    """Failed to connect to an MCP server."""


class MCPToolDeniedError(MCPError):
    """Tool call blocked by policy."""


class MCPTimeoutError(MCPError):
    """Tool call exceeded timeout."""


class MCPNotEnabledError(MCPError):
    """MCP is disabled or not configured."""