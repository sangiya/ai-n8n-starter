"""AI n8n Starter: real n8n workflow exports with a structural validator."""

__all__ = [
    "FLOWS",
    "WORKFLOW_NAMES",
    "list_node_types",
    "load_bundled_workflow",
    "main",
    "validate_workflow",
]

from .cli import main
from .flows import FLOWS
from .registry import WORKFLOW_NAMES, load_bundled_workflow
from .validator import list_node_types, validate_workflow
