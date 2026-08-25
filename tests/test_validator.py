"""Tests for the n8n workflow structural validator."""

from __future__ import annotations

import copy

import pytest

from ai_n8n_starter.registry import WORKFLOW_NAMES, load_bundled_workflow
from ai_n8n_starter.validator import list_node_types, validate_workflow

MINIMAL_VALID = {
    "name": "minimal",
    "nodes": [
        {
            "id": "n1",
            "name": "Webhook",
            "type": "n8n-nodes-base.webhook",
            "typeVersion": 2,
            "position": [0, 0],
            "parameters": {},
        },
        {
            "id": "n2",
            "name": "Set",
            "type": "n8n-nodes-base.set",
            "typeVersion": 3,
            "position": [200, 0],
            "parameters": {},
        },
    ],
    "connections": {"Webhook": {"main": [[{"node": "Set", "type": "main", "index": 0}]]}},
}


class TestBundledWorkflows:
    """Every workflow actually shipped in this repo must pass its own linter."""

    @pytest.mark.parametrize("name", WORKFLOW_NAMES)
    def test_bundled_workflow_is_valid(self, name: str) -> None:
        result = validate_workflow(load_bundled_workflow(name), path=name)
        assert result.is_valid, [issue.message for issue in result.errors]

    def test_at_least_three_workflows_are_bundled(self) -> None:
        assert len(WORKFLOW_NAMES) >= 3

    @pytest.mark.parametrize("name", WORKFLOW_NAMES)
    def test_bundled_workflow_has_a_trigger(self, name: str) -> None:
        workflow = load_bundled_workflow(name)
        node_types = list_node_types(workflow)
        assert any("webhook" in t.lower() or "trigger" in t.lower() for t in node_types)


class TestValidWorkflow:
    def test_minimal_valid_workflow_passes(self) -> None:
        result = validate_workflow(MINIMAL_VALID)
        assert result.is_valid
        assert result.errors == []

    def test_workflow_name_is_captured(self) -> None:
        result = validate_workflow(MINIMAL_VALID)
        assert result.workflow_name == "minimal"


class TestMissingTopLevelFields:
    @pytest.mark.parametrize("missing", ["name", "nodes", "connections"])
    def test_missing_field_is_an_error(self, missing: str) -> None:
        broken = {k: v for k, v in MINIMAL_VALID.items() if k != missing}
        result = validate_workflow(broken)
        assert not result.is_valid
        assert any(missing in error.message for error in result.errors)


class TestNodeValidation:
    def test_empty_node_list_is_an_error(self) -> None:
        broken = {**MINIMAL_VALID, "nodes": []}
        result = validate_workflow(broken)
        assert not result.is_valid

    def test_node_missing_a_required_field_is_an_error(self) -> None:
        broken = copy.deepcopy(MINIMAL_VALID)
        del broken["nodes"][0]["typeVersion"]
        result = validate_workflow(broken)
        assert not result.is_valid
        assert any("typeVersion" in error.message for error in result.errors)

    def test_duplicate_node_name_is_an_error(self) -> None:
        broken = copy.deepcopy(MINIMAL_VALID)
        broken["nodes"][1]["name"] = "Webhook"
        result = validate_workflow(broken)
        assert any("duplicate node name" in error.message for error in result.errors)

    def test_duplicate_node_id_is_an_error(self) -> None:
        broken = copy.deepcopy(MINIMAL_VALID)
        broken["nodes"][1]["id"] = "n1"
        result = validate_workflow(broken)
        assert any("duplicate node id" in error.message for error in result.errors)

    def test_invalid_position_is_an_error(self) -> None:
        broken = copy.deepcopy(MINIMAL_VALID)
        broken["nodes"][0]["position"] = "not-a-list"
        result = validate_workflow(broken)
        assert any("invalid position" in error.message for error in result.errors)


class TestConnectionValidation:
    def test_connection_from_undefined_source_is_an_error(self) -> None:
        broken = copy.deepcopy(MINIMAL_VALID)
        broken["connections"]["Ghost"] = {"main": [[{"node": "Set", "type": "main", "index": 0}]]}
        result = validate_workflow(broken)
        assert any("not a defined node" in error.message for error in result.errors)

    def test_connection_to_undefined_target_is_an_error(self) -> None:
        broken = copy.deepcopy(MINIMAL_VALID)
        broken["connections"]["Webhook"]["main"] = [[{"node": "Ghost", "type": "main", "index": 0}]]
        result = validate_workflow(broken)
        assert any("undefined node" in error.message for error in result.errors)

    def test_this_is_the_bug_a_renamed_node_would_cause(self) -> None:
        # Simulates exactly the failure mode this validator exists to catch:
        # a node gets renamed in the editor and the connection is not updated.
        broken = copy.deepcopy(MINIMAL_VALID)
        broken["nodes"][1]["name"] = "Set Fields"
        result = validate_workflow(broken)
        assert not result.is_valid
        assert any("Set" in error.message for error in result.errors)


class TestTriggerRequirement:
    def test_workflow_with_no_trigger_node_is_an_error(self) -> None:
        broken = copy.deepcopy(MINIMAL_VALID)
        broken["nodes"][0]["type"] = "n8n-nodes-base.set"
        result = validate_workflow(broken)
        assert any("no trigger node" in error.message for error in result.errors)


class TestUnreachableNodes:
    def test_disconnected_node_is_a_warning_not_an_error(self) -> None:
        broken = copy.deepcopy(MINIMAL_VALID)
        broken["nodes"].append(
            {
                "id": "n3",
                "name": "Orphan",
                "type": "n8n-nodes-base.noOp",
                "typeVersion": 1,
                "position": [400, 0],
                "parameters": {},
            }
        )
        result = validate_workflow(broken)
        assert result.is_valid  # warnings do not block validity
        assert any("unreachable" in warning.message for warning in result.warnings)


class TestListNodeTypes:
    def test_returns_sorted_unique_types(self) -> None:
        types = list_node_types(MINIMAL_VALID)
        assert types == sorted(set(types))
        assert "n8n-nodes-base.webhook" in types

    def test_empty_workflow_yields_no_types(self) -> None:
        assert list_node_types({"nodes": []}) == []
