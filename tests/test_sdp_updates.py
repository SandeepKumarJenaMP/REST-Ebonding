from unittest.mock import patch
from src.services import sdp_service as sdp


def test_get_request_notes():

    dummy_response = {
        "notes": [
            {
                "id": "101",
                "description": "Test note"
            }
        ]
    }

    with patch.object(
        sdp, "sdp_request",
        return_value=dummy_response
    ) as mock_api:

        result = sdp.get_request_notes("1001")

        assert len(result) == 1
        assert result[0]["description"] == "Test note"

        mock_api.assert_called_once_with(
            "GET", "/1001/notes"
        )


def test_add_request_note():

    with patch.object(
        sdp,
        "sdp_request",
        return_value={"request_note": {"id": "101"}}
    ) as mock_api:

        sdp.add_request_note("1001", "Test note")

        mock_api.assert_called_once_with(
            "POST",
            "/1001/notes",
            payload={
                "request_note": {
                    "description": "Test note",
                    "show_to_requester": False,
                    "mark_first_response": False,
                    "add_to_linked_requests": False,
                    "notify_technician": False
                }
            }
        )

from unittest.mock import MagicMock


def test_list_request_attachments():
    dummy_request = {
        "attachments": [
            {
                "id": "501",
                "name": "test.txt"
            }
        ]
    }

    with patch.object(
        sdp, "get_request",
        return_value=dummy_request
    ):
        result = sdp.list_request_attachments("1001")

        assert len(result) == 1
        assert result[0]["id"] == "501"


def test_download_sdp_attachment():
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.content = b"Test attachment content"

    with patch.object(
        sdp.requests, "get",
        return_value=mock_response
    ) as mock_get:

        result = sdp.download_sdp_attachment(
            "1001", "501"
        )

        assert result == b"Test attachment content"
        mock_get.assert_called_once()


def test_upload_request_attachment():
    mock_response = MagicMock()
    mock_response.status_code = 200

    mock_response.json.return_value = {
        "response_status": {
            "status_code": 2000
        }
    }

    with patch.object(
        sdp.requests, "post",
        return_value=mock_response
    ) as mock_post:

        result = sdp.upload_request_attachment(
            "1001",
            "test.txt",
            b"Test attachment content"
        )

        assert result["response_status"]["status_code"] == 2000

        mock_post.assert_called_once()

        uploaded_file = mock_post.call_args.kwargs["files"]

        assert uploaded_file["filename"][0] == "test.txt"
        assert uploaded_file["filename"][1] == b"Test attachment content"