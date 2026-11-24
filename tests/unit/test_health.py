def test_health_check_returns_200(client):
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "healthy",
        "application": "FinRecon AI",
    }

def test_root_endpoint_returns_welcome_message(client):
    response = client.get("/")

    assert response.status_code == 200
    assert response.json()["message"] == "Welcome to FinRecon AI"
    assert response.json()["version"] == "0.1.0"

def test_readiness_check_returns_200(client):
    response = client.get("/api/v1/health/ready")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
        "database": "connected",
    }