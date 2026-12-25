# Healing Agent — Full Technical Documentation

> **Purpose:** Complete reference for developers onboarding to the project

---

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [Directory Structure](#2-directory-structure)
3. [Installation & Setup](#3-installation--setup)
4. [Entry Point & Usage](#4-entry-point--usage)
5. [Configuration Reference](#5-configuration-reference)
6. [How It Works — Full Pipeline](#6-how-it-works--full-pipeline)
7. [Module Reference](#7-module-reference)
8. [The Interactive Dashboard](#8-the-interactive-dashboard)
9. [The Rethink Server](#9-the-rethink-server)
10. [AI Provider Integration](#10-ai-provider-integration)
11. [Data Models](#11-data-models)
12. [Scoring System](#12-scoring-system)
13. [Testing](#13-testing)
14. [Applications & Use Cases](#14-applications--use-cases)
15. [Known Limitations](#15-known-limitations)

---

## 1. Project Overview

Healing Agent is an AI-powered Python library that automatically detects, diagnoses, and fixes runtime errors. It wraps any Python function with a single decorator. When that function throws an exception, the agent:

- Captures the full error context (source code, arguments, stack trace, variables)
- Generates a human-readable hint explaining the error
- Produces three fix candidates using different AI strategies in parallel
- Executes each candidate in a separate process with a timeout (this is not a security sandbox)
- Scores each candidate across four quality dimensions with strategy-specific weights
- Selects the best fix via a tournament bracket
- Patches the source file in place and re-executes the function automatically
- Generates an interactive browser dashboard showing the full analysis

The developer sees the fix applied and the dashboard open — all without restarting their program.

### Core Design Principles

- **Zero overhead on success** — the decorator is a thin try/except wrapper; no cost when the function works
- **Lazy loading** — config, AI clients, and all repair logic are imported only when an exception occurs
- **Non-destructive** — a timestamped backup is created before any file is modified
- **Graceful degradation** — if multi-strategy repair fails, it falls back to single-strategy; if that fails too, the error is printed and the call returns `None`
- **Provider-agnostic** — the same pipeline works with OpenAI, Azure, Anthropic, Ollama, or LiteLLM

---

## 2. Directory Structure

```
healing-agent/
│
├── healing_agent/                    # Main installable package
│   ├── __init__.py                   # Public API: exports @healing_agent
│   ├── healing_agent.py              # Decorator implementation — the entry point
│   ├── healing_agent_config.py       # All user-facing configuration (edit this)
│   ├── config_loader.py              # Loads healing_agent_config.py at runtime
│   ├── ai_broker.py                  # Unified AI provider interface
│   ├── ai_code_fixer.py              # Single-strategy fallback fixer
│   ├── ai_hint_generator.py          # Generates plain-English error hints
│   ├── ai_fix_saver.py               # Saves AI-generated fixes to _healing_agent_fixes/
│   ├── exception_handler.py          # Captures full error context via AST + inspect
│   ├── exception_saver.py            # Persists exception context as JSON
│   ├── code_backup.py                # Creates timestamped backup before patching
│   ├── code_replacer.py              # Replaces function in source file via AST
│   ├── server.py                     # HTTP rethink server (port 7331)
│   │
│   ├── agent_tools/                  # Utility tools invoked during repair
│   │   ├── tool_check_env_variables.py      # Validates required env vars
│   │   ├── tool_install_missing_module.py   # Auto-installs missing pip packages
│   │   ├── tool_json_fixer.py               # Repairs malformed JSON strings
│   │   └── tool_list_files_functions.py     # Lists project files/functions for context
│   │
│   ├── dashboard/                    # Dashboard generation subsystem
│   │   ├── __init__.py               # Exports all 5 dashboard classes
│   │   ├── dashboard_builder.py      # Orchestrates HTML/CSS/JS generation
│   │   ├── complexity_analyzer.py    # Big-O detection + real timeit benchmarking
│   │   ├── logic_interpreter.py      # AI explanation of what the fix does
│   │   ├── algorithm_generator.py    # Converts code to plain-English steps
│   │   └── semantic_analyzer.py      # AST-based syntax + semantic validation
│   │
│   └── multi_strategy/               # Multi-candidate repair engine
│       ├── __init__.py
│       ├── data_models.py            # Dataclasses: Strategy, CandidatePatch, etc.
│       ├── repair_orchestrator.py    # Coordinates all 6 repair phases
│       ├── patch_generator.py        # Parallel candidate generation
│       ├── isolation_executor.py     # Subprocess sandbox execution
│       ├── scoring_engine.py         # 4-layer scoring with per-strategy weights
│       ├── tournament_selector.py    # Single-elimination bracket selection
│       └── utils/
│           ├── similarity.py         # AST-level code similarity (difflib + AST)
│           ├── complexity.py         # Cyclomatic complexity via radon
│           └── test_executor.py      # pytest/unittest runner utilities
│
├── examples/
│   └── complex_graph_analytics.py   # Demo: social network analysis with KeyError bug
│
├── tests/                            # Unit and integration tests
│   ├── test_isolation_executor.py
│   ├── test_multi_strategy_integration.py
│   ├── test_multi_strategy_standalone.py
│   ├── test_patch_generator.py
│   ├── test_properties_generation.py
│   └── test_properties_isolation.py
│
├── scripts/                          # Test and utility scripts
│   ├── test_runner.py                # Runs all tests
│   ├── overall_test.py               # End-to-end test suite
│   ├── test_file_generator.py        # Generates test scaffolding
│
├── pyproject.toml                    # Package metadata (hatchling build backend)
└── README.md                         # Quick-start guide
```

### Runtime-Generated Directories (gitignored)

```
_healing_agent_dashboards/    # One folder per repair run, contains index.html + data.json
_healing_agent_fixes/         # Saved AI-generated fix files (.py)
_healing_agent_backups/       # Timestamped backups of patched source files
_healing_agent_exceptions/    # JSON snapshots of exception contexts
```

---

## 3. Installation & Setup

### Requirements

- Python >= 3.9
- pip or uv

### Install from source

```bash
git clone <repo-url>
cd healing-agent
pip install -e .
```

### Install from PyPI

```bash
pip install healing_agent
```

### Dependencies (from pyproject.toml)

| Package | Purpose |
|---|---|
| `openai>=1.12.0` | OpenAI and Azure OpenAI API client |
| `astor` | AST-to-source for Python < 3.9 |
| `requests>=2.28.2` | HTTP calls (Ollama cloud, LiteLLM) |
| `radon` | Cyclomatic complexity calculation |

### Configure your AI provider

Open `healing_agent/healing_agent_config.py` and set:

```python
AI_PROVIDER = "ollama"   # Change to your provider
```

Then fill in the matching config block (see Section 5 and Section 10).

---

## 4. Entry Point & Usage

### Basic usage

```python
from healing_agent import healing_agent

@healing_agent
def my_function(data):
    # your code here
    return process(data)
```

That's the entire integration. The decorator is imported from `healing_agent/__init__.py` which re-exports it from `healing_agent/healing_agent.py`.

### Using on a file in any directory

**Option A — Install once, use anywhere:**
```bash
pip install -e /path/to/healing-agent
```
Then `from healing_agent import healing_agent` works in any Python file.

**Option B — No install, path injection:**
```python
import sys
sys.path.insert(0, '/absolute/path/to/healing-agent')
from healing_agent import healing_agent
```

### Local config overrides

You can pass config overrides directly to the decorator:

```python
@healing_agent(DEBUG=True, AUTO_FIX=False)
def my_function():
    ...
```

These override the values in `healing_agent_config.py` for this specific function only.

### What happens at runtime

```
Normal call:   func(*args) → result          # zero overhead, no imports
Exception:     func(*args) → exception
               → healing agent activates
               → captures context
               → generates hint
               → runs repair pipeline
               → patches file
               → reloads module
               → re-executes func(*args) → result
               → opens dashboard
```

---

## 5. Configuration Reference

All configuration lives in `healing_agent/healing_agent_config.py`. This file is loaded lazily — only when an exception occurs.

### Core Settings

| Key | Type | Default | Description |
|---|---|---|---|
| `AI_PROVIDER` | str | `"ollama"` | Which AI backend to use: `"openai"`, `"azure"`, `"anthropic"`, `"ollama"`, `"litellm"` |
| `AUTO_FIX` | bool | `True` | Automatically apply the fix and re-execute. If False, only generates and saves the fix |
| `AUTO_SYSCHANGE` | bool | `False` | Auto-install missing Python modules via pip when `ImportError` occurs |
| `MAX_ATTEMPTS` | int | `3` | Maximum fix attempts before giving up |
| `DEBUG` | bool | `True` | Verbose logging of all pipeline steps |
| `BACKUP_ENABLED` | bool | `True` | Create timestamped backup before patching |
| `SAVE_EXCEPTIONS` | bool | `True` | Save exception context JSON to `_healing_agent_exceptions/` |
| `SAVE_AI_FIXES` | bool | `True` | Save generated fix code to `_healing_agent_fixes/` |
| `MULTI_STRATEGY_ENABLED` | bool | `True` | Use 3-candidate repair. If False, uses single-strategy fallback |

### Multi-Strategy Config

```python
MULTI_STRATEGY_CONFIG = {
    "num_candidates": 3,              # Number of parallel candidates
    "generation_timeout": 60.0,       # Max seconds for all candidate generation
    "execution_timeout": 5.0,         # Max seconds per candidate subprocess run
    "scoring_weights": {              # Base weights (overridden per strategy)
        "semantic_syntactic": 0.3,
        "complexity": 0.3,
        "logic_interpretation": 0.3,
        "test_passage": 0.1
    },
    "tie_breaker": "similarity",      # "similarity" | "complexity" | "generation_order"
    "complexity_penalty_rate": 0.1,
    "strategies": {
        "conservative": {"temperature": 0.2, "prompt_suffix": "..."},
        "creative":     {"temperature": 0.9, "prompt_suffix": "..."},
        "focused":      {"temperature": 0.5, "prompt_suffix": "..."}
    }
}
```

### Dashboard Config

```python
DASHBOARD_CONFIG = {
    "enabled": True,
    "auto_open": True,                # Open browser automatically
    "output_dir": "_healing_agent_dashboards",
    "theme": "light",                 # "light" | "dark"
    "draggable_panels": True,
    "enable_rethink": True,
    "max_rethink_attempts": 3,
    "complexity_input_sizes": [10, 100, 1000, 10000],
    "algorithm_max_steps": 10
}
```

### System Prompts

```python
SYSTEM_PROMPTS = {
    "code_fixer": "...",   # Used for candidate generation — returns only code
    "analyzer":   "...",   # Used for logic interpretation — returns explanation text
    "report":     "..."    # Used for error reporting
}
```

The `"analyzer"` role is critical — the logic interpreter and algorithm generator both use it so the AI returns natural language instead of code.

---

## 6. How It Works — Full Pipeline

### Phase 0: Normal Execution (no cost)

```python
@wraps(func)
def wrapper(*args, **kwargs):
    try:
        return func(*args, **kwargs)   # ← this is all that runs normally
    except Exception as e:
        ...                            # ← only activates on exception
```

The decorator adds a single try/except. All imports, config loading, and AI calls are deferred until an exception actually occurs.

---

### Phase 1: Context Capture (`exception_handler.py`)

When an exception is caught, `capture_context()` builds a rich dictionary containing everything the AI needs to understand the error:

**What gets captured:**

| Field | Source | Content |
|---|---|---|
| `function_info.source_code` | AST parse of source file | Complete function definition |
| `function_info.signature` | `inspect.signature()` | Parameter names and types |
| `function_info.starting_line_number` | AST node `.lineno` | Line where function starts |
| `function_arguments` | `inspect.getcallargs()` | All args with values and types |
| `error.type` | `sys.exc_info()` | Exception class name |
| `error.message` | `str(exception)` | Exception message |
| `error.traceback` | `traceback.format_exc()` | Full stack trace |
| `error.error_line` | `traceback.extract_tb()` | The exact line that crashed |
| `error.line_number` | Frame inspection | Line number in file |
| `variables.locals` | `frame.f_locals` | Local variables at crash point |
| `variables.globals` | `frame.f_globals` | Module-level globals |

**Special handling for known error types:**

- `json.JSONDecodeError` → captures the malformed JSON string
- `requests.HTTPError` → captures request method, URL, headers, response status
- `requests.ConnectionError` → captures connection details
- `FileNotFoundError` → captures filename, errno, strerror
- `KeyError`, `ValueError`, `TypeError` → captures `.args`

---

### Phase 2: Hint Generation (`ai_hint_generator.py`)

Before any fix attempt, a quick AI call generates a human-readable explanation of what went wrong and how to fix it. This is printed to the console immediately:

```
♣ The Agent's hint: The crash happens because edge['weight'] assumes the key
exists, but the edges dict only has 'src', 'dst', 'type'. Use edge.get('weight', 1.0).
```

This uses the `"analyzer"` system prompt role.

---

### Phase 3: Multi-Strategy Candidate Generation (`patch_generator.py`)

`PatchGenerator.generate_candidates()` spawns a `ThreadPoolExecutor` with one thread per candidate. Each thread calls `_generate_single_candidate()` with a different strategy.

**Strategy definitions:**

| Strategy | Temperature | Prompt Suffix |
|---|---|---|
| Conservative | 0.2 | "Make minimal changes. Preserve original structure." |
| Creative | 0.9 | "Consider alternative approaches. Think creatively." |
| Focused | 0.5 | "Focus on the specific error context. Targeted fix." |

**Prompt construction:**

Each candidate gets the same base prompt (function source, error details, arguments, traceback, AI hint) plus the strategy's suffix appended. Temperature is injected into the provider-specific config dict before the AI call.

**Validation:**

Generated code is compiled with `compile(code, '<string>', 'exec')` to catch syntax errors before the candidate is accepted. Invalid candidates are discarded silently.

**Timeout:**

All threads share a single `generation_timeout` (default 60s). Each thread's `future.result(timeout=remaining)` uses the remaining time budget.

---

### Phase 4: Isolation Execution (`isolation_executor.py`)

Each candidate is executed in a **completely separate subprocess** to prevent crashes from affecting the main process.

**Execution flow:**

1. `tempfile.mkdtemp()` creates an isolated directory
2. An execution script is written to `execute_candidate.py`:
   - Contains the candidate code
   - Reconstructs the original function arguments from the context JSON
   - Calls the function and captures the result or exception
   - Outputs a JSON result block between `__RESULT_START__` and `__RESULT_END__` markers
3. `subprocess.Popen([sys.executable, script_path])` runs it
4. `process.communicate(timeout=execution_timeout)` waits with a hard timeout
5. On timeout: `process.kill()` + `process.wait()`
6. Output is parsed to extract `success`, `exception_type`, `return_value`

**Test discovery:**

After execution, the executor searches for test files matching:
- `test_{function_name}.py`
- `test_*{function_name}*.py`
- `*_test.py`

in `tests/`, `test/`, and `.` directories. Found tests are run via pytest (preferred) or unittest fallback. Results feed into the test passage score.

**Cleanup:**

`executor.cleanup()` removes all temp directories and terminates any lingering subprocesses.

---

### Phase 5: Analysis (`repair_orchestrator.py` → `dashboard/`)

Each candidate is analyzed by four components in sequence:

#### Semantic Analyzer (`semantic_analyzer.py`)

Parses the candidate code with `ast.parse()` and checks:
- Syntax validity (parse success = True)
- Undefined variable references (walks AST, checks Name nodes against known scope)
- Missing imports
- Presence of docstring
- Statement count, function count, class count

Returns a score from 0.0 to 1.0. Syntax failure = 0.0, all checks pass = 1.0.

#### Complexity Analyzer (`complexity_analyzer.py`)

**Static analysis:**
- Loop nesting depth via iterative AST walk (stack-based, avoids Python recursion limit)
  - 0 loops → O(1), 1 loop → O(n), 2 nested → O(n²), 3 nested → O(n³)
  - Recursive calls → O(2^n)
- Space complexity: detects list/dict comprehensions and explicit `list()`/`dict()` allocations
- Cyclomatic complexity: uses `radon.complexity.cc_visit()`

**Real benchmarking:**
- `benchmark_execution_time()` calls `exec()` on the candidate code to get the function object
- Uses `timeit.timeit(func, number=reps)` at n=10, 100, 1000, 10000
- Fewer repetitions for larger n (20 reps at n=10, 3 reps at n=10000)
- Results stored as `complexity_by_input: {10: 0.0023, 100: 0.021, ...}` in ms
- Falls back to formula-based estimates if execution fails

#### Logic Interpreter (`logic_interpreter.py`)

Calls the AI with the `"analyzer"` system role and a structured prompt asking for:
- `INTERPRETATION:` — one paragraph explaining what the function does
- `CONFIDENCE:` — 0.0 to 1.0
- `KEY_LOGIC:` — numbered list of key steps

**Parser robustness:** The AI (especially Ollama) often returns markdown bold headers like `**INTERPRETATION**` instead of `INTERPRETATION:`. The parser normalises headers by stripping `**` markers and trailing colons before matching. If structured parsing finds nothing but the response is substantial (>50 chars), the raw response is used as the interpretation.

**Scoring:** `0.4 * (has_interpretation) + 0.3 * confidence + 0.3 * (has_key_logic)`

#### Algorithm Generator (`algorithm_generator.py`)

Calls the AI with the `"analyzer"` role asking for a numbered step-by-step algorithm (max 10 steps) in plain English. Parses `SUMMARY:` and `STEPS:` sections. Multiple fallback strategies handle different AI response formats.

---

### Phase 6: Scoring (`scoring_engine.py`)

Each candidate receives a total score computed from 4 layers. The key innovation is **per-strategy weights** — each strategy is evaluated on what it's supposed to be good at:

| Layer | Conservative | Creative | Focused |
|---|---|---|---|
| Semantic/Syntactic | **45%** | 20% | 25% |
| Complexity | 20% | 20% | **45%** |
| Logic Interpretation | 25% | **50%** | 20% |
| Test Passage | 10% | 10% | 10% |

**Rationale:**
- Conservative patches make minimal changes → correctness (semantic) matters most
- Creative patches take novel approaches → the AI's understanding (logic) matters most
- Focused patches target efficiency → algorithmic quality (complexity) matters most

Total score = weighted sum / sum of weights (normalized to 0.0–1.0).

---

### Phase 7: Tournament Selection (`tournament_selector.py`)

Candidates are sorted by total score (descending) to seed the bracket. Then single-elimination rounds run until one candidate remains.

**Match logic:**
1. Compare `total_score` — higher wins
2. If tied: apply `tie_breaker` config (`"similarity"` = logic score, `"complexity"` = complexity score, `"generation_order"` = first candidate)
3. All matches are recorded as `TournamentMatch` objects for the dashboard

---

### Phase 8: Apply Fix (`code_replacer.py`, `code_backup.py`)

**Backup:** `code_backup.py` copies the original file to `_healing_agent_backups/{filename}.{timestamp}.py`.

**Replacement:** `function_replacer()` in `code_replacer.py`:
1. Reads the source file
2. Parses it with `ast.parse()`
3. Parses the winner's code with `ast.parse()`
4. Finds the target `ast.FunctionDef` node by name
5. Replaces it in the AST
6. Converts back to source: `ast.unparse()` on Python ≥3.9, `astor.to_source()` on older versions
7. Writes the file back

**Module reload:**
1. Gets the module object from `sys.modules`
2. Creates a new module spec from the file path
3. Executes the module into a new module object
4. Replaces the entry in `sys.modules`
5. Retrieves the updated function with `getattr(new_module, func.__name__)`
6. Calls it with the original `*args, **kwargs`

The program continues running with the fix applied — no restart needed.

---

### Phase 9: Dashboard Generation (`dashboard_builder.py`)

Creates a timestamped folder in `_healing_agent_dashboards/` containing:

- `index.html` — all dashboard data embedded as a JSON literal in a `<script>` tag
- `dashboard.css` — responsive styles, light/dark theme
- `dashboard.js` — all panel logic, Chart.js integration, diff engine
- `data.json` — raw analysis data for debugging

The browser is opened via `webbrowser.open(file_url)`.

---

## 7. Module Reference

### `healing_agent.py` — Decorator

The `healing_agent` function supports two call styles:

```python
@healing_agent                          # no arguments
@healing_agent(DEBUG=True, AUTO_FIX=False)  # with config overrides
```

Internally it uses a double-decorator pattern: if called with no arguments, `func` is passed directly; if called with keyword arguments, it returns a decorator.

Key responsibilities:
- Wraps function in try/except
- Calls `load_config()` lazily on first exception
- Merges local config overrides
- Orchestrates all phases in sequence
- Handles module reload and re-execution
- Prints all `♣` prefixed status messages

---

### `exception_handler.py` — Context Capture

`capture_context(func, args, kwargs, config, error)` → `Dict`

Uses `get_function_source()` which first tries AST parsing of the source file (more reliable than `inspect.getsource()` for decorated functions), then falls back to `inspect.getsourcelines()`.

The returned context dict is the single source of truth passed through the entire pipeline.

---

### `ai_broker.py` — Provider Abstraction

`get_ai_response(prompt, config, system_role="code_fixer")` → `str`

Routes to the correct provider based on `config['AI_PROVIDER']`. Each provider function handles its own retry logic via the `@handle_connection_errors` decorator.

**Critical detail for Ollama:** Ollama's basic API has no system message support. The broker prepends the system prompt directly into the user prompt:
```python
full_prompt = f"{system_prompt}\n\n{prompt}"
```
This is why the `"analyzer"` role works correctly with Ollama — the instruction is part of the prompt text itself.

---

### `code_replacer.py` — AST-Based Patching

Two public functions:

`decorator_checker(file_path)` — ensures every top-level function has exactly one `@healing_agent` decorator. Adds missing ones, removes duplicates.

`function_replacer(context, fixed_code)` — replaces a named function in a source file. Uses AST round-trip (parse → modify → unparse) rather than text manipulation, which handles indentation and formatting correctly.

---

### `multi_strategy/data_models.py` — Type Definitions

| Class | Fields | Purpose |
|---|---|---|
| `Strategy` | `name`, `temperature`, `prompt_modifier`, `model_params` | Defines one generation strategy |
| `CandidatePatch` | `code`, `strategy`, `generation_time`, `metadata` | One generated fix candidate |
| `TestResults` | `total`, `passed`, `failed`, `errors` | Test run outcome |
| `ExecutionResult` | `success`, `exception_type`, `return_value`, `execution_time`, `test_results` | Subprocess execution outcome |
| `CandidateScore` | `test_score`, `exception_score`, `similarity_score`, `complexity_score`, `total_score`, `criterion_weights` | Scoring breakdown |
| `TournamentMatch` | `candidate_a`, `candidate_b`, `score_a`, `score_b`, `winner`, `reason` | One tournament match record |
| `PerformanceMetrics` | `total_time`, `generation_time`, `execution_time`, `scoring_time`, `selection_time` | Timing data |

**Note on field reuse:** `CandidateScore.exception_score` stores the semantic score, and `similarity_score` stores the logic interpretation score. These fields were repurposed from the original single-strategy system.

---

## 8. The Interactive Dashboard

The dashboard is a self-contained single-page application. All data is embedded in the HTML — no server required to view it.

### Panel 1 — Winner Highlight

Shows the winning strategy name, total score, and a 4-cell score breakdown grid (Semantic, Complexity, Logic, Tests) for the winner.

### Panel 2 — Algorithm (Step-by-Step)

Displays the winner's fix as a numbered plain-English algorithm (up to 10 steps) generated by the Algorithm Generator. Each step is rendered with a CSS counter and left border accent.

### Panel 3 — Complexity Chart

A Chart.js line chart showing execution time (ms) vs input size (n=10, 100, 1000, 10000) for all 3 candidates.

- The times are estimates from the Big-O class, not measurements
- If benchmarking failed: falls back to formula-based estimates scaled by cyclomatic complexity so lines visually differ
- Each candidate gets a distinct color (purple/pink/blue); winner has a thicker line
- Tooltips show exact ms values

Below the chart: winner's time complexity, space complexity, and cyclomatic complexity.

### Panel 4 — AI Logic Interpretation

The AI's plain-English explanation of what the winning fix does and how it handles the original error. A confidence indicator shows green (≥0.7) or yellow (<0.7).

### Panel 5 — Rethink Solution

A textarea where the developer describes a different goal. On click:
1. POSTs to `http://localhost:7331/rethink` with the goal + winner code
2. If server responds: shows new code inline with a summary
3. If server not running: shows a clean yellow box with the goal text to copy

### Panel 6 — Healing Process

Timeline showing all 4 phases (Generation → Execution → Scoring → Selection). Below it: a card for each candidate showing strategy name, total score, and all 4 layer scores.

### Panel 7 — Code Diff

A dropdown to select any candidate. Shows a color-coded line diff against the original buggy code:
- Green lines (`+`) = added by the fix
- Red lines (`-`) = removed from the original
- Gray lines = unchanged context (3 lines around each change)
- `@@ ... @@` separators between change hunks

Uses an LCS (Longest Common Subsequence) algorithm implemented in JavaScript, capped at 400 lines per file for performance.

---

## 9. The Rethink Server

`healing_agent/server.py` implements a minimal HTTP server using Python's built-in `http.server`.

### Starting it

```bash
python -m healing_agent.server           # default port 7331
python -m healing_agent.server --port 8080
```

### API

**POST /rethink**

Request body:
```json
{
  "goal": "Use Dijkstra instead of Floyd-Warshall for sparse graphs",
  "winner_code": "def analyze_social_network(...): ...",
  "function_name": "analyze_social_network",
  "error_type": "KeyError",
  "error_message": "'weight'"
}
```

Response:
```json
{
  "code": "def analyze_social_network(...): ...",
  "summary": "Replaced Floyd-Warshall with Dijkstra using heapq priority queue"
}
```

### How it works

1. Builds a prompt: "User is not satisfied. Their goal: {goal}. Current code: {winner_code}. Rewrite to satisfy the goal while fixing the original bug."
2. Calls `get_ai_response(prompt, config, 'code_fixer')` — returns only code
3. Strips any markdown fences the model added
4. Makes a second quick AI call for a one-line summary
5. Returns both as JSON

CORS headers are set to `*` so the dashboard (served as a `file://` URL) can POST to it.

### Example rethink prompts

```
Replace Floyd-Warshall with Dijkstra's algorithm using heapq for sparse graphs.

Return only the top 5 most influential nodes with PageRank score and community membership.

Add strict input validation: raise ValueError if nodes is empty or any edge weight is negative.

Optimize for memory: replace the O(n²) adjacency matrix with a sparse dict representation.
```

---

## 10. AI Provider Integration

All providers are accessed through `get_ai_response(prompt, config, system_role)` in `ai_broker.py`.

### OpenAI

```python
AI_PROVIDER = "openai"
OPENAI = {
    "api_key": os.getenv("OPENAI_API_KEY", "sk-..."),
    "model": "gpt-4o-mini",
}
```

Uses `openai.OpenAI` client with `chat.completions.create()`.

### Azure OpenAI

```python
AI_PROVIDER = "azure"
AZURE = {
    "api_key": os.getenv("AZURE_OPENAI_API_KEY", "..."),
    "endpoint": os.getenv("AZURE_OPENAI_ENDPOINT", "https://xxx.openai.azure.com"),
    "deployment_name": "gpt-4o-mini",
    "api_version": "2024-02-01"
}
```

Uses `openai.AzureOpenAI` client.

### Anthropic

```python
AI_PROVIDER = "anthropic"
ANTHROPIC = {
    "api_key": os.getenv("ANTHROPIC_API_KEY", "..."),
    "model": "claude-2"
}
```

Uses `anthropic.Anthropic` client with `messages.create()`.

### Ollama (local or cloud)

```python
AI_PROVIDER = "ollama"
OLLAMA = {
    "host": "https://ollama.com/api/generate",  # or "http://localhost:11434"
    "model": "llama3",
    "api_key": "...",   # only needed for cloud Ollama
    "timeout": 120
}
```

If the `ollama` Python package is installed, uses `ollama.chat()` for local models. Otherwise falls back to `requests.post()` for cloud/remote Ollama.

**Important:** Ollama ignores system messages. The broker prepends the system prompt to the user prompt as plain text.

### LiteLLM

```python
AI_PROVIDER = "litellm"
LITELLM = {
    "api_key": "...",
    "model": "gpt-4",
    "api_base": None   # optional custom endpoint
}
```

Uses `litellm.completion()` which supports 100+ models through a unified interface.

### Connection Error Handling

All provider functions are wrapped with `@handle_connection_errors(provider_name)` which:
- Catches `httpx.ConnectError`, `requests.ConnectionError`, `requests.Timeout`, `openai.APIConnectionError`
- Waits 2 seconds
- Retries once
- Raises on second failure

---

## 11. Data Models

### Context Dictionary Structure

The context dict produced by `exception_handler.py` and passed through the entire pipeline:

```python
{
    "timestamp": "2026-04-04T11:23:45.123456",
    "python_version": "3.11.0",
    "platform": "win32",
    "capture_type": "error",

    "function_info": {
        "name": "analyze_social_network",
        "qualname": "analyze_social_network",
        "module": "__main__",
        "filename": "/path/to/file.py",
        "starting_line_number": 12,
        "source_code": "def analyze_social_network(...):\n    ...",
        "signature": "(nodes, edges, query_config)",
        "source_lines": {12: "def analyze_social_network(", ...}
    },

    "function_arguments": {
        "nodes": {"value": "[{'id': 'alice', ...}]", "type": "list"},
        "edges": {"value": "[{'src': 'alice', ...}]", "type": "list"},
        "query_config": {"value": "{'damping': 0.85, ...}", "type": "dict"}
    },

    "error": {
        "type": "KeyError",
        "message": "'weight'",
        "traceback": "Traceback (most recent call last):\n  ...",
        "line_number": 34,
        "file": "/path/to/file.py",
        "function_name": "analyze_social_network",
        "error_line": "w = edge['weight']",
        "exception_attrs": {"args": ("weight",)},
        "traceback_frames": [{"filename": "...", "line_number": 34, ...}],
        "keyerror_details": {"args": ("weight",)}
    },

    "variables": {
        "locals": {"edge": {"type": "dict", "value_preview": "{'src': 'alice', ...}"}},
        "globals": {"nodes": {"type": "list", "value_preview": "[...]"}}
    },

    "ai_hint": "The crash happens because...",
    "fixed_code": "def analyze_social_network(...):\n    ...",
    "backup_path": "/path/to/backup.py"
}
```

---

## 12. Scoring System

### Layer 1: Semantic/Syntactic Score

| Condition | Score |
|---|---|
| Syntax error (parse fails) | 0.0 |
| Syntax valid, semantic issues | 0.5 |
| Syntax valid, no issues detected | 1.0 |

Semantic issues include: undefined variable references, missing imports detected by AST walk.

### Layer 2: Complexity Score

Weighted combination:
- Time complexity score (40%): O(1)=1.0, O(log n)=0.9, O(n)=0.7, O(n log n)=0.5, O(n²)=0.3, O(n³)=0.1, O(2^n)=0.05
- Space complexity score (30%): same scale
- Cyclomatic complexity score (30%): ≤5=1.0, ≤10=0.8, ≤20=0.5, >20=0.2

### Layer 3: Logic Interpretation Score

`0.4 * has_interpretation + 0.3 * confidence + 0.3 * has_key_logic`

Where `has_interpretation` = 1.0 if interpretation text > 50 chars, 0.5 if > 0 chars, 0 otherwise.

### Layer 4: Test Passage Score

`passed / total` if tests exist, `0.5` (neutral) if no tests found.

### Per-Strategy Weights

```
Conservative: semantic=0.45, complexity=0.20, logic=0.25, test=0.10
Creative:     semantic=0.20, complexity=0.20, logic=0.50, test=0.10
Focused:      semantic=0.25, complexity=0.45, logic=0.20, test=0.10
```

### Tournament Tie-Breaking

1. Compare `total_score` — higher wins
2. If equal: compare `tie_breaker` field (default: `similarity_score` = logic score)
3. If still equal: first candidate by generation order wins

---

## 13. Testing

### Running tests

```bash
python scripts/test_runner.py        # all tests
python scripts/overall_test.py       # end-to-end suite
```

Or directly:
```bash
python -m pytest tests/ -v
```

### Test files

| File | What it tests |
|---|---|
| `test_isolation_executor.py` | Subprocess execution, timeout handling, temp dir cleanup |
| `test_multi_strategy_integration.py` | Full pipeline integration with mock AI |
| `test_multi_strategy_standalone.py` | Orchestrator config validation, defaults |
| `test_patch_generator.py` | Candidate generation, strategy distribution, syntax validation |
| `test_properties_generation.py` | Property-based tests for patch generation (Hypothesis) |
| `test_properties_isolation.py` | Property-based tests for isolation executor (Hypothesis) |

### Property-Based Testing

The project uses [Hypothesis](https://hypothesis.readthedocs.io/) for property-based testing. These tests generate random inputs to verify invariants like:
- Isolation executor always cleans up temp directories
- Patch generator never returns candidates with syntax errors
- Timeout enforcement is respected within a tolerance

---

## 14. Applications & Use Cases

### Development Workflow

Wrap functions under active development. When they crash during testing, the agent fixes them automatically and shows you exactly what changed. Eliminates the edit-run-debug cycle for common error types.

### Production Error Recovery

Decorate critical functions in production services. When they fail, the agent attempts a fix and logs the full context. The backup system ensures the original code is always recoverable.

### Code Review Aid

The dashboard's diff panel shows what each strategy changed differently. The algorithm panel explains the fix in plain English. Useful for reviewing AI-generated patches before accepting them into version control.

### Onboarding & Learning

The logic interpretation and algorithm panels explain complex code in plain English. New team members can use the dashboard to understand unfamiliar functions without reading every line.

### Performance Analysis

The complexity chart shows execution times estimated from the Big-O class across input sizes for each candidate. Makes it easy to compare performance tradeoffs between fix strategies — e.g., a creative fix might be more readable but slower than a focused fix.

### Iterative Refinement

The Rethink feature lets you guide the AI toward a specific implementation approach without rerunning the full repair pipeline. Useful when the automatic fix is correct but not the approach you want.

### Error Pattern Analysis

The `_healing_agent_exceptions/` directory accumulates JSON snapshots of every exception. These can be analyzed to identify recurring error patterns in a codebase.

---

## 15. Known Limitations

### Subprocess Argument Reconstruction

The isolation executor reconstructs function arguments by serializing them to JSON (`json.dumps(args_dict, default=str)`). This means:
- Non-JSON-serializable arguments (custom objects, file handles, etc.) are converted to their string representation
- The reconstructed argument may not be identical to the original
- Functions with complex object arguments may not execute correctly in isolation

### AST Round-Trip Formatting

`ast.unparse()` (Python ≥3.9) produces valid but not always identically formatted code. Comments in the original function are lost during the AST round-trip. The backup system preserves the original.

### Ollama System Prompt

Ollama's API doesn't support system messages natively. The workaround (prepending to user prompt) works but may produce slightly different behavior than providers with proper system message support.

### Test Timeout

The default `execution_timeout` is 5 seconds. Functions that legitimately take longer (e.g., ML training, large data processing) will always time out during candidate evaluation, resulting in neutral test scores (0.5) for all candidates.

### Module Reload Scope

The module reload after fix application only works when the decorated function is in a module that's in `sys.modules`. Functions defined in `__main__` scripts reload correctly. Functions in complex package hierarchies with circular imports may fail to reload.

### Single Function Scope

The agent fixes one function at a time — the one that raised the exception. Bugs that span multiple functions or require changes to multiple files are not handled.
