"""Command-line entry point for ai-n8n-starter."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence

from .curriculum import LEARNING_SOURCE, OVERVIEW, TITLE, TRACKS
from .flows import CHECKLIST, FLOWS, SETUP_STEPS
from .registry import WORKFLOW_NAMES, load_bundled_workflow
from .validator import list_node_types, validate_workflow


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ai-n8n-starter",
        description="Beginner n8n workflow automation with outreach, chat, and voice flows",
    )
    subcommands = parser.add_subparsers(dest="command", required=True)
    subcommands.add_parser("info", help="print repo overview")
    subcommands.add_parser("roadmap", help="print project tracks")
    subcommands.add_parser("flows", help="list starter flows")

    flow_parser = subcommands.add_parser("flow", help="show a flow definition")
    flow_parser.add_argument("--name", choices=sorted(FLOWS), required=True)

    export_parser = subcommands.add_parser("export", help="export a flow's summary as JSON")
    export_parser.add_argument("--name", choices=sorted(FLOWS), required=True)

    subcommands.add_parser("setup", help="show free local n8n setup steps")
    subcommands.add_parser("checklist", help="show beginner workflow checklist")

    subcommands.add_parser("workflows", help="list the bundled n8n workflow exports")

    workflow_parser = subcommands.add_parser(
        "workflow", help="print the real n8n workflow JSON for a bundled export"
    )
    workflow_parser.add_argument("--name", choices=sorted(WORKFLOW_NAMES), required=True)

    lint_parser = subcommands.add_parser(
        "lint", help="validate one or all bundled n8n workflow exports"
    )
    lint_parser.add_argument("--name", choices=sorted(WORKFLOW_NAMES), default=None)
    lint_parser.add_argument("--json", action="store_true")

    nodes_parser = subcommands.add_parser(
        "list-nodes", help="list the n8n node types a bundled workflow uses"
    )
    nodes_parser.add_argument("--name", choices=sorted(WORKFLOW_NAMES), required=True)

    serve_cmd = subcommands.add_parser(
        "serve", help="run the local web UI (requires the [web] extra)"
    )
    serve_cmd.add_argument("--host", default="127.0.0.1")
    serve_cmd.add_argument("--port", type=int, default=8000)
    return parser


def _run_lint(args: argparse.Namespace) -> int:
    names = [args.name] if args.name else list(WORKFLOW_NAMES)
    results = [
        validate_workflow(load_bundled_workflow(name), path=f"{name}.json") for name in names
    ]

    if args.json:
        print(json.dumps([result.as_dict() for result in results], indent=2))
        return 0 if all(result.is_valid for result in results) else 1

    all_valid = True
    for result in results:
        marker = "OK" if result.is_valid else "FAIL"
        print(f"[{marker}] {result.path} ({result.workflow_name})")
        for error in result.errors:
            print(f"    error: {error.message}")
        for warning in result.warnings:
            print(f"    warning: {warning.message}")
        all_valid = all_valid and result.is_valid

    if not all_valid:
        print("lint failed", file=sys.stderr)
    return 0 if all_valid else 1


def main(argv: Sequence[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)

    if args.command == "info":
        print(TITLE)
        print("reference:", LEARNING_SOURCE)
        print("overview:", OVERVIEW)
        return 0

    if args.command == "roadmap":
        print("reference:", LEARNING_SOURCE)
        for item in TRACKS:
            print(f"- {item}")
        return 0

    if args.command == "flows":
        for flow in FLOWS.values():
            print(f"{flow['name']}: {flow['goal']}")
        return 0

    if args.command == "flow":
        flow = FLOWS[args.name]
        print(flow["name"])
        print("goal:", flow["goal"])
        print("trigger:", flow["trigger"])
        print("nodes:", ", ".join(flow["nodes"]))
        print("credentials:", ", ".join(flow["credentials"]))
        return 0

    if args.command == "export":
        print(json.dumps(FLOWS[args.name], indent=2))
        return 0

    if args.command == "setup":
        for step in SETUP_STEPS:
            print(f"- {step}")
        return 0

    if args.command == "checklist":
        for item in CHECKLIST:
            print(f"- {item}")
        return 0

    if args.command == "workflows":
        for name in WORKFLOW_NAMES:
            print(name)
        return 0

    if args.command == "workflow":
        print(json.dumps(load_bundled_workflow(args.name), indent=2))
        return 0

    if args.command == "lint":
        return _run_lint(args)

    if args.command == "list-nodes":
        for node_type in list_node_types(load_bundled_workflow(args.name)):
            print(node_type)
        return 0

    if args.command == "serve":
        try:
            import uvicorn

            from .web import create_app
        except ImportError:
            print(
                "the web UI needs the [web] extra: pip install 'ai-n8n-starter[web]'",
                file=sys.stderr,
            )
            return 1
        uvicorn.run(create_app(), host=args.host, port=args.port)
        return 0

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
