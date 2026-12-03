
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
