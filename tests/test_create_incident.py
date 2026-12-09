import pytest
from unittest.mock import patch

from src.config import config
from src.app import app
from src.incidents.create_incident import (
    create_from_sdp,
    create_from_servicenow
)
from src.utils.incident_mapping import read_mappings


SNOW_ID = "46f3b192db123010a9871234569619ab"


@pytest.fixture(autouse=True)
def setup_test_environment(tmp_path, monkeypatch):
    monkeypatch.setattr(
        config,
        "SDP_SNOW_NUMBER_FIELD",
        ""
    )

    monkeypatch.setattr(
        config,
        "SNOW_SDP_REQUEST_ID_FIELD",
        ""
    )

    monkeypatch.setattr(
        config,
        "MAPPING_FILE",
        tmp_path / "incident-mapping.json"
    )

    monkeypatch.setattr(
        config,
        "SDP_REQUESTER_EMAIL",
        "test@example.com"
    )

    monkeypatch.setattr(
        config,
        "SDP_INCIDENT_TEMPLATE",
        "Test Incident"
    )

    monkeypatch.setattr(
        config,
        "WEBHOOK_SECRET",
        "test-secret"
    )


@patch("src.services.servicenow_service.create_incident")
@patch("src.services.sdp_service.get_request")
def test_create_from_sdp(mock_get, mock_create):
    mock_get.return_value = {
        "id": "1025",
        "subject": "Network issue",
        "description": "<p>Unable to connect</p>"
    }

    mock_create.return_value = {
        "sys_id": SNOW_ID,
        "number": "INC0010001"
    }

    result = create_from_sdp("1025")

    assert result["status"] == "created"
    assert result["mapping"]["sdp_id"] == "1025"
    assert result["mapping"]["snow_sys_id"] == SNOW_ID
    assert result["mapping"]["status"] == "completed"

    mock_create.assert_called_once()

    payload = mock_create.call_args.args[0]

    assert payload["short_description"] == "Network issue"
    assert payload["correlation_id"] == "SDP-1025"


@patch("src.services.sdp_service.create_request")
@patch("src.services.servicenow_service.get_incident")
def test_create_from_servicenow(mock_get, mock_create):
    mock_get.return_value = {
        "sys_id": SNOW_ID,
        "number": "INC0010001",
        "short_description": "Email issue",
        "description": "Unable to send emails"
    }

    mock_create.return_value = {
        "id": "1026"
    }

    result = create_from_servicenow(SNOW_ID)

    assert result["status"] == "created"
    assert result["mapping"]["sdp_id"] == "1026"
    assert result["mapping"]["snow_sys_id"] == SNOW_ID

    mock_create.assert_called_once()


@patch("src.services.servicenow_service.create_incident")
@patch("src.services.sdp_service.get_request")
def test_duplicate_prevention(mock_get, mock_create):
    mock_get.return_value = {
        "id": "1025",
        "subject": "Test incident",
        "description": "Testing duplicate prevention"
    }

    mock_create.return_value = {
        "sys_id": SNOW_ID,
        "number": "INC0010001"
    }

    first = create_from_sdp("1025")
    second = create_from_sdp("1025")

    assert first["status"] == "created"
    assert second["status"] == "skipped"

    assert len(read_mappings()) == 1

    mock_create.assert_called_once()


@patch("src.services.sdp_service.create_request")
@patch("src.services.servicenow_service.get_incident")
def test_snow_reverse_loop_prevention(mock_get, mock_create):
    mock_get.return_value = {
        "sys_id": SNOW_ID,
        "short_description": "Synced incident",
        "description": "[SYNC_FROM_SDP:1025]\nTest",
        "correlation_id": "SDP-1025"
    }

    result = create_from_servicenow(SNOW_ID)

    assert result["status"] == "skipped"

    mock_create.assert_not_called()


@patch("src.services.servicenow_service.create_incident")
@patch("src.services.sdp_service.get_request")
def test_sdp_reverse_loop_prevention(mock_get, mock_create):
    mock_get.return_value = {
        "id": "1026",
        "subject": "Synced incident",
        "description": (
            f"[SYNC_FROM_SNOW:{SNOW_ID}]<br>Test"
        )
    }

    result = create_from_sdp("1026")

    assert result["status"] == "skipped"

    mock_create.assert_not_called()


@patch("src.services.servicenow_service.create_incident")
@patch("src.services.sdp_service.get_request")
def test_failed_creation_blocks_blind_retry(mock_get, mock_create):
    mock_get.return_value = {
        "id": "1025",
        "subject": "Test incident",
        "description": "Testing failure handling"
    }

    mock_create.side_effect = TimeoutError("Timeout")

    with pytest.raises(TimeoutError):
        create_from_sdp("1025")

    result = create_from_sdp("1025")

    assert result["status"] == "pending"

    mock_create.assert_called_once()


def test_unauthorized_request():
    client = app.test_client()

    response = client.post(
        "/api/incidents/create/sdp",
        json={"id": "1025"}
    )

    assert response.status_code == 401


def test_invalid_request_id():
    client = app.test_client()

    response = client.post(
        "/api/incidents/create/sdp",
        json={"id": "invalid"},
        headers={"x-webhook-secret": "test-secret"}
    )

    assert response.status_code == 400


def test_health_endpoint():
    client = app.test_client()

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json["status"] == "healthy"