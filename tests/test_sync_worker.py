from unittest.mock import patch

from src.config import config
from src import sync_worker


SINCE_MS = 1796700000000
SDP_ID = "1025"
SNOW_ID = "46f3b192db123010a9871234569619ab"


@patch("src.sync_worker.create_from_sdp")
@patch("src.sync_worker.incident_mapping.find_by_sdp_id")
@patch("src.sync_worker.sdp_service.list_new_requests")
def test_sync_sdp(mock_list, mock_mapping, mock_create):
    mock_list.return_value = [
        {"id": SDP_ID}
    ]

    mock_mapping.return_value = None
    mock_create.return_value = {"status": "created"}

    sync_worker.sync_sdp(SINCE_MS)

    mock_create.assert_called_once_with(SDP_ID)


@patch("src.sync_worker.create_from_servicenow")
@patch("src.sync_worker.incident_mapping.find_by_snow_id")
@patch("src.sync_worker.servicenow_service.list_new_incidents")
def test_sync_servicenow(
    mock_list, mock_mapping, mock_create
):
    mock_list.return_value = [
        {"sys_id": SNOW_ID}
    ]

    mock_mapping.return_value = None
    mock_create.return_value = {"status": "created"}

    sync_worker.sync_servicenow(SINCE_MS)

    mock_create.assert_called_once_with(SNOW_ID)


@patch("src.sync_worker.create_from_sdp")
@patch("src.sync_worker.incident_mapping.find_by_sdp_id")
@patch("src.sync_worker.sdp_service.list_new_requests")
def test_skip_existing_sdp(
    mock_list, mock_mapping, mock_create
):
    mock_list.return_value = [
        {"id": SDP_ID}
    ]

    mock_mapping.return_value = {
        "status": "completed"
    }

    sync_worker.sync_sdp(SINCE_MS)

    mock_create.assert_not_called()


@patch("src.sync_worker.create_from_servicenow")
@patch("src.sync_worker.incident_mapping.find_by_snow_id")
@patch("src.sync_worker.servicenow_service.list_new_incidents")
def test_skip_existing_snow(
    mock_list, mock_mapping, mock_create
):
    mock_list.return_value = [
        {"sys_id": SNOW_ID}
    ]

    mock_mapping.return_value = {
        "status": "completed"
    }

    sync_worker.sync_servicenow(SINCE_MS)

    mock_create.assert_not_called()


@patch("src.sync_worker.create_from_sdp")
@patch("src.sync_worker.incident_mapping.find_by_sdp_id")
@patch("src.sync_worker.sdp_service.list_new_requests")
def test_skip_pending_mapping(
    mock_list, mock_mapping, mock_create
):
    mock_list.return_value = [
        {"id": SDP_ID}
    ]

    mock_mapping.return_value = {
        "status": "pending"
    }

    sync_worker.sync_sdp(SINCE_MS)

    mock_create.assert_not_called()


@patch("src.sync_worker.sync_servicenow")
@patch("src.sync_worker.sync_sdp")
def test_polling_failure_isolation(mock_sdp, mock_snow):
    mock_sdp.side_effect = RuntimeError("API failure")

    sync_worker.sync_once(SINCE_MS)

    mock_snow.assert_called_once_with(SINCE_MS)


def test_worker_disabled(monkeypatch):
    monkeypatch.setattr(
        config, "SYNC_ENABLED", False
    )

    result = sync_worker.start_sync_worker()

    assert result is None