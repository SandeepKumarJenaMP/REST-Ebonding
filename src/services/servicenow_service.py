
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

    if not response.ok:
        print("ServiceNow HTTP Status:", response.status_code)
        print("ServiceNow Error:", response.text)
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

    incident = result.get("result", {})

    if incident and incident.get("sys_id") != sys_id:
        raise RuntimeError(
            "ServiceNow returned an unexpected incident"
        )

    return incident