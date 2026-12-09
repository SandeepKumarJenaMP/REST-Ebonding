import pytest
from src.utils import update_tracking
from unittest.mock import patch

from src.incidents import update_comments_attachment as sync

@pytest.fixture(autouse=True)
def isolate_tracking(monkeypatch, tmp_path):

    monkeypatch.setattr(
        update_tracking,
        "TRACKING_FILE",
        tmp_path / "update-tracking.json"
    )

DUMMY_MAPPING = {
    "sdp_id": "1001",
    "snow_sys_id": "snow001",
    "snow_number": "INC0001001",
    "status": "completed"
}

DUMMY_FILE = b"Sample attachment content"


@patch.object(sync, "find_by_sdp_id")
@patch.object(sync.sdp_service, "list_all_request_attachments")
@patch.object(sync.sdp_service, "download_sdp_attachment")
@patch.object(sync.servicenow_service, "upload_incident_attachment")
@patch.object(sync.servicenow_service, "add_incident_comment_with_id")
def test_update_from_sdp(
    mock_comment,
    mock_upload,
    mock_download,
    mock_list,
    mock_mapping
):

    mock_mapping.return_value = DUMMY_MAPPING

    mock_list.return_value = [
                {"id": "501", 
                 "file_id": "60008",
                 "name": "test.txt",
                 "content_type": "text/plain"}
            ]

    mock_download.return_value = DUMMY_FILE

    mock_upload.return_value = {
        "result": {
            "sys_id": "attachment002"
        }
    }

    mock_comment.return_value = "journal002"
    result = sync.update_from_sdp(
        "1001",
        "Comment from SDP",
        ["501"],
        comment_id="note001"
    )

    assert result["status"] == "success"
    assert result["comment_updated"] is True
    assert result["attachments_transferred"] == ["test.txt"]

    mock_download.assert_called_once_with(
        "1001", "60008"
    )

    mock_upload.assert_called_once_with(
        "snow001", 
        "test.txt", 
        DUMMY_FILE,
        "text/plain"
    )

    mock_comment.assert_called_once_with(
        "snow001",
        "Comment from SDP",
        journal_type="work_notes"
    )
    assert update_tracking.is_synced_copy("servicenow", "snow001", "comment", "journal002")


@patch.object(sync, "find_by_snow_id")
@patch.object(sync.servicenow_service, "list_incident_attachments")
@patch.object(sync.servicenow_service, "download_incident_attachment")
@patch.object(sync.sdp_service, "upload_request_attachment")
@patch.object(sync.sdp_service, "add_request_note")
def test_update_from_servicenow(
    mock_comment,
    mock_upload,
    mock_download,
    mock_list,
    mock_mapping
):

    mock_mapping.return_value = DUMMY_MAPPING

    mock_list.return_value = [
        {
            "sys_id": "attachment001",
            "file_name": "test.txt",
            "content_type": "text/plain"
        }
    ]

    mock_download.return_value = DUMMY_FILE

    mock_upload.return_value = {
        "response_status": [
            {"status_code": 2000}
        ],
        "files": [
            {
                "id": "502",
                "file_id": "4001",
                "name": "test.txt"
            }
        ]
    }

    mock_comment.return_value = {"request_note": {"id": "note002"}}

    result = sync.update_from_servicenow(
        "snow001",
        "Comment from ServiceNow",
        ["attachment001"],
        comment_id="journal001"
    )

    assert result["status"] == "success"
    assert result["comment_updated"] is True
    assert result["attachments_transferred"] == ["test.txt"]

    mock_download.assert_called_once_with(
        "attachment001"
    )

    mock_upload.assert_called_once_with(
        "1001",
        "test.txt",
        DUMMY_FILE,
        "text/plain"
    )

    mock_comment.assert_called_once_with(
        "1001",
        "Comment from ServiceNow",
        public=False
    )
    assert update_tracking.is_synced_copy("sdp", "1001", "comment", "note002")
    assert update_tracking.is_synced_copy(
        "sdp",
        "1001",
        "attachment",
        "502"
    ) is True

