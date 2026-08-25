"""Structural validation for n8n workflow exports.

n8n's own editor validates a workflow interactively, one node at a time.
Nothing validates the exported JSON file itself before it reaches source
control -- a workflow can be committed with a connection pointing at a
renamed or deleted node and nothing complains until someone tries to import
it. This module checks the file the way an import would fail: structurally,
against n8n's actual export schema.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Final

__all__ = [
    "ValidationIssue",
    "ValidationResult",
    "list_node_types",
    "load_workflow",
    "validate_workflow",
]

logger = logging.getLogger(__name__)

_REQUIRED_TOP_LEVEL: Final[tuple[str, ...]] = ("name", "nodes", "connections")
_REQUIRED_NODE_FIELDS: Final[tuple[str, ...]] = (
    "id",
    "name",
    "type",
    "typeVersion",
    "position",
    "parameters",
)
_TRIGGER_TYPES: Final[frozenset[str]] = frozenset(
    {
        "n8n-nodes-base.webhook",
        "n8n-nodes-base.cron",
        "n8n-nodes-base.scheduleTrigger",
        "n8n-nodes-base.manualTrigger",
        "n8n-nodes-base.errorTrigger",
    }
)


@dataclass(frozen=True, slots=True)
class ValidationIssue:
    """One structural problem found in a workflow file."""

    severity: str  # "error" or "warning"
    message: str

    def as_dict(self) -> dict[str, str]:
        return {"severity": self.severity, "message": self.message}


@dataclass(slots=True)
class ValidationResult:
    """The outcome of validating one workflow file."""

    path: str
    workflow_name: str
    issues: list[ValidationIssue] = field(default_factory=list)

    @property
    def errors(self) -> list[ValidationIssue]:
        return [issue for issue in self.issues if issue.severity == "error"]

    @property
    def warnings(self) -> list[ValidationIssue]:
        return [issue for issue in self.issues if issue.severity == "warning"]

    @property
    def is_valid(self) -> bool:
        """True when no errors were found. Warnings do not block validity."""
        return not self.errors

    def as_dict(self) -> dict[str, Any]:
        return {
            "path": self.path,
            "workflow_name": self.workflow_name,
            "is_valid": self.is_valid,
            "errors": [issue.as_dict() for issue in self.errors],
            "warnings": [issue.as_dict() for issue in self.warnings],
        }


def load_workflow(path: str | Path) -> dict[str, Any]:
    """Load a workflow JSON file.

    Raises:
        json.JSONDecodeError: If the file is not valid JSON.
        FileNotFoundError: If ``path`` does not exist.
        ValueError: If the file's top level is not a JSON object.
    """
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"workflow file must contain a JSON object, got {type(data).__name__}")
    return data


def _validate_top_level(workflow: dict[str, Any]) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    for field_name in _REQUIRED_TOP_LEVEL:
        if field_name not in workflow:
            issues.append(
                ValidationIssue("error", f"missing required top-level field: {field_name!r}")
            )
    return issues


def _validate_nodes(nodes: Any) -> tuple[list[ValidationIssue], dict[str, dict[str, Any]]]:
    issues: list[ValidationIssue] = []
    by_name: dict[str, dict[str, Any]] = {}

    if not isinstance(nodes, list) or not nodes:
        issues.append(ValidationIssue("error", "'nodes' must be a non-empty list"))
        return issues, by_name

    seen_ids: set[str] = set()
    for index, node in enumerate(nodes):
        if not isinstance(node, dict):
            issues.append(ValidationIssue("error", f"node[{index}] is not an object"))
            continue

        for field_name in _REQUIRED_NODE_FIELDS:
            if field_name not in node:
                label = node.get("name", f"index {index}")
                issues.append(
                    ValidationIssue("error", f"node {label!r} is missing field {field_name!r}")
                )

        name = node.get("name")
        if isinstance(name, str):
            if name in by_name:
                issues.append(ValidationIssue("error", f"duplicate node name: {name!r}"))
            by_name[name] = node

        node_id = node.get("id")
        if isinstance(node_id, str):
            if node_id in seen_ids:
                issues.append(ValidationIssue("error", f"duplicate node id: {node_id!r}"))
            seen_ids.add(node_id)

        position = node.get("position")
        if position is not None and (
            not isinstance(position, list)
            or len(position) != 2
            or not all(isinstance(coordinate, (int, float)) for coordinate in position)
        ):
            issues.append(
                ValidationIssue("error", f"node {name!r} has an invalid position: {position!r}")
            )

    return issues, by_name


def _validate_connections(connections: Any, node_names: set[str]) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    if not isinstance(connections, dict):
        issues.append(ValidationIssue("error", "'connections' must be an object"))
        return issues

    for source, outputs in connections.items():
        if source not in node_names:
            issues.append(
                ValidationIssue("error", f"connection source {source!r} is not a defined node")
            )
        if not isinstance(outputs, dict) or "main" not in outputs:
            issues.append(
                ValidationIssue("error", f"connections for {source!r} are missing a 'main' output")
            )
            continue

        for branch in outputs["main"]:
            if not isinstance(branch, list):
                continue
            for target in branch:
                target_name = target.get("node") if isinstance(target, dict) else None
                if target_name not in node_names:
                    issues.append(
                        ValidationIssue(
                            "error",
                            f"connection from {source!r} targets undefined node {target_name!r}",
                        )
                    )

    return issues


def _validate_graph_shape(
    trigger_names: set[str], node_names: set[str], connections: dict[str, Any]
) -> list[ValidationIssue]:
    """Flag nodes unreachable by following connections from any trigger.

    BFS starts strictly from actual trigger-type nodes rather than from "any
    node with no incoming connection" -- that heuristic wrongly treats a fully
    isolated orphan (no incoming *or* outgoing edges) as a valid entry point,
    since it also lacks an incoming connection.
    """
    issues: list[ValidationIssue] = []

    reachable: set[str] = set()
    frontier = list(trigger_names)
    while frontier:
        current = frontier.pop()
        if current in reachable:
            continue
        reachable.add(current)
        outputs = connections.get(current, {}).get("main", [])
        for branch in outputs:
            for target in branch:
                target_name = target.get("node") if isinstance(target, dict) else None
                if target_name and target_name not in reachable:
                    frontier.append(target_name)

    unreachable = node_names - reachable
    if unreachable:
        issues.append(
            ValidationIssue(
                "warning",
                f"node(s) unreachable from any trigger: {sorted(unreachable)}",
            )
        )
    return issues


def validate_workflow(workflow: dict[str, Any], path: str = "<workflow>") -> ValidationResult:
    """Validate a parsed workflow dict against n8n's structural expectations."""
    result = ValidationResult(path=path, workflow_name=str(workflow.get("name", "<unnamed>")))
    result.issues.extend(_validate_top_level(workflow))

    if "nodes" not in workflow or "connections" not in workflow:
        return result

    node_issues, by_name = _validate_nodes(workflow["nodes"])
    result.issues.extend(node_issues)

    node_names = set(by_name)
    result.issues.extend(_validate_connections(workflow["connections"], node_names))

    trigger_names = {name for name, node in by_name.items() if node.get("type") in _TRIGGER_TYPES}
    if not trigger_names:
        result.issues.append(
            ValidationIssue("error", "workflow has no trigger node (webhook, cron, manual, ...)")
        )

    if trigger_names and isinstance(workflow.get("connections"), dict):
        result.issues.extend(
            _validate_graph_shape(trigger_names, node_names, workflow["connections"])
        )

    return result


def list_node_types(workflow: dict[str, Any]) -> list[str]:
    """Return the sorted, deduplicated set of node types a workflow uses."""
    nodes = workflow.get("nodes", [])
    if not isinstance(nodes, list):
        return []
    return sorted({node["type"] for node in nodes if isinstance(node, dict) and "type" in node})
