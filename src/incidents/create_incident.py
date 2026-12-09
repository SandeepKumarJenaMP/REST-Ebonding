from html import escape
from html.parser import HTMLParser
from threading import Lock

from src.config import config
from src.services import sdp_service
from src.services import servicenow_service
from src.utils import incident_mapping
from src.utils.logger import logger


SDP_MARKER = "[SYNC_FROM_SDP:"
SNOW_MARKER = "[SYNC_FROM_SNOW:"

_creation_lock = Lock()


class TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)

    def handle_starttag(self, tag, attrs):
        if tag in ("br", "p", "div", "li"):
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in ("p", "div", "li"):
            self.parts.append("\n")


def html_to_text(value):
    parser = TextExtractor()
    parser.feed(str(value or ""))
    parser.close()

    return "".join(parser.parts).strip()


def text_to_html(value):
    return escape(str(value or "")).replace("\n", "<br>")


def existing_result(mapping):
    if mapping.get("status") == "completed":
        return {
            "status": "skipped",
            "reason": "Incident already synchronized",
            "mapping": mapping
        }

    return {
        "status": "pending",
        "reason": "Previous creation requires verification",
        "mapping": mapping
    }


def format_sdp_display_id(display_id):
    if display_id is None:
        raise ValueError("SDP display ID is missing")

    value = str(display_id).strip().lstrip("#")

    if not value:
        raise ValueError("SDP display ID is empty")

    return f"#{value}"


def update_cross_references(mapping):
    sdp_id = mapping["sdp_id"]
    snow_sys_id = mapping["snow_sys_id"]

    if not (
        config.SDP_SNOW_NUMBER_FIELD
        or config.SNOW_SDP_REQUEST_ID_FIELD
    ):
        return {"status": "disabled"}

    errors = []

    try:
        if config.SDP_SNOW_NUMBER_FIELD:
            snow_number = mapping["snow_number"]

            if not snow_number:
                raise ValueError("ServiceNow number is missing")

            sdp_service.update_request(
                sdp_id,
                {
                    "udf_fields": {
                        config.SDP_SNOW_NUMBER_FIELD: snow_number
                    }
                }
            )

    except Exception as error:
        errors.append("SDP")

        logger.error(
            "SDP cross-reference update failed: %s",
            type(error).__name__
        )

    try:
        if config.SNOW_SDP_REQUEST_ID_FIELD:
            sdp_incident = sdp_service.get_request(sdp_id)

            display_id = format_sdp_display_id(
                sdp_incident.get("display_id")
            )

            servicenow_service.update_incident(
                snow_sys_id,
                {
                    config.SNOW_SDP_REQUEST_ID_FIELD: display_id
                }
            )

    except Exception as error:
        errors.append("ServiceNow")

        logger.error(
            "ServiceNow cross-reference update failed: %s",
            type(error).__name__
        )

    if errors:
        return {
            "status": "partial_failure",
            "failed_platforms": errors
        }

    logger.info("Incident cross-references updated")

    return {"status": "completed"}


# SDP -> ServiceNow
def create_from_sdp(sdp_id):
    with _creation_lock:
        sdp_id = str(sdp_id)

        existing = incident_mapping.find_by_sdp_id(sdp_id)

        if existing:
            return existing_result(existing)

        sdp_incident = sdp_service.get_request(sdp_id)

        description = html_to_text(
            sdp_incident.get("description")
        )

        if description.startswith(SNOW_MARKER):
            return {
                "status": "skipped",
                "reason": "Incident originated from ServiceNow"
            }

        incident_data = {
            "short_description": sdp_incident["subject"],
            "description": (
                f"{SDP_MARKER}{sdp_id}]\n\n"
                f"{description}"
            ),
            "correlation_id": f"SDP-{sdp_id}"
        }

        if config.SNOW_CALLER_ID:
            incident_data["caller_id"] = config.SNOW_CALLER_ID

        reservation, created = incident_mapping.reserve_mapping(
            "SDP",
            sdp_id
        )

        if not created:
            return existing_result(reservation)

        snow_incident = servicenow_service.create_incident(
            incident_data
        )

        mapping = incident_mapping.save_mapping(
            sdp_id=sdp_id,
            snow_sys_id=snow_incident["sys_id"],
            snow_number=snow_incident.get("number"),
            source="SDP"
        )

        cross_reference = update_cross_references(mapping)

        logger.info("SDP to ServiceNow incident created")

        return {
            "status": "created",
            "direction": "SDP -> ServiceNow",
            "mapping": mapping,
            "cross_reference": cross_reference
        }


# ServiceNow -> SDP
def create_from_servicenow(snow_sys_id):
    with _creation_lock:
        snow_sys_id = str(snow_sys_id)

        existing = incident_mapping.find_by_snow_id(
            snow_sys_id
        )

        if existing:
            return existing_result(existing)

        snow_incident = servicenow_service.get_incident(
            snow_sys_id
        )

        description = str(
            snow_incident.get("description") or ""
        )

        correlation_id = str(
            snow_incident.get("correlation_id") or ""
        )

        if (
            description.startswith(SDP_MARKER)
            or correlation_id.startswith("SDP-")
        ):
            return {
                "status": "skipped",
                "reason": "Incident originated from SDP"
            }

        if not config.SDP_REQUESTER_EMAIL:
            raise RuntimeError("SDP requester email is missing")

        if not config.SDP_INCIDENT_TEMPLATE:
            raise RuntimeError("SDP incident template is missing")

        request_data = {
            "subject": snow_incident["short_description"],
            "description": (
                f"{SNOW_MARKER}{snow_sys_id}]<br><br>"
                f"{text_to_html(description)}"
            ),
            "requester": {
                "email_id": config.SDP_REQUESTER_EMAIL
            },
            "template": {
                "name": config.SDP_INCIDENT_TEMPLATE
            }
        }

        reservation, created = incident_mapping.reserve_mapping(
            "ServiceNow",
            snow_sys_id
        )

        if not created:
            return existing_result(reservation)

        sdp_incident = sdp_service.create_request(
            request_data
        )

        mapping = incident_mapping.save_mapping(
            sdp_id=sdp_incident["id"],
            snow_sys_id=snow_sys_id,
            snow_number=snow_incident.get("number"),
            source="ServiceNow"
        )

        cross_reference = update_cross_references(mapping)

        logger.info("ServiceNow to SDP incident created")

        return {
            "status": "created",
            "direction": "ServiceNow -> SDP",
            "mapping": mapping,
            "cross_reference": cross_reference
        }