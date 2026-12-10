
import re
import hmac
import requests

from flask import Blueprint, request, jsonify
from src.incidents.resolve_incident import (
    resolve_from_sdp,
    resolve_from_servicenow
)

from src.config import config
from src.incidents.create_incident import (
    create_from_sdp,
    create_from_servicenow
)
from src.services import sdp_service
from src.services import servicenow_service
from src.utils.logger import logger


incident_bp = Blueprint(
    "incidents",
    __name__,
    url_prefix="/api/incidents"
)


@incident_bp.before_request
def authenticate_request():
    secret = request.headers.get("x-webhook-secret", "")

    if not config.WEBHOOK_SECRET:
        return jsonify({
            "error": "Webhook secret is not configured"
        }), 503

    if not hmac.compare_digest(
        secret.encode(),
        config.WEBHOOK_SECRET.encode()
    ):
        return jsonify({
            "error": "Unauthorized"
        }), 401


def handle_error(error):
    if isinstance(error, requests.HTTPError):
        status = (
            error.response.status_code
            if error.response is not None
            else None
        )

        logger.error("External API returned HTTP %s", status)

        return jsonify({
            "error": "External API request failed",
            "upstream_status": status
        }), 502

    logger.error(
        "Integration failed: %s",
        type(error).__name__
    )

    if isinstance(error, requests.exceptions.SSLError):
        logger.error("SSL details: %s", error)

    return jsonify({
        "error": "Incident integration failed"
    }), 502


# Test SDP connection using an existing request
@incident_bp.route("/verify/sdp/<request_id>", methods=["GET"])
def verify_sdp(request_id):
    if not re.fullmatch(r"\d+", request_id):
        return jsonify({"error": "Invalid request ID"}), 400

    try:
        incident = sdp_service.get_request(request_id)

        return jsonify({
            "status": "connected",
            "platform": "SDP",
            "id": incident["id"]
        }), 200

    except Exception as error:
        return handle_error(error)


# Test ServiceNow connection using an existing incident
@incident_bp.route("/verify/servicenow/<sys_id>", methods=["GET"])
def verify_servicenow(sys_id):
    if not re.fullmatch(r"[a-fA-F0-9]{32}", sys_id):
        return jsonify({"error": "Invalid sys_id"}), 400

    try:
        incident = servicenow_service.get_incident(sys_id)

        return jsonify({
            "status": "connected",
            "platform": "ServiceNow",
            "sys_id": incident["sys_id"],
            "number": incident.get("number")
        }), 200

    except Exception as error:
        return handle_error(error)


# SDP -> ServiceNow
@incident_bp.route("/create/sdp", methods=["POST"])
def create_sdp_incident():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "JSON body required"}), 400

    sdp_id = str(data.get("id", ""))

    if not re.fullmatch(r"\d+", sdp_id):
        return jsonify({
            "error": "Valid SDP request ID is required"
        }), 400

    try:
        result = create_from_sdp(sdp_id)

        status_code = {
            "created": 201,
            "skipped": 200,
            "pending": 409
        }[result["status"]]

        return jsonify(result), status_code

    except Exception as error:
        return handle_error(error)


# ServiceNow -> SDP
@incident_bp.route("/create/servicenow", methods=["POST"])
def create_snow_incident():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "JSON body required"}), 400

    sys_id = str(data.get("sys_id", "")).lower()

    if not re.fullmatch(r"[a-f0-9]{32}", sys_id):
        return jsonify({
            "error": "Valid ServiceNow sys_id is required"
        }), 400

    try:
        result = create_from_servicenow(sys_id)

        status_code = {
            "created": 201,
            "skipped": 200,
            "pending": 409
        }[result["status"]]

        return jsonify(result), status_code

    except Exception as error:
        return handle_error(error)



# SDP -> ServiceNow: Resolve incident
@incident_bp.route("/resolve/sdp", methods=["POST"])
def resolve_sdp_incident():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "JSON body required"}), 400

    sdp_id = str(data.get("id", ""))

    if not re.fullmatch(r"\d+", sdp_id):
        return jsonify({
            "error": "Valid SDP request ID is required"
        }), 400

    try:
        result = resolve_from_sdp(sdp_id)

        status_code = {
            "resolved": 200,
            "skipped": 200
        }.get(result["status"], 500)

        return jsonify(result), status_code

    except Exception as error:
        return handle_error(error)


# ServiceNow -> SDP: Resolve incident
@incident_bp.route("/resolve/servicenow", methods=["POST"])
def resolve_snow_incident():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "JSON body required"}), 400

    sys_id = str(data.get("sys_id", "")).lower()

    if not re.fullmatch(r"[a-f0-9]{32}", sys_id):
        return jsonify({
            "error": "Valid ServiceNow sys_id is required"
        }), 400

    try:
        result = resolve_from_servicenow(sys_id)

        status_code = {
            "resolved": 200,
            "skipped": 200
        }.get(result["status"], 500)

        return jsonify(result), status_code

    except Exception as error:
        return handle_error(error)
