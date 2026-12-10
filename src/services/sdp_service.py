import json
import requests
from threading import Lock
from urllib.parse import quote

from src.config import config


_access_token = config.SDP_ACCESS_TOKEN
_token_lock = Lock()


def refresh_access_token():
    global _access_token

    with _token_lock:
        url = f"{config.SDP_ACCOUNTS_URL}/oauth/v2/token"

        payload = {
            "refresh_token": config.SDP_REFRESH_TOKEN,
            "client_id": config.SDP_CLIENT_ID,
            "client_secret": config.SDP_CLIENT_SECRET,
            "grant_type": "refresh_token"
        }

        response = requests.post(
            url,
            data=payload,
            timeout=config.REQUEST_TIMEOUT,
            allow_redirects=False
        )

        response.raise_for_status()
        result = response.json()

        if not result.get("access_token"):
            raise RuntimeError("SDP OAuth token refresh failed")

        _access_token = result["access_token"]

        return _access_token


def sdp_request(method, path="", payload=None):
    global _access_token

    if not _access_token:
        refresh_access_token()

    url = f"{config.SDP_REQUESTS_URL}{path}"

    def send_request():
        headers = {
            "Authorization": f"Zoho-oauthtoken {_access_token}",
            "Accept": "application/vnd.manageengine.sdp.v3+json"
        }

        options = {}

        if payload is not None:
            encoded_payload = {
                "input_data": json.dumps(payload)
            }

            if method.upper() == "GET":
                options["params"] = encoded_payload
            else:
                options["data"] = encoded_payload

        return requests.request(
            method=method,
            url=url,
            headers=headers,
            timeout=config.REQUEST_TIMEOUT,
            allow_redirects=False,
            **options
        )

    response = send_request()

    if response.status_code == 401:
        refresh_access_token()
        response = send_request()

    response.raise_for_status()

    result = response.json()

    statuses = result.get("response_status", [])

    if isinstance(statuses, dict):
        statuses = [statuses]

    for status in statuses:
        if status.get("status") in ("failed", "failure"):
            raise RuntimeError("SDP API operation failed")

    return result


def get_request(request_id):
    request_id = quote(str(request_id), safe="")

    result = sdp_request(
        "GET",
        f"/{request_id}"
    )

    return result["request"]


def create_request(request_data):
    payload = {
        "request": request_data
    }

    result = sdp_request(
        "POST",
        payload=payload
    )

    request = result.get("request", {})

    if not request.get("id"):
        raise RuntimeError("SDP did not return a request ID")

    return request


def list_new_requests(since_ms, prefix, batch_size=50):
    if not prefix or not prefix.strip():
        raise ValueError("Test prefix must not be empty")

    if not 1 <= batch_size <= 100:
        raise ValueError("Batch size must be between 1 and 100")

    all_requests = []
    seen_ids = set()
    start_index = 1

    while True:
        payload = {
            "list_info": {
                "row_count": batch_size,
                "start_index": start_index,
                "sort_field": "created_time",
                "sort_order": "asc",
                "search_criteria": {
                    "field": "subject",
                    "condition": "starts with",
                    "value": prefix,
                    "children": [
                        {
                            "field": "created_time",
                            "condition": "greater or equal",
                            "value": str(since_ms),
                            "logical_operator": "AND"
                        }
                    ]
                }
            }
        }

        result = sdp_request("GET", payload=payload)

        requests_list = result.get("requests", [])
        list_info = result.get("list_info", {})

        if not requests_list:
            break

        new_ids = set()

        for item in requests_list:
            request_id = str(item.get("id") or "")
            subject = str(item.get("subject") or "")
            created_time = item.get("created_time") or {}

            try:
                created_ms = int(created_time.get("value", 0))
            except (ValueError, TypeError):
                continue

            if not request_id or request_id in seen_ids:
                continue

            new_ids.add(request_id)
            seen_ids.add(request_id)

            if (
                subject.startswith(prefix)
                and created_ms >= since_ms
                and item.get("is_service_request") is False
            ):
                all_requests.append(item)

        if not list_info.get("has_more_rows", False):
            break

        if not new_ids:
            raise RuntimeError("SDP pagination did not advance")

        start_index += len(requests_list)

    return all_requests



def update_request(request_id, request_data):
    request_id = quote(str(request_id), safe="")

    payload = {
        "request": request_data
    }

    result = sdp_request(
        "PUT",
        f"/{request_id}",
        payload=payload
    )

    return result["request"]


def list_updated_requests(since_ms, prefix, batch_size=50):
    if not prefix or not prefix.strip():
        raise ValueError("Test prefix must not be empty")

    if not 1 <= batch_size <= 100:
        raise ValueError("Batch size must be between 1 and 100")

    all_requests = []
    seen_ids = set()
    start_index = 1

    while True:
        payload = {
            "list_info": {
                "row_count": batch_size,
                "start_index": start_index,
                "sort_field": "last_updated_time",
                "sort_order": "asc",
                "search_criteria": {
                    "field": "subject",
                    "condition": "starts with",
                    "value": prefix,
                    "children": [
                        {
                            "field": "last_updated_time",
                            "condition": "greater or equal",
                            "value": str(since_ms),
                            "logical_operator": "AND"
                        }
                    ]
                }
            }
        }

        result = sdp_request("GET", payload=payload)

        requests_list = result.get("requests", [])
        list_info = result.get("list_info", {})

        if not requests_list:
            break

        new_ids = set()

        for item in requests_list:
            request_id = str(item.get("id") or "")
            subject = str(item.get("subject") or "")

            if not request_id or request_id in seen_ids:
                continue

            new_ids.add(request_id)
            seen_ids.add(request_id)

            if (
                subject.startswith(prefix)
                and item.get("is_service_request") is False
            ):
                all_requests.append(item)

        if not list_info.get("has_more_rows", False):
            break

        if not new_ids:
            raise RuntimeError("SDP pagination did not advance")

        start_index += len(requests_list)

    return all_requests


