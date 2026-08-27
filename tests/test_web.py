from fastapi.testclient import TestClient

from ai_n8n_starter.registry import WORKFLOW_NAMES, load_bundled_workflow
from ai_n8n_starter.web import create_app


def _client() -> TestClient:
    return TestClient(create_app())


class TestIndex:
    def test_serves_html(self) -> None:
        response = _client().get("/")
        assert response.status_code == 200
        assert "AI n8n Starter" in response.text


class TestBundled:
    def test_returns_a_real_bundled_workflow(self) -> None:
        name = WORKFLOW_NAMES[0]
        response = _client().get(f"/api/bundled/{name}")
        assert response.status_code == 200
        assert response.json() == load_bundled_workflow(name)

    def test_404_for_an_unknown_name(self) -> None:
        response = _client().get("/api/bundled/does-not-exist")
        assert response.status_code == 404


class TestValidate:
    def test_a_real_bundled_workflow_is_valid(self) -> None:
        workflow = load_bundled_workflow(WORKFLOW_NAMES[0])
        response = _client().post("/api/validate", json={"workflow": workflow})
        assert response.status_code == 200
        assert response.json()["is_valid"] is True

    def test_a_renamed_connection_target_is_invalid(self) -> None:
        workflow = load_bundled_workflow(WORKFLOW_NAMES[0])
        workflow["nodes"][1]["name"] = "Renamed Node"
        response = _client().post("/api/validate", json={"workflow": workflow})
        body = response.json()
        assert body["is_valid"] is False
        assert len(body["errors"]) > 0
