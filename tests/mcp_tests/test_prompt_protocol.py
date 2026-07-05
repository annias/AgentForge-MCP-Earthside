from agentforge.mcp.prompt_protocol import parse_tool_call


def test_parse_tool_call_from_fence():
    text = """Here is the call:
```yaml
tool_call:
  name: filesystem__read_file
  arguments:
    path: ./files/a.txt
```
"""
    call = parse_tool_call(text)
    assert call is not None
    assert call.namespaced_name == "filesystem__read_file"
    assert call.arguments["path"] == "./files/a.txt"