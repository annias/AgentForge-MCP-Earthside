# AgentForge MCP Bridge — Full Implementation Handoff

**For:** Any coding agent (Cursor, Codex, Claude, Grok, Antigravity, etc.)  
**Repo:** [DataBassGit/AgentForge](https://github.com/DataBassGit/AgentForge)  
**Replaces:** Deprecated `tools/` + `modules/actions.py` (issue [#116](https://github.com/DataBassGit/AgentForge/issues/116))  
**Target version:** `0.7.0` (suggested)  
**Prepared:** 2026-07-05 · Earthside Collective / AION CANNON analysis lane  
**License note:** New code under AgentForge is GPLv3+ like the parent project.

---

## 0. Mission (read first)

Implement a **secure, auditable MCP (Model Context Protocol) tool layer** for AgentForge so agents and cogs can call external capabilities **without** arbitrary Python execution or shell commands.

**Success looks like:**

1. User declares MCP servers in YAML (stdio and/or SSE).
2. Agent or cog declares which tools are allowed (allowlist).
3. `ToolEnabledAgent` (or equivalent) runs a **tool loop** with native API tool-calling where supported, prompt-protocol fallback elsewhere.
4. Every tool call is logged to **TrailRecorder** + structured logs.
5. Deprecated `command_executor`, `python_function`, and `modules/actions` have a documented migration path and runtime guard that refuses them unless `legacy_tools: true` (dev only).
6. Tests cover registry, policy, executor, and one integration cog with a fake MCP server.

**Non-goals for v1:**

- Replacing Cog flow logic with autonomous agent loops (keep cog transitions).
- Building a GUI for MCP management.
- Supporting every MCP transport on day one (stdio first; SSE phase 2).

---

## 1. Current state (what exists)

| Area | Path | Status |
|------|------|--------|
| Deprecated tools | `src/agentforge/tools/*.py` | Insecure; YAML-loaded; includes `command_executor`, `python_function` |
| Deprecated actions | `src/agentforge/modules/actions.py` | Chroma semantic tool/action selection; insecure |
| Agent lifecycle | `src/agentforge/agent.py` | `load_data → render_prompt → run_model → parse_result` — **no tool loop** |
| Cog orchestration | `src/agentforge/cog.py` | Sequential agents; `TrailRecorder` for agent outputs only |
| LLM APIs | `src/agentforge/apis/` | No `tools` / `tool_choice` in `BaseModel.generate()` |
| MCP code | `src/agentforge/mcp/` | **Does not exist** |
| CLI | `agentforge.cli:main` | **Missing** (`setup.py` entry point broken) |

**Security failures to eliminate:**

- `tools/command_executor.py` — arbitrary shell
- `tools/python_function.py` — arbitrary code
- `modules/actions.py` — dynamic tool chaining without sandbox

---

## 2. Architecture overview

```
┌─────────────────────────────────────────────────────────────────────────┐
│  .agentforge/settings/mcp.yaml          # global server registry        │
│  .agentforge/settings/mcp_policy.yaml   # optional allowlist / limits     │
└───────────────────────────────┬─────────────────────────────────────────┘
                                │ load at Config init
                                ▼
┌─────────────────────────────────────────────────────────────────────────┐
│  MCPClientPool                                                          │
│    connect_stdio(server) / connect_sse(server)                          │
│    list_tools() → namespaced: "{server_id}__{tool_name}"                │
└───────────────────────────────┬─────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────────┐
│  MCPToolRegistry + MCPPolicyEngine                                      │
│    filter by cog/agent allowlist · rate limit · argument schema check   │
└───────────────────────────────┬─────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────────┐
│  MCPExecutor                                                            │
│    call_tool(server_id, tool_name, args) → MCPToolResult                │
│    timeout · redact secrets in logs · trail entry                       │
└───────────────────────────────┬─────────────────────────────────────────┘
                                │
              ┌─────────────────┴─────────────────┐
              ▼                                   ▼
┌──────────────────────────┐        ┌──────────────────────────┐
│  ToolLoopRunner          │        │  TrailRecorder extension │
│  (native or prompt mode) │        │  record_tool_call()      │
└────────────┬─────────────┘        └──────────────────────────┘
             │
             ▼
┌──────────────────────────┐
│  ToolEnabledAgent        │
│  extends Agent           │
│  run_model() → tool loop │
└──────────────────────────┘
```

**Design principles:**

- **Fail closed:** no server connect → agent errors clearly; no allowlist match → tool not exposed.
- **Namespace tools:** `filesystem__read_file` avoids collisions across servers.
- **Audit everything:** tool name, args hash, duration, success/error — never log API keys.
- **Cog-level pool:** one `MCPClientPool` per `Cog.run()`; agents share it; disconnect in `finally`.
- **Backward compatible:** agents without `mcp:` config behave exactly as today.

---

## 3. New package layout (create these files)

```
src/agentforge/mcp/
  __init__.py                 # public exports
  types.py                    # dataclasses: MCPServerConfig, MCPToolDescriptor, MCPToolCall, MCPToolResult
  errors.py                   # MCPConnectionError, MCPToolDeniedError, MCPTimeoutError
  client_pool.py              # MCPClientPool: connect, disconnect, list_tools, call_tool
  transport_stdio.py          # async stdio client wrapper (subprocess spawn)
  transport_sse.py            # phase 2: SSE client stub + NotImplemented or full impl
  tool_registry.py            # aggregate + namespace tools from pool
  policy.py                   # MCPPolicyEngine: allowlist, deny_args, max_calls_per_run
  executor.py                 # MCPExecutor: policy check → call → normalize result
  schema_adapter.py           # MCP inputSchema → OpenAI tools / Anthropic tools format
  tool_loop.py                # ToolLoopRunner: multi-turn until final text or max_rounds
  trail.py                    # ToolTrailRecorder hooks (or extend core TrailRecorder)
  prompt_protocol.py          # fallback: parse ```yaml tool_call``` fences from model text

src/agentforge/agent_tool.py  # class ToolEnabledAgent(Agent)

src/agentforge/config_structs/mcp_config_structs.py

tests/mcp_tests/
  conftest.py                 # FakeMCPServer (in-process test double)
  test_tool_registry.py
  test_policy.py
  test_executor.py
  test_tool_loop_native.py
  test_tool_loop_prompt.py
  test_cog_mcp_integration.py

tests/fixtures/mcp/
  fake_filesystem_server.py   # minimal MCP server for CI (or use `@modelcontextprotocol/server-everything` in opt-in integration)

docs/mcp/
  overview.md
  configuration.md
  migration_from_tools.md
  security.md

.agentforge/setup_files/settings/mcp.yaml          # template
.agentforge/setup_files/settings/mcp_policy.yaml    # template
.agentforge/setup_files/cogs/example_mcp_cog.yaml  # reference cog
```

**Dependency to add** (`setup.py`):

```python
"mcp>=1.2.0",  # official MCP Python SDK
```

Verify latest stable on PyPI at implementation time. Use SDK's `stdio_client` and `ClientSession`.

---

## 4. Configuration schemas

### 4.1 Global servers — `.agentforge/settings/mcp.yaml`

```yaml
mcp:
  enabled: true
  default_timeout_sec: 30
  max_tool_rounds: 8          # per agent run
  log_tool_args: false        # true only in dev; never log secrets

  servers:
    - id: filesystem
      transport: stdio
      command: npx
      args: ["-y", "@modelcontextprotocol/server-filesystem", "./files"]
      env: {}                   # optional; merge with os.environ
      cwd: "."                  # optional; relative to project root
      enabled: true

    - id: github
      transport: stdio
      command: npx
      args: ["-y", "@modelcontextprotocol/server-github"]
      env:
        GITHUB_PERSONAL_ACCESS_TOKEN: "${GITHUB_TOKEN}"   # resolve from env vars only
      enabled: false            # off until token present

    # Phase 2
    - id: remote_fetch
      transport: sse
      url: "http://127.0.0.1:8765/sse"
      headers: {}
      enabled: false
```

**Rules:**

- `id` must be `[a-z0-9_-]+` — used in namespaced tool names.
- Secrets **only** via `${ENV_VAR}` interpolation — never literal tokens in YAML committed to git.
- `ConfigManager` validates: required fields per transport; rejects unknown transports in v1 except `stdio` (sse optional stub).

### 4.2 Policy — `.agentforge/settings/mcp_policy.yaml`

```yaml
mcp_policy:
  mode: allowlist              # allowlist | denylist (default allowlist)

  # Global caps
  max_calls_per_agent_run: 20
  max_output_chars: 32000

  # If mode=allowlist, only these namespaced tools are callable anywhere
  # unless overridden at cog/agent level
  allowed_tools:
    - filesystem__read_file
    - filesystem__list_directory
    - filesystem__search_files

  denied_tools: []             # always blocked even if in allowlist

  denied_argument_keys:        # strip from args before call
    - password
    - token
    - api_key
```

### 4.3 Agent prompt YAML — tool enablement

Add optional top-level `mcp` block to any `.agentforge/prompts/<agent>.yaml`:

```yaml
name: ResearchAgent
model: gpt-4o
params:
  temperature: 0.2

mcp:
  enabled: true
  servers: [filesystem]        # subset of global servers; omit = all enabled globals
  tools:                       # optional finer allowlist; omit = policy file + server tools
    - filesystem__read_file
    - filesystem__list_directory
  max_rounds: 5
  tool_mode: auto              # auto | native | prompt  (auto = native if model supports)

prompts:
  system: |
    You are a research assistant. Use tools when you need file facts.
    When done, respond with your final answer as plain text.
  user: |
    Objective: {_ctx.objective}
```

### 4.4 Cog YAML — shared MCP pool

```yaml
cog:
  name: MCPResearchCog
  description: "Research cog with filesystem MCP tools"
  trail_logging: true

  mcp:
    enabled: true
    servers: [filesystem]
    inherit_policy: true       # use mcp_policy.yaml

  agents:
    - id: researcher
      template_file: research_agent
      type: agentforge.agent_tool.ToolEnabledAgent

    - id: summarizer
      template_file: summarize_agent
      # default Agent — no tools

  flow:
    start: researcher
    transitions:
      researcher: summarizer
      summarizer:
        end: true
```

**`CogAgentDef` extension** (implement in `cog_config_structs.py` + `ConfigManager`):

```python
@dataclass
class CogMCPSettings:
    enabled: bool = False
    servers: List[str] = field(default_factory=list)
    inherit_policy: bool = True

# Add to CogDefinition:
mcp: Optional[CogMCPSettings] = None
```

---

## 5. Core modules — implementation spec

### 5.1 `types.py`

```python
@dataclass(frozen=True)
class MCPServerConfig:
    id: str
    transport: Literal["stdio", "sse"]
    command: Optional[str] = None
    args: List[str] = field(default_factory=list)
    env: Dict[str, str] = field(default_factory=dict)
    cwd: Optional[str] = None
    url: Optional[str] = None
    headers: Dict[str, str] = field(default_factory=dict)
    enabled: bool = True
    timeout_sec: int = 30

@dataclass(frozen=True)
class MCPToolDescriptor:
    namespaced_name: str       # filesystem__read_file
    server_id: str
    tool_name: str
    description: str
    input_schema: dict         # JSON Schema from MCP

@dataclass
class MCPToolCall:
    namespaced_name: str
    arguments: dict
    call_id: str               # correlate request/response in native mode

@dataclass
class MCPToolResult:
    call_id: str
    success: bool
    content: str               # normalized text for model
    raw: Any = None
    error: Optional[str] = None
    duration_ms: int = 0
```

### 5.2 `client_pool.py`

**Class `MCPClientPool`:**

| Method | Behavior |
|--------|----------|
| `__init__(servers: list[MCPServerConfig], project_root: Path)` | Does not connect yet |
| `async connect_all()` | Spawn each enabled stdio server; `ClientSession.initialize()` |
| `async disconnect_all()` | Clean shutdown; kill child processes |
| `async list_tools(server_id) -> list[MCPToolDescriptor]` | MCP `tools/list` |
| `async call_tool(server_id, tool_name, arguments) -> MCPToolResult` | MCP `tools/call` with timeout |
| `sync_connect_all()` / `sync_disconnect_all()` | `asyncio.run` wrappers for sync Cog path |

**Sync vs async:** AgentForge cog path is synchronous today. Use `asyncio.run()` inside pool for v1 **or** add `async def run()` to Cog in v0.7.1 — document choice. Recommended: **sync wrappers** around async MCP SDK to avoid rewriting all of `Cog.run()`.

**Process isolation:** stdio servers run as child processes — crash isolation is a feature.

### 5.3 `tool_registry.py`

- On connect, call `list_tools` for each server.
- Build `namespaced_name = f"{server_id}__{tool_name}"`.
- Store dict `registry: dict[str, MCPToolDescriptor]`.
- Method `get_tools_for_agent(agent_mcp_config, policy) -> list[MCPToolDescriptor]`.

### 5.4 `policy.py`

**Class `MCPPolicyEngine`:**

```python
def validate_call(self, tool: MCPToolDescriptor, args: dict, *, calls_so_far: int) -> None:
    # raises MCPToolDeniedError
```

Checks:

1. Tool in effective allowlist (global → cog → agent intersection).
2. `calls_so_far < max_calls_per_agent_run`.
3. Strip `denied_argument_keys` from args (log warning if stripped).
4. Optional: JSON Schema validation on args before MCP call (`jsonschema` lib optional).

### 5.5 `schema_adapter.py`

Convert `MCPToolDescriptor` list to:

- **OpenAI:** `{"type":"function","function":{"name":...,"description":...,"parameters":...}}`
- **Anthropic:** `{"name":...,"description":...,"input_schema":...}`

Detect model family from `agent_config.model` class name or `settings.models` metadata. Add `supports_native_tools: bool` to model entries in `models.yaml`.

### 5.6 `tool_loop.py`

**Class `ToolLoopRunner`:**

```
run(agent, prompt, tools, executor, max_rounds) -> str
```

**Native mode (OpenAI example):**

1. Build messages from rendered prompt.
2. Call `model.generate_with_tools(messages, tools)` — **new method** on GPT wrapper.
3. If response has `tool_calls`, for each: `executor.execute(call)` → append `role: tool` messages.
4. Loop until no tool_calls or `max_rounds`.
5. Return final assistant text.

**Prompt fallback mode** (no native tools):

1. Inject tool catalog into system prompt.
2. Model returns fenced block:

```yaml
tool_call:
  name: filesystem__read_file
  arguments:
    path: ./files/notes.txt
```

3. `prompt_protocol.parse_tool_call(text)` → `MCPToolCall`
4. Execute, append result to user message as `Tool result: ...`
5. Re-call model.

Reuse `ParsingProcessor` patterns from `tests/utils/test_parsing_processor_default_fences.py`.

### 5.7 `agent_tool.py` — `ToolEnabledAgent`

```python
class ToolEnabledAgent(Agent):
    def _initialize_agent_config(self) -> None:
        super()._initialize_agent_config()
        self.mcp_config = self._load_mcp_config_from_yaml()
        self.tool_registry = None  # injected by Cog before run
        self.mcp_executor = None

    def run_model(self) -> None:
        if not self.mcp_config or not self.mcp_config.enabled:
            return super().run_model()
        if self.agent_config.settings.system.debug.mode:
            return super().run_model()
        self.result = ToolLoopRunner(...).run(...)
```

**Injection from Cog** (in `cog.py` before `agent_runner.run_agent`):

```python
if self.mcp_pool:
    agent.tool_registry = self.mcp_registry
    agent.mcp_executor = self.mcp_executor
```

### 5.8 Trail integration

Extend `ThoughtTrailEntry` or add parallel `ToolTrailEntry`:

```python
@dataclass
class ToolTrailEntry:
    agent_id: str
    namespaced_tool: str
    arguments_hash: str      # sha256 of canonical JSON args — not raw secrets
    success: bool
    duration_ms: int
    output_preview: str      # first 500 chars
    error: Optional[str] = None
    execution_order: int = 0
```

`TrailRecorder.record_tool_call(...)` — called from `MCPExecutor`.

### 5.9 `Cog` changes (`cog.py`)

In `_initialize_core_services` or start of `run()`:

```python
self.mcp_pool = None
self.mcp_registry = None
self.mcp_executor = None
if self.cog_config.cog.mcp and self.cog_config.cog.mcp.enabled:
    self.mcp_pool = MCPClientPool.from_config(self.config)
    self.mcp_pool.sync_connect_all()
    self.mcp_registry = MCPToolRegistry(self.mcp_pool)
    self.mcp_registry.refresh()
    self.mcp_executor = MCPExecutor(self.mcp_registry, MCPPolicyEngine.from_config(...))

try:
    ... existing run loop ...
finally:
    if self.mcp_pool:
        self.mcp_pool.sync_disconnect_all()
```

---

## 6. API layer changes

### 6.1 `BaseModel` extension

Add optional method (default raises `NotImplementedError`):

```python
def generate_with_tools(self, messages, tools, **params) -> ModelResponse:
    """Returns object with .text and .tool_calls"""
```

### 6.2 `GPT` / `openai_runtime.py`

Implement using OpenAI Chat Completions `tools` + `tool_choice="auto"`.

Handle parallel tool calls in one response.

Map `tool_calls[].function.arguments` JSON string → dict.

### 6.3 `anthropic_api.py` (if exists)

Implement Anthropic `tools` beta format.

### 6.4 Models without tools

`tool_mode: prompt` in agent mcp config — no changes to API class required.

---

## 7. ConfigManager changes

**Files to modify:**

- `src/agentforge/core/config_manager.py` — load/validate `mcp.yaml`, `mcp_policy.yaml`
- `src/agentforge/config.py` — expose `load_mcp_settings()`
- `src/agentforge/config_structs/agent_config_structs.py` — add `MCPAgentSettings` on `AgentConfig.custom_fields` or explicit field
- `src/agentforge/config_structs/cog_config_structs.py` — `CogMCPSettings`

**Validation rules:**

- Unknown server id in cog/agent → hard error at cog load.
- `legacy_tools` flag in `system.yaml` — if false (default), importing `agentforge.modules.actions` logs critical warning once per process.

---

## 8. Security requirements (mandatory)

| Requirement | Implementation |
|-------------|----------------|
| No arbitrary shell | Do not port `command_executor` to MCP |
| No arbitrary Python | Do not port `python_function` to MCP |
| Allowlist default | `mcp_policy.mode: allowlist` |
| Secret redaction | Never log env values; hash args for trail |
| Timeout all calls | `asyncio.wait_for` per tool call |
| Child process bounds | Optional: max concurrent servers = 5 |
| Path traversal | Filesystem server root must be under `paths.files` — document; optional path guard in policy for `filesystem__*` args containing `..` |
| Legacy gate | `system.yaml`: `legacy_tools: false` blocks Actions module init |

---

## 9. Migration from deprecated tools

| Old | New |
|-----|-----|
| `.agentforge/tools/*.yaml` + Python tools | MCP server packaged or community server |
| `BraveSearch` tool class | `@modelcontextprotocol/server-brave-search` or custom thin MCP server |
| `command_executor` | **No replacement** — use explicit MCP servers with narrow surface |
| `modules/actions.py` workflows | **Cog YAML** — explicit agent flow replaces dynamic action crafting |
| Chroma tool DB | MCP tool registry (in-memory per run) + optional cache later |

**Docs:** `docs/mcp/migration_from_tools.md` with side-by-side example.

---

## 10. CLI (optional but high value — same release or 0.7.1)

Create `src/agentforge/cli.py`:

```bash
agentforge mcp list-servers
agentforge mcp list-tools [--server filesystem]
agentforge mcp call filesystem read_file --args '{"path":"./files/x.txt"}'
agentforge cog run example_mcp_cog --ctx '{"objective":"..."}'
```

Uses same `MCPClientPool` + `MCPExecutor` — dogfoods the bridge.

Fix `setup.py` entry point.

---

## 11. Test plan

### Unit (required)

| Test | Asserts |
|------|---------|
| `test_tool_registry` | Namespacing, filtering |
| `test_policy` | Allowlist deny, max calls, arg key strip |
| `test_executor` | Fake server success/error/timeout |
| `test_tool_loop_native` | Mock model returns 2 tool rounds then text |
| `test_tool_loop_prompt` | Fence parse → execute → final |
| `test_config_loading` | Invalid server id fails validation |

### Integration (mark `@pytest.mark.integration`)

- Spin up fake stdio MCP server from `tests/fixtures/mcp/fake_filesystem_server.py`.
- Run `example_mcp_cog` with `debug.mode: true` simulated model **or** recorded VCR responses.

### Regression

- Existing cog tests still pass with **no** mcp block.
- `pytest -m "not integration"` green in CI.

---

## 12. Implementation phases (agent execution order)

### Phase 1 — Foundation (PR #1)

- [ ] Add `mcp` dependency
- [ ] Create `types.py`, `errors.py`, `transport_stdio.py`, `client_pool.py`
- [ ] Add `mcp.yaml` template + ConfigManager load
- [ ] Unit tests with fake in-process MCP server
- [ ] `agentforge mcp list-tools` CLI stub

### Phase 2 — Policy + registry (PR #2)

- [ ] `tool_registry.py`, `policy.py`, `mcp_policy.yaml`
- [ ] Tests for allowlist intersection (global ∩ cog ∩ agent)

### Phase 3 — Execution loop (PR #3)

- [ ] `executor.py`, `schema_adapter.py`, `tool_loop.py`, `prompt_protocol.py`
- [ ] `ToolEnabledAgent`
- [ ] OpenAI `generate_with_tools`

### Phase 4 — Cog integration (PR #4)

- [ ] `CogMCPSettings`, cog lifecycle pool connect/disconnect
- [ ] `example_mcp_cog.yaml` + integration test
- [ ] TrailRecorder tool entries

### Phase 5 — Hardening + docs (PR #5)

- [ ] `legacy_tools` gate on Actions module
- [ ] `docs/mcp/*` + migration guide
- [ ] Anthropic native tools (if API class present)
- [ ] SSE transport stub or implementation

---

## 13. Acceptance criteria (definition of done)

1. ✅ `ToolEnabledAgent` reads a file via MCP filesystem server in a cog run.
2. ✅ Tool call appears in trail output with hashed args.
3. ✅ Disallowed tool raises `MCPToolDeniedError` before MCP call.
4. ✅ Agent with no `mcp:` block unchanged behavior.
5. ✅ `modules/actions.py` prints deprecation critical when `legacy_tools: false`.
6. ✅ All unit tests pass without network.
7. ✅ Docs published under `docs/mcp/`.
8. ✅ Issue #116 can be commented with migration path link.

---

## 14. Reference code — minimal fake MCP server (for tests)

Implement `tests/fixtures/mcp/fake_echo_server.py` using MCP Python SDK server skeleton:

- Tool `echo` — returns `arguments.message`
- Tool `fail` — raises error for executor tests

Agent runs it via stdio:

```yaml
- id: test_echo
  transport: stdio
  command: python
  args: ["tests/fixtures/mcp/fake_echo_server.py"]
```

---

## 15. Example end-to-end cog

See `.agentforge/setup_files/cogs/example_mcp_cog.yaml` (create per §4.4).

**Prompt agent `research_agent.yaml`:** enable filesystem read-only tools.

**Run script `examples/run_mcp_cog.py`:**

```python
from agentforge.cog import Cog

result = Cog("example_mcp_cog").run(objective="List files in ./files and summarize README")
print(result)
```

---

## 16. Open questions (agent should decide and document in PR)

1. **Sync/async:** sync wrappers vs async `Cog.run()` — recommend sync wrappers for minimal blast radius.
2. **jsonschema validation:** add dependency or skip v1?
3. **Tool result size:** truncate at `max_output_chars` before injecting to model — yes, with "...[truncated]" suffix.
4. **Per-model tool support map:** maintain in `models.yaml` or detect at runtime?

---

## 17. Files to read before coding (AgentForge internals)

| File | Why |
|------|-----|
| `src/agentforge/agent.py` | Lifecycle hooks to extend |
| `src/agentforge/cog.py` | Pool injection point |
| `src/agentforge/core/trail_recorder.py` | Audit extension |
| `src/agentforge/core/config_manager.py` | YAML validation patterns |
| `src/agentforge/apis/openai_api.py` | Native tool calling |
| `src/agentforge/utils/parsing_processor.py` | Prompt fallback parsing |
| `src/agentforge/modules/actions.py` | What to deprecate |
| `tests/conftest.py` | Test env bootstrap |

**External:**

- MCP spec: https://modelcontextprotocol.io/
- Python SDK: https://github.com/modelcontextprotocol/python-sdk
- Issue #116: migration audience

---

## 18. Suggested PR titles (for DataBassGit maintainer)

1. `feat(mcp): add MCP client pool and stdio transport`
2. `feat(mcp): tool registry, policy engine, and executor`
3. `feat(mcp): ToolEnabledAgent with native and prompt tool loops`
4. `feat(mcp): cog-level MCP pool and trail audit entries`
5. `docs(mcp): migration from deprecated tools + security guide`
6. `feat(cli): add agentforge mcp and cog run commands`

---

## 19. Handoff checklist for implementing agent

- [ ] Clone AgentForge `dev` branch
- [ ] Read §1–§3 this document
- [ ] Implement Phase 1 → open PR
- [ ] Continue phases 2–5 sequentially (or parallel if multiple agents: one phase per agent, collator merges)
- [ ] Comment on GitHub issue #116 with link to `docs/mcp/migration_from_tools.md`
- [ ] Bump version `0.6.4` → `0.7.0` in `setup.py` on final merge
- [ ] Do **not** re-enable `command_executor` via MCP

---

*End of handoff — agent-agnostic. Paste this file into any coding agent session with: "Implement AgentForge MCP Bridge per this handoff, starting Phase 1."*