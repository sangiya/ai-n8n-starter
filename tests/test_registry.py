"""Tests for locating and loading the bundled n8n workflow exports."""

from __future__ import annotations

import pytest

from ai_n8n_starter.registry import WORKFLOW_NAMES, load_bundled_workflow, workflow_path


class TestWorkflowDiscovery:
    def test_discovers_the_three_starter_workflows(self) -> None:
        assert set(WORKFLOW_NAMES) == {
            "outreach-webhook",
            "sheet-to-summary",
            "whatsapp-intake",
        }

    def test_names_are_sorted(self) -> None:
        assert list(WORKFLOW_NAMES) == sorted(WORKFLOW_NAMES)


class TestLoadBundledWorkflow:
    @pytest.mark.parametrize("name", ["outreach-webhook", "sheet-to-summary", "whatsapp-intake"])
    def test_loads_valid_json_for_every_bundled_workflow(self, name: str) -> None:
        workflow = load_bundled_workflow(name)
        assert workflow["name"] == name

    def test_loaded_workflow_has_real_n8n_node_types(self) -> None:
        workflow = load_bundled_workflow("outreach-webhook")
        types = {node["type"] for node in workflow["nodes"]}
        assert "n8n-nodes-base.webhook" in types
        assert "n8n-nodes-base.if" in types

    def test_unknown_workflow_name_raises(self) -> None:
        with pytest.raises(KeyError, match="unknown workflow"):
            load_bundled_workflow("nonexistent-workflow")


class TestWorkflowPath:
    def test_returns_a_path_ending_in_json(self) -> None:
        path = workflow_path("outreach-webhook")
        assert str(path).endswith("outreach-webhook.json")

    def test_unknown_name_raises(self) -> None:
        with pytest.raises(KeyError):
            workflow_path("nonexistent-workflow")
