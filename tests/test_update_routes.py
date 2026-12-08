import pytest

from flask import Flask
from unittest.mock import patch
from src.routes import incident_routes


@pytest.fixture
def client():

    app = Flask(__name__)
    app.config["TESTING"] = True

    app.register_blueprint(
        incident_routes.incident_bp
    )

    # Bypass webhook authentication for isolated
    # route unit tests only.
    app.before_request_funcs[
        incident_routes.incident_bp.name
    ] = []

    return app.test_client()


# Test SDP to ServiceNow
@patch.object(incident_routes, "update_from_sdp")
def test_update_sdp_route(mock_update, client):

    mock_update.return_value = {
        "status": "success",
        "direction": "SDP_TO_SERVICENOW",
        "comment_updated": True,
        "attachments_transferred": ["test.txt"]
    }

    response = client.post(
        "/api/incidents/update/sdp",
        json={
            "sdp_id": "1001",
            "comment": "Test SDP comment",
            "comment_id": "note001",
            "attachment_ids": ["501"]
        }
    )

    assert response.status_code == 200
    assert response.get_json()["status"] == "success"

    mock_update.assert_called_once_with(
        "1001",
        "Test SDP comment",
        ["501"],
        comment_id="note001"
    )


# Test ServiceNow to SDP
@patch.object(
    incident_routes,
    "update_from_servicenow"
)
def test_update_servicenow_route(mock_update, client):

    mock_update.return_value = {
        "status": "success",
        "direction": "SERVICENOW_TO_SDP",
        "comment_updated": True,
        "attachments_transferred": ["test.txt"]
    }

    response = client.post(
        "/api/incidents/update/servicenow",
        json={
            "snow_sys_id": "snow001",
            "comment": "Test ServiceNow comment",
            "comment_id": "journal001",
            "attachment_ids": ["attachment001"]
        }
    )

    assert response.status_code == 200
    assert response.get_json()["status"] == "success"

    mock_update.assert_called_once_with(
        "snow001",
        "Test ServiceNow comment",
        ["attachment001"],
        comment_id="journal001"
    )


# Test missing incident ID
def test_missing_incident_id(client):

    response = client.post(
        "/api/incidents/update/sdp",
        json={
            "comment": "Test comment"
        }
    )

    assert response.status_code == 400


# Test missing comment ID
def test_missing_comment_id(client):

    response = client.post(
        "/api/incidents/update/sdp",
        json={
            "sdp_id": "1001",
            "comment": "Test comment"
        }
    )

    assert response.status_code == 400


# Test invalid attachment format
def test_invalid_attachment_ids(client):

    response = client.post(
        "/api/incidents/update/sdp",
        json={
            "sdp_id": "1001",
            "attachment_ids": "501"
        }
    )

    assert response.status_code == 400


# Test synchronization failure
@patch.object(incident_routes, "update_from_sdp")
def test_update_failure(mock_update, client):

    mock_update.side_effect = RuntimeError(
        "API connection failed"
    )

    response = client.post(
        "/api/incidents/update/sdp",
        json={
            "sdp_id": "1001",
            "comment": "Test comment",
            "comment_id": "note001"
        }
    )

    assert response.status_code == 502