def add_request_resolution(request_id, resolution_content):
    request_id = quote(str(request_id), safe="")

    if not resolution_content or not resolution_content.strip():
        raise ValueError("Resolution content cannot be empty")

    payload = {
        "resolution": {
            "content": resolution_content.strip()
        }
    }

    return sdp_request(
        "POST",
        f"/{request_id}/resolutions",
        payload=payload
    )


def update_request_status(request_id, status_name="Resolved"):
    request_id = quote(str(request_id), safe="")

    payload = {
        "request": {
            "status": {
                "name": status_name
            }
        }
    }

    return sdp_request(
        "PUT",
        f"/{request_id}",
        payload=payload
    )


def resolve_request(request_id):
    return update_request_status(
        request_id,
        status_name="Resolved"
    )


def get_request_notes(request_id):
    if not request_id:
        raise ValueError("Request ID is required")

    result = sdp_request(
        "GET",
        f"/{request_id}/notes"
    )

    return result["notes"]


def add_request_note(request_id, comment, public=False):

    if not request_id:
        raise ValueError("Request ID is required")

    if not comment or not comment.strip():
        raise ValueError("Comment is required")

    payload = {
        "request_note": {
            "description": comment.strip(),
            "show_to_requester": public,
            "mark_first_response": False,
            "add_to_linked_requests": False,
            "notify_technician": False
        }
    }

    return sdp_request(
        "POST",
        f"/{request_id}/notes",
        payload=payload
    )


def list_request_attachments(request_id):
    request = get_request(request_id)
    return request.get("attachments", [])


def download_sdp_attachment(request_id, file_id):
    url = (
        f"{config.SDP_REQUESTS_URL}"
        f"/{request_id}/_uploads/{file_id}"
    )

    def download():
        return requests.get(
            url,
            headers={
                "Authorization": f"Zoho-oauthtoken {_access_token}"
            },
            timeout=config.REQUEST_TIMEOUT,
            allow_redirects=False
        )

    response = download()

    if response.status_code == 401:
        refresh_access_token()
        response = download()

    if 300 <= response.status_code < 400:
        raise RuntimeError("Unexpected attachment redirect")

    response.raise_for_status()

    return response.content


def upload_request_attachment(
    request_id,
    filename,
    file_content,
    content_type="application/octet-stream"
):
    url = (
        f"{config.SDP_REQUESTS_URL}"
        f"/{request_id}/_uploads"
    )

    def upload():
        return requests.post(
            url,
            headers={
                "Authorization": f"Zoho-oauthtoken {_access_token}",
                "Accept": "application/vnd.manageengine.sdp.v3+json"
            },
            files={
                "filename": (
                    filename,
                    file_content,
                    content_type
                )
            },
            data={"addtoattachment": "true"},
            timeout=config.REQUEST_TIMEOUT,
            allow_redirects=False
        )

    response = upload()

    if response.status_code == 401:
        refresh_access_token()
        response = upload()

    if 300 <= response.status_code < 400:
        raise RuntimeError("Unexpected attachment redirect")

    response.raise_for_status()

    result = response.json()

    statuses = result.get("response_status", [])

    if isinstance(statuses, dict):
        statuses = [statuses]

    if not statuses or any(
        str(status.get("status_code")) != "2000"
        for status in statuses
    ):
        raise RuntimeError("SDP attachment upload failed")

    return result


def get_request_note_details(request_id, note_id):

    if not request_id or not note_id:
        raise ValueError("Request ID and note ID are required")

    result = sdp_request(
        "GET",
        f"/{request_id}/notes/{note_id}"
    )

    return result["request_note"]


def list_note_attachments(request_id, note_id):

    note = get_request_note_details(
        request_id,
        note_id
    )

    attachments = note.get("attachments") or []

    return [
        {
            **attachment,
            "note_id": str(note_id),
            "attachment_source": "note"
        }
        for attachment in attachments
    ]


def download_sdp_note_attachment(
    request_id,
    note_id,
    file_id
):

    if not request_id or not note_id or not file_id:
        raise ValueError(
            "Request ID, note ID and file ID are required"
        )

    url = (
        f"{config.SDP_REQUESTS_URL}"
        f"/{request_id}/notes/{note_id}"
        f"/_uploads/{file_id}"
    )

    def download(token):
        return requests.get(
            url,
            headers={
                "Authorization": f"Zoho-oauthtoken {token}"
            },
            timeout=config.REQUEST_TIMEOUT,
            allow_redirects=False
        )

    token = _access_token or refresh_access_token()

    response = download(token)

    if response.status_code == 401:
        token = refresh_access_token()
        response = download(token)

    if 300 <= response.status_code < 400:
        raise RuntimeError(
            "Unexpected SDP attachment download redirect"
        )

    response.raise_for_status()

    return response.content


def list_all_request_attachments(request_id):

    if not request_id:
        raise ValueError("Request ID is required")

    all_attachments = {}

    # Retrieve request-level attachments
    request_attachments = list_request_attachments(
        request_id
    )

    for attachment in request_attachments:

        attachment_id = str(attachment["id"])

        all_attachments[attachment_id] = {
            **attachment,
            "note_id": None,
            "attachment_source": "request"
        }

    # Retrieve note-level attachments
    notes = get_request_notes(request_id)

    for note in notes:

        note_id = str(note["id"])

        note_attachments = list_note_attachments(
            request_id,
            note_id
        )

        for attachment in note_attachments:

            attachment_id = str(attachment["id"])

            all_attachments[attachment_id] = attachment

    return list(all_attachments.values())


