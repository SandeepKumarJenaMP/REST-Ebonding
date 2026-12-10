
import pytest
from unittest.mock import patch

from src.incidents.resolve_incident import (
    resolve_from_sdp,
    resolve_from_servicenow
)


SNOW_ID = "46f3b192db123010a9871234569619ab"


@pytest.fixture(autouse=True)
def reset_resolution_lock():
    # Ensure each test starts with a clean lock state.
    yield


# SDP -> ServiceNow

@patch("src.services.servicenow_service.update_incident")
@patch("src.services.servicenow_service.get_incident")
@patch("src.services.sdp_service.get_request")
@patch("src.utils.incident_mapping.find_by_sdp_id")
def test_resolve_from_sdp(
    mock_mapping,
    mock_sdp_get,
    mock_snow_get,
    mock_snow_update
):
    mock_mapping.return_value = {
        "sdp_id": "1025",
        "snow_sys_id": SNOW_ID,
        "status": "completed"
    }

    mock_sdp_get.return_value = {
        "id": "1025",
        "status": {"name": "Resolved"},
        "resolution": {
            "content": "Network issue fixed"
        }
    }

    mock_snow_get.return_value = {
        "sys_id": SNOW_ID,
        "state": "1"
    }

    result = resolve_from_sdp("1025")

    assert result["status"] == "resolved"
    assert result["direction"] == "SDP -> ServiceNow"

    mock_snow_update.assert_called_once_with(
    SNOW_ID,
    {
        "state": "6",
        "close_code": "Resolved by caller",
        "close_notes": "Incident resolved in ServiceDesk Plus."
    }
)


@patch("src.services.sdp_service.get_request")
@patch("src.utils.incident_mapping.find_by_sdp_id")
def test_sdp_not_resolved(
    mock_mapping,
    mock_sdp_get
):
    mock_mapping.return_value = {
        "sdp_id": "1025",
        "snow_sys_id": SNOW_ID,
        "status": "completed"
    }

    mock_sdp_get.return_value = {
        "id": "1025",
        "status": {"name": "Open"}
    }

    result = resolve_from_sdp("1025")

    assert result["status"] == "skipped"
    assert result["reason"] == "SDP request is not Resolved"


@patch("src.utils.incident_mapping.find_by_sdp_id")
def test_sdp_missing_mapping(mock_mapping):
    mock_mapping.return_value = None

    result = resolve_from_sdp("1025")

    assert result["status"] == "skipped"
    assert result["reason"] == "No completed incident mapping found"


# ServiceNow -> SDP

@patch("src.services.sdp_service.resolve_request")
@patch("src.services.sdp_service.get_request")
@patch("src.services.servicenow_service.get_incident")
@patch("src.utils.incident_mapping.find_by_snow_id")
def test_resolve_from_servicenow(
    mock_mapping,
    mock_snow_get,
    mock_sdp_get,
    mock_sdp_resolve
):
    mock_mapping.return_value = {
        "sdp_id": "1025",
        "snow_sys_id": SNOW_ID,
        "status": "completed"
    }

    mock_snow_get.return_value = {
        "sys_id": SNOW_ID,
        "state": "6",
        "close_notes": "Email service restored"
    }

    mock_sdp_get.return_value = {
        "id": "1025",
        "status": {"name": "Open"}
    }

    result = resolve_from_servicenow(SNOW_ID)

    assert result["status"] == "resolved"
    assert result["direction"] == "ServiceNow -> SDP"

    mock_sdp_resolve.assert_called_once_with(
        "1025"
    )


@patch("src.services.servicenow_service.get_incident")
@patch("src.utils.incident_mapping.find_by_snow_id")
def test_servicenow_not_resolved(
    mock_mapping,
    mock_snow_get
):
    mock_mapping.return_value = {
        "sdp_id": "1025",
        "snow_sys_id": SNOW_ID,
        "status": "completed"
    }

    mock_snow_get.return_value = {
        "sys_id": SNOW_ID,
        "state": "1"
    }

    result = resolve_from_servicenow(SNOW_ID)

    assert result["status"] == "skipped"
    assert result["reason"] == "ServiceNow incident is not Resolved"


@patch("src.utils.incident_mapping.find_by_snow_id")
def test_servicenow_missing_mapping(mock_mapping):
    mock_mapping.return_value = None

    result = resolve_from_servicenow(SNOW_ID)

    assert result["status"] == "skipped"
    assert result["reason"] == "No completed incident mapping found"



@patch("src.services.servicenow_service.snow_request")
def test_update_incident_api_payload(mock_request):
    from src.services.servicenow_service import update_incident

    mock_request.return_value = {
        "result": {
            "sys_id": SNOW_ID
        }
    }

    update_incident(
        SNOW_ID,
        {
            "state": "6",
            "close_code": "Resolved by caller",
            "close_notes": "Issue fixed"
        }
    )

    mock_request.assert_called_once_with(
        "PATCH",
        f"/{SNOW_ID}",
        payload={
            "state": "6",
            "close_code": "Resolved by caller",
            "close_notes": "Issue fixed"
        }
    )


@patch("src.services.sdp_service.sdp_request")
def test_resolve_request_api_payload(mock_request):
    from src.services.sdp_service import resolve_request

    mock_request.return_value = {
        "response_status": {
            "status": "success"
        }
    }

    resolve_request("1025")

    mock_request.assert_called_once_with(
        "PUT",
        "/1025",
        payload={
            "request": {
                "status": {
                    "name": "Resolved"
                }
            }
        }
    )