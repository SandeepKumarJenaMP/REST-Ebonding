
from threading import Lock

from src.services import sdp_service
from src.services import servicenow_service
from src.utils import incident_mapping
from src.utils.logger import logger


# ServiceNow resolution configuration
SNOW_RESOLVED_STATE = "6"
SNOW_RESOLUTION_CODE = "Resolved by caller"

_resolution_lock = Lock()


def get_sdp_status(request):
    status = request.get("status") or {}

    if isinstance(status, dict):
        return str(status.get("name") or "").strip().lower()

    return str(status).strip().lower()


def get_snow_state(incident):
    state = incident.get("state")

    if state is None:
        state = incident.get("incident_state")

    return str(state or "").strip().lower()


def validate_mapping(mapping, destination_id):
    if not mapping:
        return False

    if mapping.get("status") != "completed":
        return False

    if not mapping.get(destination_id):
        return False

    return True


# SDP -> ServiceNow
def resolve_from_sdp(sdp_id):
    with _resolution_lock:
        sdp_id = str(sdp_id)

        mapping = incident_mapping.find_by_sdp_id(sdp_id)

        if not validate_mapping(mapping, "snow_sys_id"):
            return {
                "status": "skipped",
                "reason": "No completed incident mapping found"
            }

        sdp_incident = sdp_service.get_request(sdp_id)

        if get_sdp_status(sdp_incident) != "resolved":
            return {
                "status": "skipped",
                "reason": "SDP request is not Resolved"
            }

        snow_sys_id = str(mapping["snow_sys_id"])

        snow_incident = servicenow_service.get_incident(
            snow_sys_id
        )

        if get_snow_state(snow_incident) in ("6", "resolved"):
            return {
                "status": "skipped",
                "reason": "ServiceNow incident is already Resolved"
            }

        update_data = {
            "state": SNOW_RESOLVED_STATE,
            "close_code": SNOW_RESOLUTION_CODE,
            "close_notes": "Incident resolved in ServiceDesk Plus."
        }

        servicenow_service.update_incident(
            snow_sys_id,
            update_data
        )

        logger.info(
            "SDP to ServiceNow incident resolution completed"
        )

        return {
            "status": "resolved",
            "direction": "SDP -> ServiceNow",
            "sdp_id": sdp_id,
            "snow_sys_id": snow_sys_id
        }


# ServiceNow -> SDP
def resolve_from_servicenow(snow_sys_id):
    with _resolution_lock:
        snow_sys_id = str(snow_sys_id)

        mapping = incident_mapping.find_by_snow_id(
            snow_sys_id
        )

        if not validate_mapping(mapping, "sdp_id"):
            return {
                "status": "skipped",
                "reason": "No completed incident mapping found"
            }

        snow_incident = servicenow_service.get_incident(
            snow_sys_id
        )

        if get_snow_state(snow_incident) not in ("6", "resolved"):
            return {
                "status": "skipped",
                "reason": "ServiceNow incident is not Resolved"
            }

        sdp_id = str(mapping["sdp_id"])

        sdp_incident = sdp_service.get_request(sdp_id)

        if get_sdp_status(sdp_incident) == "resolved":
            return {
                "status": "skipped",
                "reason": "SDP request is already Resolved"
            }

        sdp_service.resolve_request(sdp_id)

        logger.info(
            "ServiceNow to SDP incident resolution completed"
        )

        return {
            "status": "resolved",
            "direction": "ServiceNow -> SDP",
            "snow_sys_id": snow_sys_id,
            "sdp_id": sdp_id
        }
