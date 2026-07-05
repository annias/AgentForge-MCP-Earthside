"""Multi-turn MCP tool execution loop."""

from __future__ import annotations

import json
import uuid
from typing import Any, Dict, List, Optional

from agentforge.mcp.executor import MCPExecutor
from agentforge.mcp.prompt_protocol import has_tool_call, parse_tool_call
from agentforge.mcp.schema_adapter import model_supports_native_tools, to_openai_tools
from agentforge.mcp.types import MCPToolCall, MCPToolDescriptor


class ToolLoopRunner:
    def __init__(
        self,
        model: Any,
        executor: MCPExecutor,
        tools: List[MCPToolDescriptor],
        max_rounds: int = 8,
        tool_mode: str = "auto",
        params: Optional[dict] = None,
    ):
        self.model = model
        self.executor = executor
        self.tools = tools
        self.max_rounds = max_rounds
        self.tool_mode = tool_mode
        self.params = params or {}

    def run(self, prompt: dict) -> str:
        if not self.tools:
            return self._generate_once(prompt)

        use_native = self.tool_mode == "native" or (
            self.tool_mode == "auto" and model_supports_native_tools(self.model)
        )
        if use_native and hasattr(self.model, "generate_with_tools"):
            return self._run_native(prompt)
        return self._run_prompt(prompt)

    def _generate_once(self, prompt: dict) -> str:
        result = self.model.generate(prompt, **self.params)
        return result if isinstance(result, str) else str(result)

    def _prompt_to_messages(self, prompt: dict) -> List[Dict[str, str]]:
        messages = []
        system = prompt.get("system")
        user = prompt.get("user")
        if system:
            messages.append({"role": "system", "content": system})
        if user:
            messages.append({"role": "user", "content": user})
        return messages

    def _run_native(self, prompt: dict) -> str:
        messages = self._prompt_to_messages(prompt)
        openai_tools = to_openai_tools(self.tools)
        for _ in range(self.max_rounds):
            response = self.model.generate_with_tools(messages, openai_tools, **self.params)
            if not response.tool_calls:
                return response.text or ""
            for tc in response.tool_calls:
                call = MCPToolCall(
                    namespaced_name=tc["name"],
                    arguments=tc.get("arguments") or {},
                    call_id=tc.get("id") or str(uuid.uuid4()),
                )
                result = self.executor.execute(call)
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": call.call_id,
                        "content": result.content,
                    }
                )
        return response.text or ""

    def _run_prompt(self, prompt: dict) -> str:
        catalog = "\n".join(
            f"- {t.namespaced_name}: {t.description}" for t in self.tools
        )
        tool_instructions = (
            "When you need a tool, respond ONLY with a fenced YAML block:\n"
            "```yaml\n"
            "tool_call:\n"
            "  name: <namespaced_tool>\n"
            "  arguments: {<json-like keys>}\n"
            "```\n"
            f"Available tools:\n{catalog}\n"
        )
        working = dict(prompt)
        system = (working.get("system") or "") + "\n\n" + tool_instructions
        working["system"] = system
        messages = self._prompt_to_messages(working)

        for _ in range(self.max_rounds):
            text = self._generate_once({"system": messages[0]["content"], "user": messages[-1]["content"]})
            if not has_tool_call(text):
                return text
            call = parse_tool_call(text)
            if call is None:
                return text
            result = self.executor.execute(call)
            messages.append({"role": "assistant", "content": text})
            messages.append({"role": "user", "content": f"Tool result ({call.namespaced_name}):\n{result.content}"})
        return text