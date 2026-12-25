# Healing Agent: multi-strategy repair

A Python decorator that catches a runtime error, asks an AI model for three different fixes, scores them, applies the best one, and shows the comparison in a dashboard.

This was our final-year team project at VIT. It extends the open source [healing-agent](https://github.com/matebenyovszky/healing-agent) by Máté Benyovszky.

## What we added

The original project (version 0.2.6) provides the `@healing_agent` decorator, error capture, AI provider support, backups and single-fix repair. On top of it, we added:

- **Multi-strategy repair** (`healing_agent/multi_strategy/`): conservative, creative and focused fixes generated in parallel, run in separate processes, scored and compared in a tournament
- **Dashboard** (`healing_agent/dashboard/`): scores, code differences, estimated complexity and a plain-English explanation of each fix
- **Rethink server** (`healing_agent/server.py`): asks for a new fix that follows your own goal
- **Tests** (`tests/`): unit and property-based tests for the new parts
- Changes to the Ollama connection and to how a fixed function is written back to the file

## My part

I worked mainly on the frontend and the recalculation. My teammates built most of the backend.

## How It Works

1. Wrap any function with `@healing_agent`
2. When it crashes, the agent captures full context (stack trace, args, source code)
3. Three fix candidates are generated in parallel, each with its own prompt — **conservative**, **creative**, **focused**
4. Each candidate is run in a separate process, and those that still crash are dropped if any other works
5. The rest are scored across 4 layers with strategy-specific weights:
   - Conservative → semantic correctness weighted highest (45%)
   - Creative → logic interpretation weighted highest (50%)
   - Focused → complexity weighted highest (45%)
6. The winner is applied automatically and an interactive dashboard opens

---

## Quick Start

```bash
# Install
pip install -e .

# Copy the settings template, then choose your AI provider in the copy
cp healing_agent/config_template.py healing_agent/healing_agent_config.py
# Supported: OpenAI, Azure OpenAI, Anthropic, Ollama, LiteLLM

# Run the demo
python examples/complex_graph_analytics.py
```

---

## Using on Any Buggy File

**Option 1 — Install once, use anywhere (recommended)**

```bash
# From the healing-agent project root
pip install -e .
```

Then in any Python file on your system:

```python
from healing_agent import healing_agent

@healing_agent
def your_buggy_function(...):
    ...
```

Run it normally:

```bash
python /path/to/your/buggy_file.py
```

**Option 2 — No install, add a path line**

```python
import sys
sys.path.insert(0, '/absolute/path/to/healing-agent')  # project root

from healing_agent import healing_agent

@healing_agent
def your_buggy_function(...):
    ...
```

The decorator handles everything automatically — catches the exception, generates 3 fix candidates, scores them, applies the winner, and opens the dashboard.

---

## Interactive Dashboard

After each repair, a dashboard opens in your browser showing:

- **Winner** — winning strategy, total score, per-layer breakdown
- **Algorithm** — step-by-step plain-English explanation of the fix
- **Complexity Chart** — estimated execution time vs input size for all 3 candidates
- **AI Logic Interpretation** — what the AI understood about the fix
- **Code Diff** — dropdown to compare any candidate against the original buggy code
- **Rethink** — regenerate the fix with a custom goal (requires the rethink server)

### Rethink Server

To use the Rethink feature in the dashboard:

```bash
python -m healing_agent.server
```

Then type your goal in the dashboard's Rethink panel and click "Rethink Solution".

---

## Project Structure

```
healing_agent/               # Main package
├── healing_agent.py         # @healing_agent decorator
├── ai_broker.py             # AI provider abstraction (OpenAI/Azure/Anthropic/Ollama/LiteLLM)
├── ai_code_fixer.py         # Code fixing logic
├── ai_hint_generator.py     # Error hint generation
├── exception_handler.py     # Context capture
├── config_loader.py         # Configuration management
├── healing_agent_config.py  # User configuration
├── server.py                # Rethink HTTP server (port 7331)
├── dashboard/               # Dashboard generation
│   ├── dashboard_builder.py # HTML/CSS/JS generator
│   ├── complexity_analyzer.py
│   ├── logic_interpreter.py
│   ├── algorithm_generator.py
│   └── semantic_analyzer.py
└── multi_strategy/          # Multi-strategy repair engine
    ├── repair_orchestrator.py
    ├── patch_generator.py
    ├── scoring_engine.py
    ├── isolation_executor.py
    └── tournament_selector.py

examples/
└── complex_graph_analytics.py   # Demo: social network analysis with KeyError bug

tests/                       # Unit and integration tests
scripts/                     # Test and utility scripts
```

---

## Configuration

Put API keys in environment variables (`OPENAI_API_KEY`, `OLLAMA_API_KEY` and so on), never in a file that you commit.

Edit `healing_agent/healing_agent_config.py`:

```python
AI_PROVIDER = "ollama"          # or "openai", "azure", "anthropic", "litellm"
AUTO_FIX = True                 # apply fix automatically
DEBUG = True                    # verbose logging
MULTI_STRATEGY_ENABLED = True   # enable 3-candidate repair
```

---

## AI Provider Setup

| Provider  | Key config field        |
|-----------|------------------------|
| Ollama    | `OLLAMA.host`, `OLLAMA.model` |
| OpenAI    | `OPENAI.api_key`, `OPENAI.model` |
| Azure     | `AZURE.api_key`, `AZURE.endpoint`, `AZURE.deployment_name` |
| Anthropic | `ANTHROPIC.api_key`, `ANTHROPIC.model` |
| LiteLLM   | `LITELLM.api_key`, `LITELLM.model` |

---

## Limits

- `AUTO_FIX` is on by default, so the agent edits your source file. It saves a backup first, but use version control.
- Candidates run in a separate process with a time limit. This is not a security sandbox, so use the agent only on code you trust.
- The test-passage score comes from running the project's existing tests, not from testing the candidate itself.
- Your source code and argument values are sent to the AI provider you choose.
- The rethink server accepts requests from any web page while it runs, so stop it when you are done.

## License

MIT. The original work is copyright (c) 2024 matebenyovszky. See [LICENSE](LICENSE).
