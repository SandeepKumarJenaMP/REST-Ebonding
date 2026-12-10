from unittest.mock import patch
from src.services import servicenow_service as snow


def test_get_incident_journal():
    dummy_response = {
        "result": [
            {
                "sys_id": "comment001",
                "element": "comments",
                "value": "Testing synchronization"
            }
        ]
    }

    with patch.object(
        snow, "snow_api_request",
        return_value=dummy_response
    ) as mock_api:

        result = snow.get_incident_journal("incident001")

        assert len(result) == 1
        assert result[0]["value"] == "Testing synchronization"

        mock_api.assert_called_once()
        assert mock_api.call_args.args == (
            "GET",
            "/api/now/table/sys_journal_field"
        )


def test_add_incident_comment():
    with patch.object(
        snow, "snow_request",
        return_value={"result": {"sys_id": "incident001"}}
    ) as mock_api:

        snow.add_incident_comment(
            "incident001",
            "Test comment"
        )

        mock_api.assert_called_once_with(
            "PATCH",
            "/incident001",
            payload={"comments": "Test comment"}
        )


def test_download_attachment():
    dummy_file = b"Sample attachment content"

    with patch.object(
        snow, "snow_api_request",
        return_value=dummy_file
    ):

        result = snow.download_incident_attachment(
            "attachment001"
        )

        assert result == dummy_file

def test_list_incident_attachments():

    dummy_response = {
        "result": [
            {
                "sys_id": "attachment001",
                "file_name": "test.txt",
                "content_type": "text/plain"
            }
        ]
    }

    with patch.object(
        snow,
        "snow_api_request",
        return_value=dummy_response
    ) as mock_api:

        result = snow.list_incident_attachments("snow001")

        assert len(result) == 1
        assert result[0]["file_name"] == "test.txt"

        mock_api.assert_called_once_with(
            "GET",
            "/api/now/attachment",
            params={
                "sysparm_query": (
                    "table_name=incident^table_sys_id=snow001"
                ),
                "sysparm_limit": 100
            }
        )


def test_upload_incident_attachment():

    dummy_file = b"Sample attachment content"

    with patch.object(
        snow,
        "snow_api_request",
        return_value={
            "result": {"sys_id": "attachment002"}
        }
    ) as mock_api:

        result = snow.upload_incident_attachment(
            "snow001",
            "test.txt",
            dummy_file,
            "text/plain"
        )

        assert result["result"]["sys_id"] == "attachment002"

        mock_api.assert_called_once_with(
            "POST",
            "/api/now/attachment/file",
            params={
                "table_name": "incident",
                "table_sys_id": "snow001",
                "file_name": "test.txt"
            },
            data=dummy_file,
            headers={
                "Content-Type": "text/plain"
            }
        )