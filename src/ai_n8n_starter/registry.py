"""Locates and loads the bundled n8n workflow exports.

Uses ``importlib.resources`` rather than a path relative to the current
working directory, so the bundled workflows are found correctly whether the
package is run from a source checkout, an installed wheel, or a zipped
package.
"""

from __future__ import annotations

from importlib import resources
from typing import Any

from .validator import load_workflow

__all__ = ["WORKFLOW_NAMES", "load_bundled_workflow", "workflow_path"]


def _workflows_dir() -> Any:
    # importlib.resources.abc.Traversable only exists from Python 3.11; this
    # package supports 3.10, so the precise type is left as Any rather than
    # importing a type that would break on the oldest supported version.
    return resources.files("ai_n8n_starter") / "workflows"


def _discover_names() -> tuple[str, ...]:
    directory = _workflows_dir()
    if not directory.is_dir():
        return ()
    names = (
        entry.name.removesuffix(".json")
        for entry in directory.iterdir()
        if entry.name.endswith(".json")
    )
    return tuple(sorted(names))


WORKFLOW_NAMES: tuple[str, ...] = _discover_names()


def workflow_path(name: str) -> Any:
    """Return a path-like handle to the bundled workflow JSON file for ``name``."""
    if name not in WORKFLOW_NAMES:
        raise KeyError(f"unknown workflow {name!r}; expected one of {list(WORKFLOW_NAMES)}")
    return _workflows_dir() / f"{name}.json"


def load_bundled_workflow(name: str) -> dict[str, Any]:
    """Load and parse a bundled workflow by name."""
    with resources.as_file(workflow_path(name)) as path:
        return load_workflow(path)