@patch.object(sync, "find_by_sdp_id")
@patch.object(sync.sdp_service, "list_all_request_attachments")
@patch.object(sync.sdp_service, "download_sdp_attachment")
@patch.object(sync.servicenow_service, "upload_incident_attachment")
@patch.object(sync.servicenow_service, "add_incident_comment_with_id")
def test_duplicate_prevention(
    mock_comment,
    mock_upload,
    mock_download,
    mock_list,
    mock_mapping
):

    mock_mapping.return_value = DUMMY_MAPPING

    mock_list.return_value = [
        {"id": "501", "file_id": "60008", "name": "test.txt", "content_type": "text/plain"}
    ]

    mock_download.return_value = DUMMY_FILE

    mock_upload.return_value = {
        "result": {"sys_id": "attachment002"}
    }

    mock_comment.return_value = "journal003"

    # First synchronization
    first = sync.update_from_sdp(
        "1001",
        "Test comment",
        ["501"],
        comment_id="note001"
    )

    # Repeat the same synchronization
    second = sync.update_from_sdp(
        "1001",
        "Test comment",
        ["501"],
        comment_id="note001"
    )

    assert first["comment_updated"] is True
    assert second["comment_updated"] is False

    assert first["attachments_transferred"] == ["test.txt"]
    assert second["attachments_transferred"] == []

    mock_upload.assert_called_once()
    mock_comment.assert_called_once()
    mock_download.assert_called_once()

@patch.object(sync, "find_by_snow_id")
@patch.object(sync.servicenow_service, "list_incident_attachments")
@patch.object(sync.servicenow_service, "download_incident_attachment")
@patch.object(sync.sdp_service, "upload_request_attachment")
def test_reverse_attachment_loop(
    mock_upload,
    mock_download,
    mock_list,
    mock_mapping
):

    mock_mapping.return_value = DUMMY_MAPPING

    # Record an attachment previously copied from SDP
    update_tracking.mark_processed(
        "sdp",
        "1001",
        "attachment",
        "501",
        destination_id="attachment002",
        destination_incident_id="snow001"
    )

    mock_list.return_value = [
        {
            "sys_id": "attachment002",
            "file_name": "test.txt",
            "content_type": "text/plain"
        }
    ]

    # Attempt to transfer the same attachment back
    result = sync.update_from_servicenow(
        "snow001",
        "",
        ["attachment002"]
    )

    assert result["status"] == "success"
    assert result["attachments_transferred"] == []
    assert result["comment_updated"] is False

    mock_download.assert_not_called()
    mock_upload.assert_not_called()

@patch.object(sync, "find_by_sdp_id")
@patch.object(sync.sdp_service, "list_all_request_attachments")
@patch.object(sync.sdp_service, "download_sdp_attachment")
@patch.object(sync.servicenow_service, "upload_incident_attachment")
def test_reverse_sdp_attachment_loop(
    mock_upload,
    mock_download,
    mock_list,
    mock_mapping
):

    mock_mapping.return_value = DUMMY_MAPPING

    update_tracking.mark_processed(
        "servicenow",
        "snow001",
        "attachment",
        "attachment001",
        destination_id="502",
        destination_incident_id="1001"
    )

    mock_list.return_value = [
        {
            "id": "502",
            "file_id": "4001",
            "name": "test.txt"
        }
    ]

    result = sync.update_from_sdp(
        "1001",
        "",
        ["502"]
    )

    assert result["status"] == "success"
    assert result["attachments_transferred"] == []
    assert result["comment_updated"] is False

    mock_download.assert_not_called()
    mock_upload.assert_not_called()

@patch.object(sync, "find_by_snow_id")
@patch.object(
    sync.servicenow_service,
    "list_incident_attachments"
)
@patch.object(sync.sdp_service, "add_request_note")
def test_servicenow_comment_loop(
    mock_comment,
    mock_list,
    mock_mapping
):

    mock_mapping.return_value = DUMMY_MAPPING
    mock_list.return_value = []

    result = sync.update_from_servicenow(
        "snow001",
        "Test comment\n\n[REST-EBONDING:sdp:note001]",
        [],
        comment_id="journal002"
    )

    assert result["status"] == "success"
    assert result["comment_updated"] is False

    mock_comment.assert_not_called()

@patch.object(sync, "find_by_sdp_id")
@patch.object(
    sync.sdp_service,
    "list_all_request_attachments"
)
@patch.object(
    sync.servicenow_service,
    "add_incident_comment_with_id"
)
def test_sdp_comment_loop(
    mock_comment,
    mock_list,
    mock_mapping
):

    mock_mapping.return_value = DUMMY_MAPPING
    mock_list.return_value = []

    result = sync.update_from_sdp(
        "1001",
        "Test comment\n\n"
        "[REST-EBONDING:servicenow:journal001]",
        [],
        comment_id="note002"
    )

    assert result["status"] == "success"
    assert result["comment_updated"] is False

    mock_comment.assert_not_called()

