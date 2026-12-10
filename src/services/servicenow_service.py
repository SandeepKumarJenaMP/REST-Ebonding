import requests
from urllib.parse import quote

from src.config import config


def snow_request(method, path="", payload=None, params=None):
    url = f"{config.SNOW_BASE_URL}/api/now/table/incident{path}"

    headers = {
        "Accept": "application/json",
        "Content-Type": "application/json"
    }

    response = requests.request(
        method=method,
        url=url,
        headers=headers,
        auth=(
            config.SNOW_USERNAME,
            config.SNOW_PASSWORD
        ),
        json=payload,
        params=params,
        timeout=config.REQUEST_TIMEOUT,
        allow_redirects=False
    )

    response.raise_for_status()

    if response.status_code == 204:
        return {}

    return response.json()


def get_incident(sys_id):
    sys_id = quote(str(sys_id), safe="")

    result = snow_request(
        "GET",
        f"/{sys_id}"
    )

    return result["result"]


def create_incident(incident_data):
    result = snow_request(
        "POST",
        payload=incident_data
    )

    incident = result.get("result", {})

    if not incident.get("sys_id"):
        raise RuntimeError(
            "ServiceNow did not return an incident sys_id"
        )

    return incident


def list_new_incidents(since_ms, prefix, batch_size=50):
    from datetime import datetime, timezone
    import re

    if not re.fullmatch(r"[A-Za-z0-9_-]+", prefix):
        raise ValueError("Invalid test prefix")

    if not 1 <= batch_size <= 100:
        raise ValueError("Invalid batch size")

    since_utc = datetime.fromtimestamp(
        since_ms / 1000,
        tz=timezone.utc
    )

    since_text = since_utc.strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    all_incidents = []
    seen_ids = set()
    offset = 0

    while True:
        params = {
            "sysparm_query": (
                f"short_descriptionSTARTSWITH{prefix}"
                f"^sys_created_on>={since_text}"
                "^ORDERBYsys_created_on"
                "^ORDERBYsys_id"
            ),
            "sysparm_fields": (
                "sys_id,number,short_description,"
                "sys_created_on,correlation_id"
            ),
            "sysparm_limit": batch_size,
            "sysparm_offset": offset,
            "sysparm_display_value": "false",
            "sysparm_exclude_reference_link": "true"
        }

        result = snow_request("GET", params=params)
        incidents = result.get("result", [])

        if not incidents:
            break

        new_ids = set()

        for item in incidents:
            sys_id = str(item.get("sys_id") or "")
            subject = str(
                item.get("short_description") or ""
            )

            if not sys_id or sys_id in seen_ids:
                continue

            new_ids.add(sys_id)
            seen_ids.add(sys_id)

            try:
                created_at = datetime.strptime(
                    item["sys_created_on"],
                    "%Y-%m-%d %H:%M:%S"
                ).replace(tzinfo=timezone.utc)
            except (KeyError, ValueError, TypeError):
                continue

            if (
                subject.startswith(prefix)
                and created_at >= since_utc.replace(
                    microsecond=0
                )
            ):
                all_incidents.append(item)

        if not new_ids:
            raise RuntimeError(
                "ServiceNow pagination did not advance"
            )

        offset += batch_size

    return all_incidents



def list_updated_incidents(since_ms, prefix, batch_size=50):
    from datetime import datetime, timezone
    import re

    if not re.fullmatch(r"[A-Za-z0-9_-]+", prefix):
        raise ValueError("Invalid test prefix")

    if not 1 <= batch_size <= 100:
        raise ValueError("Invalid batch size")

    since_utc = datetime.fromtimestamp(
        since_ms / 1000,
        tz=timezone.utc
    )

    since_text = since_utc.strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    all_incidents = []
    seen_ids = set()
    offset = 0

    while True:
        params = {
            "sysparm_query": (
                f"short_descriptionSTARTSWITH{prefix}"
                f"^sys_updated_on>={since_text}"
                "^ORDERBYsys_updated_on"
                "^ORDERBYsys_id"
            ),
            "sysparm_fields": (
                "sys_id,number,short_description,"
                "sys_updated_on,state"
            ),
            "sysparm_limit": batch_size,
            "sysparm_offset": offset,
            "sysparm_display_value": "false",
            "sysparm_exclude_reference_link": "true"
        }

        result = snow_request("GET", params=params)
        incidents = result.get("result", [])

        if not incidents:
            break

        new_ids = set()

        for item in incidents:
            sys_id = str(item.get("sys_id") or "")

            if not sys_id or sys_id in seen_ids:
                continue

            new_ids.add(sys_id)
            seen_ids.add(sys_id)
            all_incidents.append(item)

        if not new_ids:
            raise RuntimeError(
                "ServiceNow pagination did not advance"
            )

        offset += len(incidents)

    return all_incidents


