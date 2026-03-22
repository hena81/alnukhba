# FILE: tests/test_admin_trainees.py
"""
Simple tests for admin trainees (redirect and API).
Run: pytest tests/test_admin_trainees.py -v
Requires: pip install pytest
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def test_admin_trainees_redirects_when_not_logged_in(client):
    resp = client.get("/admin/trainees", follow_redirects=False)
    assert resp.status_code == 302
    assert "login" in resp.location.lower()


def test_admin_trainees_redirects_to_dashboard_hash(app, client):
    client.post("/login", data={"email": "hany81.computer@gmail.com", "password": "admin123"}, follow_redirects=False)
    resp = client.get("/admin/trainees", follow_redirects=False)
    assert resp.status_code == 302
    assert "admin/dashboard" in resp.location
    assert "section-trainees" in resp.location


def test_admin_api_trainees_returns_json_when_admin(app, client):
    client.post("/login", data={"email": "hany81.computer@gmail.com", "password": "admin123"}, follow_redirects=False)
    resp = client.get("/admin/api/trainees?page=1&per_page=10&status=active")
    assert resp.status_code == 200
    data = resp.get_json()
    assert "items" in data
    assert "total" in data
    assert data.get("per_page") == 10


try:
    import pytest
except ImportError:
    pytest = None


@pytest.fixture
def app():
    from app import app as flask_app
    flask_app.config["TESTING"] = True
    flask_app.config["SECRET_KEY"] = "test-secret"
    return flask_app


@pytest.fixture
def client(app):
    return app.test_client()


if __name__ == "__main__":
    if pytest is None:
        print("Install pytest: pip install pytest")
        sys.exit(1)
    sys.exit(pytest.main([__file__, "-v"]))
