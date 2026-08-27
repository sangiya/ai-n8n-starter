# ai-n8n-starter

Real n8n workflow exports — the actual JSON format n8n's editor produces —
with a structural validator that catches the failure mode nothing else does.

n8n's editor validates a workflow interactively, node by node, while you
build it. Nothing validates the *exported* JSON before it reaches source
control. A node gets renamed and a connection silently points at a name that
no longer exists; nobody notices until an import fails. This repo bundles
three genuine workflow exports and a validator that catches exactly that.

## Why it exists

- **The JSON is real, not a description of JSON.** Each file under
  `src/ai_n8n_starter/workflows/` is a complete n8n export — real node types
  (`n8n-nodes-base.webhook`, `n8n-nodes-base.if`, `n8n-nodes-base.switch`),
  real `typeVersion`s, a real `connections` graph. Import any of them into a
  running n8n instance and it works.
- **The validator checks what an import would fail on**, structurally: every
  connection references a node that actually exists, no duplicate node names
  or ids, every workflow has a trigger, and nodes unreachable from any trigger
  are flagged.
- **A test proves the exact bug this exists to catch.** One test renames a
  node the way a careless refactor in the n8n editor would, and confirms the
  validator reports precisely that.

## Architecture

```
ai_n8n_starter/
├── workflows/               Real n8n workflow JSON exports (package data)
│   ├── outreach-webhook.json
│   ├── sheet-to-summary.json
│   └── whatsapp-intake.json
├── validator.py             Structural validation against n8n's export schema
├── registry.py                Locates bundled workflows via importlib.resources
├── flows.py                     Human-readable summaries, setup steps, checklist
├── web.py                          Local web UI: validate + visualize (optional [web] extra)
└── cli.py                              Command-line entry point
```

## Install

```bash
# macOS / Linux
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

```powershell
# Windows (PowerShell)
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

No runtime dependencies. Add `[web]` to the extras above (e.g.
`.[dev,web]`) for the local web UI covered below.

## Usage

### Web UI

```bash
ai-n8n-starter serve
```

Opens `http://127.0.0.1:8000`: load any bundled workflow (or paste your
own export), validate it, and see it drawn at the exact canvas
positions n8n's own editor stored in the JSON — not a synthetic
layout. Rename a node's connection target and the same validator that
the `lint` command runs flags it, with the broken edge visible on the
canvas. Single-user local tool: no login, no persistence beyond the
process.

### CLI

```bash
ai-n8n-starter workflows
ai-n8n-starter workflow --name outreach-webhook
ai-n8n-starter lint
ai-n8n-starter list-nodes --name outreach-webhook
```

Real output — every bundled export passes its own linter:

```
$ ai-n8n-starter lint
[OK] outreach-webhook.json (outreach-webhook)
[OK] sheet-to-summary.json (sheet-to-summary)
[OK] whatsapp-intake.json (whatsapp-intake)
```

### Library

```python
from ai_n8n_starter import load_bundled_workflow, validate_workflow

workflow = load_bundled_workflow("outreach-webhook")
result = validate_workflow(workflow)

if not result.is_valid:
    for error in result.errors:
        print(error.message)
```

## Design notes

**Trigger reachability, not "no incoming edge."** The naive definition of an
entry point — "any node nothing points at" — wrongly treats a fully isolated
orphan node (no incoming *or* outgoing connections) as a valid trigger, since
it also lacks an incoming edge. This was a real bug caught during development:
reachability now starts strictly from nodes whose `type` is an actual n8n
trigger (`webhook`, `cron`, `scheduleTrigger`, `manualTrigger`,
`errorTrigger`), which correctly leaves true orphans flagged.

**Workflows ship as package data, located via `importlib.resources`.** Not a
path relative to the current working directory — that breaks the moment the
package is installed from a wheel or run from a different directory.
`importlib.resources` finds the bundled files correctly regardless of how the
package was installed, verified by running the installed console script from
outside the source tree.

**Warnings don't block validity; errors do.** An unreachable node might be
temporarily disabled during editing — worth flagging, not worth failing CI
over. A dangling connection to a renamed node is never intentional.

## Development

```bash
pytest                    # 42 tests, no network required
ruff check src tests
mypy                      # strict
```

## License

MIT © sangiya