@patch.object(sync, "find_by_sdp_id")
@patch.object(sync.sdp_service, "list_all_request_attachments")
@patch.object(sync.sdp_service, "download_sdp_attachment")
@patch.object(sync.servicenow_service, "upload_incident_attachment")
@patch.object(sync.servicenow_service, "add_incident_comment_with_id")
def test_partial_failure_recovery(
    mock_comment,
    mock_upload,
    mock_download,
    mock_list,
    mock_mapping
):

    mock_mapping.return_value = DUMMY_MAPPING

    mock_list.return_value = [
        {"id": "501", "file_id": "60008", "name": "test.txt", "content_type": "text/plain"}
    ]

    mock_download.return_value = DUMMY_FILE

    mock_upload.return_value = {
        "result": {
            "sys_id": "attachment002"
        }
    }

    # An uncertain remote write must not be retried blindly.
    mock_comment.side_effect = RuntimeError("Comment posting failed")
    with pytest.raises(RuntimeError, match="Comment posting failed"):
        sync.update_from_sdp("1001", "Test recovery comment", ["501"], comment_id="note001")

    assert update_tracking.is_processed("sdp", "1001", "attachment", "501")
    record = update_tracking.read_tracking()["sdp:1001:comment:note001"]
    assert record["status"] == "pending"
    assert update_tracking.has_pending_comment("servicenow", "snow001")

    result = sync.update_from_sdp("1001", "Test recovery comment", ["501"], comment_id="note001")
    assert result["comment_updated"] is False
    assert result["attachments_transferred"] == []
    mock_upload.assert_called_once()
    mock_download.assert_called_once()
    mock_comment.assert_called_once()

    # Reverse synchronization is blocked until reconciliation.
    with patch.object(sync, "find_by_snow_id", return_value=DUMMY_MAPPING), \
         patch.object(sync.servicenow_service, "list_incident_attachments", return_value=[]), \
         patch.object(sync.sdp_service, "add_request_note") as reverse:
        result = sync.update_from_servicenow("snow001", "Test recovery comment", [], comment_id="journal002")
        assert result["comment_updated"] is False
        reverse.assert_not_called()


@pytest.mark.parametrize("source, incident_id, item_id, destination_id, destination_incident_id", [
    ("sdp", "1001", "note001", "journal002", "snow001"),
    ("servicenow", "snow001", "journal001", "note002", "1001"),
])
def test_clean_comment_reverse_loop(source, incident_id, item_id, destination_id, destination_incident_id):
    update_tracking.mark_processed(source, incident_id, "comment", item_id,
        destination_id=destination_id, destination_incident_id=destination_incident_id)
    with patch.object(sync, "find_by_sdp_id", return_value=DUMMY_MAPPING), \
         patch.object(sync, "find_by_snow_id", return_value=DUMMY_MAPPING), \
         patch.object(sync.sdp_service, "list_all_request_attachments", return_value=[]), \
         patch.object(sync.servicenow_service, "list_incident_attachments", return_value=[]), \
         patch.object(sync.sdp_service, "add_request_note") as sdp_post, \
         patch.object(sync.servicenow_service, "add_incident_comment_with_id") as snow_post:
        if source == "sdp":
            result = sync.update_from_servicenow(destination_incident_id, "Clean comment", [], comment_id=destination_id)
        else:
            result = sync.update_from_sdp(destination_incident_id, "Clean comment", [], comment_id=destination_id)
        assert result["comment_updated"] is False
        sdp_post.assert_not_called()
        snow_post.assert_not_called()

@patch.object(sync, "find_by_sdp_id")
@patch.object(sync.sdp_service, "list_all_request_attachments")
@patch.object(sync.sdp_service, "download_sdp_attachment")
@patch.object(sync.sdp_service, "download_sdp_note_attachment")
@patch.object(sync.servicenow_service, "upload_incident_attachment")
def test_sdp_note_attachment_transfer(
    mock_upload,
    mock_note_download,
    mock_request_download,
    mock_list,
    mock_mapping
):

    mock_mapping.return_value = DUMMY_MAPPING

    mock_list.return_value = [
        {
            "id": "503",
            "file_id": "66003",
            "note_id": "note003",
            "name": "attachment.txt",
            "content_type": "text/plain",
            "attachment_source": "note"
        }
    ]

    mock_note_download.return_value = DUMMY_FILE

    mock_upload.return_value = {
        "result": {
            "sys_id": "attachment003"
        }
    }

    result = sync.update_from_sdp(
        "1001",
        "",
        ["503"]
    )

    assert result["status"] == "success"

    assert result["attachments_transferred"] == [
        "attachment.txt"
    ]

    assert result["comment_updated"] is False

    mock_note_download.assert_called_once_with(
        "1001",
        "note003",
        "66003"
    )

    mock_request_download.assert_not_called()

    mock_upload.assert_called_once_with(
        "snow001",
        "attachment.txt",
        DUMMY_FILE,
        "text/plain"
    )

    assert update_tracking.is_processed(
        "sdp",
        "1001",
        "attachment",
        "503"
    )

    assert update_tracking.is_synced_copy(
        "servicenow",
        "snow001",
        "attachment",
        "attachment003"
    )