def update_incident(sys_id, incident_data):
    sys_id = quote(str(sys_id), safe="")

    result = snow_request(
        "PATCH",
        f"/{sys_id}",
        payload=incident_data
    )

    incident = result["result"]

    if incident.get("sys_id") != sys_id:
        raise RuntimeError(
            "ServiceNow returned an unexpected incident"
        )

    return incident


def snow_api_request(
    method,
    endpoint,
    params=None,
    data=None,
    headers=None
):
    """Reusable authenticated request for ServiceNow APIs."""

    request_headers = {
        "Accept": "application/json"
    }

    if headers:
        request_headers.update(headers)

    response = requests.request(
        method=method,
        url=f"{config.SNOW_BASE_URL}{endpoint}",
        auth=(
            config.SNOW_USERNAME,
            config.SNOW_PASSWORD
        ),
        headers=request_headers,
        params=params,
        data=data,
        timeout=config.REQUEST_TIMEOUT,
        allow_redirects=False
    )

    response.raise_for_status()

    if response.status_code == 204 or not response.content:
        return {}

    content_type = response.headers.get("Content-Type", "")

    if "application/json" in content_type:
        return response.json()

    return response.content


def get_incident_journal(sys_id, journal_type="comments"):
    """
    Retrieve comments or work notes for a ServiceNow incident.

    journal_type:
        comments   -> Additional comments
        work_notes -> Internal work notes
    """
    if journal_type not in ("comments", "work_notes"):
        raise ValueError("journal_type must be 'comments' or 'work_notes'")

    params = {
        "sysparm_query": (
            f"name=incident^element_id={sys_id}^element={journal_type}"
            "^ORDERBYDESCsys_created_on"
        ),
        "sysparm_fields": (
            "sys_id,element_id,element,value,sys_created_by,sys_created_on"
        ),
        "sysparm_limit": 100
    }

    response = snow_api_request(
        "GET",
        "/api/now/table/sys_journal_field",
        params=params
    )

    return response.get("result", [])


def add_incident_comment(sys_id, comment, journal_type="comments"):
    """
    Add an additional comment or work note to an existing incident.
    """
    if not comment or not comment.strip():
        raise ValueError("Comment cannot be empty")

    if journal_type not in ("comments", "work_notes"):
        raise ValueError("Invalid journal_type")

    payload = {
        journal_type: comment.strip()
    }

    return snow_request(
        "PATCH",
        f"/{sys_id}",
        payload=payload
    )


def download_incident_attachment(attachment_sys_id):
    """
    Download an attachment from ServiceNow as binary data.
    """
    if not attachment_sys_id:
        raise ValueError("Attachment sys_id is required")

    return snow_api_request(
        "GET",
        f"/api/now/attachment/{attachment_sys_id}/file"
    )


def list_incident_attachments(sys_id):

    if not sys_id:
        raise ValueError("Incident sys_id is required")

    params = {
        "sysparm_query": (
            f"table_name=incident^table_sys_id={sys_id}"
        ),
        "sysparm_limit": 100
    }

    response = snow_api_request(
        "GET",
        "/api/now/attachment",
        params=params
    )

    return response.get("result", [])


def upload_incident_attachment(
    sys_id,
    filename,
    file_content,
    content_type="application/octet-stream"
):

    if not sys_id:
        raise ValueError("Incident sys_id is required")

    if not filename:
        raise ValueError("Filename is required")

    params = {
        "table_name": "incident",
        "table_sys_id": sys_id,
        "file_name": filename
    }

    return snow_api_request(
        "POST",
        "/api/now/attachment/file",
        params=params,
        data=file_content,
        headers={
            "Content-Type": content_type
        }
    )


def add_incident_comment_with_id(
    sys_id,
    comment,
    journal_type="work_notes"
):
    comment = comment.strip()

    # Get existing journal IDs before posting
    existing_journals = get_incident_journal(
        sys_id, journal_type
    )

    existing_ids = {
        str(item["sys_id"])
        for item in existing_journals
    }

    # Post clean comment without REST-EBONDING marker
    add_incident_comment(
        sys_id,
        comment,
        journal_type=journal_type
    )

    # Retrieve updated journal entries
    updated_journals = get_incident_journal(
        sys_id, journal_type
    )

    matches = [
        item for item in updated_journals
        if str(item["sys_id"]) not in existing_ids
        and item.get("value", "").strip() == comment
    ]

    if len(matches) != 1:
        raise RuntimeError(
            "Unable to uniquely identify destination journal ID"
        )

    return str(matches[0]["sys_id"])


