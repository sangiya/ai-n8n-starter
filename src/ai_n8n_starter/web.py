"""A local, single-user web UI over workflow validation and visualization.

No auth, no persistence, no multi-tenancy -- a developer tool run on
one machine, not a hosted product. FastAPI serves both the JSON
endpoints and a single static HTML/JS page directly.

The canvas draws each node at the real ``position`` coordinates n8n's
own editor exported -- this is genuinely what the workflow looks like
in n8n, not a synthetic layout, since n8n stores canvas position as
part of the workflow JSON itself.
"""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from .registry import WORKFLOW_NAMES, load_bundled_workflow
from .validator import validate_workflow

__all__ = ["create_app"]


class ValidateRequest(BaseModel):
    workflow: dict[str, Any]


_PAGE = (
    """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>AI n8n Starter</title>
<style>
  body { font-family: system-ui, sans-serif; max-width: 1000px; margin: 2rem auto; padding: 0 1rem; color: #18181b; }
  h1 { font-size: 1.25rem; }
  textarea { width: 100%; box-sizing: border-box; font-family: ui-monospace, monospace; font-size: 0.78rem; padding: 0.5rem; border: 1px solid #d4d4d8; border-radius: 6px; }
  select, button { font-size: 0.85rem; padding: 0.35rem 0.7rem; border: 1px solid #d4d4d8; border-radius: 6px; margin-right: 0.5rem; }
  button { background: #18181b; color: white; border: none; cursor: pointer; }
  button:hover { background: #3f3f46; }
  .row { margin: 0.75rem 0; }
  .badge { display: inline-block; padding: 0.15rem 0.6rem; border-radius: 999px; font-size: 0.75rem; font-weight: 600; }
  .valid { background: #ecfdf5; color: #047857; }
  .invalid { background: #fef2f2; color: #b91c1c; }
  ul { font-size: 0.85rem; }
  .error { color: #b91c1c; }
  .warning { color: #b45309; }
  svg { border: 1px solid #e4e4e7; border-radius: 8px; margin-top: 1rem; background: #fafafa; }
  .node-box { fill: white; stroke: #a1a1aa; stroke-width: 1.5; }
  .node-box.trigger { stroke: #047857; }
  .node-label { font-size: 11px; font-family: system-ui, sans-serif; }
  .node-type { font-size: 9px; fill: #71717a; }
  .edge { stroke: #a1a1aa; stroke-width: 1.5; fill: none; marker-end: url(#arrow); }
</style>
</head>
<body>
<h1>AI n8n Starter</h1>
<p>Validate a real n8n workflow export and see it drawn at the exact canvas positions n8n itself stored.</p>

<div class="row">
  <label>Load a bundled workflow:</label>
  <select id="bundled"></select>
  <button onclick="loadBundled()">Load</button>
</div>
<textarea id="workflow-json" rows="10"></textarea>
<div class="row">
  <button onclick="runValidate()">Validate &amp; draw</button>
</div>
<div id="result"></div>
<svg id="canvas" width="960" height="420">
  <defs>
    <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M 0 0 L 10 5 L 0 10 z" fill="#a1a1aa" />
    </marker>
  </defs>
</svg>

<script>
const BUNDLED = """
    + str(list(WORKFLOW_NAMES)).replace("'", '"')
    + """;
const bundledSelect = document.getElementById('bundled');
BUNDLED.forEach(name => { const o = document.createElement('option'); o.value = name; o.textContent = name; bundledSelect.appendChild(o); });

async function loadBundled() {
  const name = bundledSelect.value;
  const res = await fetch('/api/bundled/' + name);
  const data = await res.json();
  document.getElementById('workflow-json').value = JSON.stringify(data, null, 2);
  await runValidate();
}

async function runValidate() {
  let workflow;
  try {
    workflow = JSON.parse(document.getElementById('workflow-json').value);
  } catch (err) {
    document.getElementById('result').innerHTML = `<p class="error">invalid JSON: ${err.message}</p>`;
    return;
  }

  const res = await fetch('/api/validate', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ workflow }),
  });
  const data = await res.json();

  const resultEl = document.getElementById('result');
  resultEl.innerHTML = `<p><span class="badge ${data.is_valid ? 'valid' : 'invalid'}">${data.is_valid ? 'VALID' : 'INVALID'}</span> ${data.workflow_name}</p>`;
  if (data.errors.length) {
    const ul = document.createElement('ul');
    data.errors.forEach(e => { const li = document.createElement('li'); li.className = 'error'; li.textContent = e.message; ul.appendChild(li); });
    resultEl.appendChild(ul);
  }
  if (data.warnings.length) {
    const ul = document.createElement('ul');
    data.warnings.forEach(w => { const li = document.createElement('li'); li.className = 'warning'; li.textContent = w.message; ul.appendChild(li); });
    resultEl.appendChild(ul);
  }

  drawCanvas(workflow);
}

const TRIGGER_TYPES = new Set([
  'n8n-nodes-base.webhook', 'n8n-nodes-base.cron', 'n8n-nodes-base.scheduleTrigger',
  'n8n-nodes-base.manualTrigger', 'n8n-nodes-base.errorTrigger',
]);

function drawCanvas(workflow) {
  const svg = document.getElementById('canvas');
  while (svg.children.length > 1) svg.removeChild(svg.lastChild); // keep <defs>

  const nodes = workflow.nodes || [];
  if (!nodes.length) return;

  const xs = nodes.map(n => n.position[0]);
  const ys = nodes.map(n => n.position[1]);
  const minX = Math.min(...xs), minY = Math.min(...ys);
  const offsetX = 40 - minX, offsetY = 40 - minY;
  const boxW = 160, boxH = 46;

  const byName = {};
  nodes.forEach(n => { byName[n.name] = n; });

  const ns = 'http://www.w3.org/2000/svg';
  function el(tag, attrs) {
    const e = document.createElementNS(ns, tag);
    for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
    return e;
  }

  // Edges first, so node boxes draw on top.
  const connections = workflow.connections || {};
  for (const [sourceName, outputs] of Object.entries(connections)) {
    const source = byName[sourceName];
    if (!source) continue;
    const branches = outputs.main || [];
    branches.forEach(branch => {
      (branch || []).forEach(target => {
        const targetNode = byName[target.node];
        if (!targetNode) return;
        const x1 = source.position[0] + offsetX + boxW;
        const y1 = source.position[1] + offsetY + boxH / 2;
        const x2 = targetNode.position[0] + offsetX;
        const y2 = targetNode.position[1] + offsetY + boxH / 2;
        const midX = (x1 + x2) / 2;
        svg.appendChild(el('path', { class: 'edge', d: `M ${x1} ${y1} C ${midX} ${y1}, ${midX} ${y2}, ${x2} ${y2}` }));
      });
    });
  }

  nodes.forEach(node => {
    const x = node.position[0] + offsetX;
    const y = node.position[1] + offsetY;
    const isTrigger = TRIGGER_TYPES.has(node.type);
    svg.appendChild(el('rect', { class: 'node-box' + (isTrigger ? ' trigger' : ''), x, y, width: boxW, height: boxH, rx: 6 }));
    const label = el('text', { class: 'node-label', x: x + 8, y: y + 18 });
    label.textContent = node.name;
    svg.appendChild(label);
    const typeLabel = el('text', { class: 'node-type', x: x + 8, y: y + 34 });
    typeLabel.textContent = node.type.replace('n8n-nodes-base.', '');
    svg.appendChild(typeLabel);
  });
}

if (BUNDLED.length) loadBundled();
</script>
</body>
</html>
"""
)


def create_app() -> FastAPI:
    app = FastAPI(title="AI n8n Starter")

    @app.get("/", response_class=HTMLResponse)
    def index() -> str:
        return _PAGE

    @app.get("/api/bundled/{name}")
    def bundled(name: str) -> dict[str, Any]:
        try:
            return load_bundled_workflow(name)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/api/validate")
    def validate(request: ValidateRequest) -> dict[str, Any]:
        result = validate_workflow(request.workflow)
        return result.as_dict()

    return app
