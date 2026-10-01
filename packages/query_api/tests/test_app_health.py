from edu_law_api.app import create_app
from fastapi.testclient import TestClient


class FakeRuntime:
    def close(self) -> None:
        pass


def test_health_reports_ready_without_exposing_provider_configuration() -> None:
    app = create_app(runtime_factory=FakeRuntime)
    with TestClient(app) as client:
        response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "READY",
        "dataset": "READY",
        "index": "READY",
        "provider": "CONFIGURED",
    }


def test_health_reports_not_ready_after_startup_configuration_error() -> None:
    def unavailable() -> FakeRuntime:
        raise ValueError("secret-looking invalid configuration")

    app = create_app(runtime_factory=unavailable)
    with TestClient(app) as client:
        response = client.get("/api/v1/health")

    assert response.status_code == 503
    assert response.json()["status"] == "NOT_READY"
    assert "secret-looking" not in response.text
