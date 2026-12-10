import json
from pathlib import Path
from threading import RLock

TRACKING_FILE = (
    Path(__file__).resolve().parents[2]
    / "data"
    / "update-tracking.json"
)

_lock = RLock()


def read_tracking():
    with _lock:
        if not TRACKING_FILE.exists():
            return {}

        with TRACKING_FILE.open("r", encoding="utf-8") as file:
            return json.load(file)


def write_tracking(data):
    with _lock:
        TRACKING_FILE.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        temp_file = TRACKING_FILE.with_suffix(".tmp")

        with temp_file.open("w", encoding="utf-8") as file:
            json.dump(data, file, indent=4)

        temp_file.replace(TRACKING_FILE)


def is_processed(source, incident_id, item_type, item_id):

    key = f"{source}:{incident_id}:{item_type}:{item_id}"

    with _lock:
        data = read_tracking()
        return key in data


def mark_processed(
    source,
    incident_id,
    item_type,
    item_id,
    destination_id=None,
    destination_incident_id=None
):

    key = f"{source}:{incident_id}:{item_type}:{item_id}"

    with _lock:
        data = read_tracking()

        data[key] = {
            "source": source,
            "incident_id": incident_id,
            "item_type": item_type,
            "item_id": item_id,
            "destination_id": destination_id,
            "destination_incident_id": destination_incident_id,
            "status": "completed"
        }

        write_tracking(data)

def is_synced_copy(source, incident_id, item_type, item_id):

    opposite_source = {
        "sdp": "servicenow",
        "servicenow": "sdp"
    }.get(source)

    if not opposite_source:
        raise ValueError("Invalid source system")

    if not item_id:
        return False

    with _lock:
        data = read_tracking()

        for record in data.values():

            if (
                record.get("source") == opposite_source
                and record.get("item_type") == item_type
                and record.get("status") == "completed"
                and str(record.get("destination_id")) == str(item_id)
                and str(record.get("destination_incident_id"))
                    == str(incident_id)
            ):
                return True

        return False

def build_synced_comment(source, comment_id, comment):

    marker = f"[REST-EBONDING:{source}:{comment_id}]"

    return f"{comment}\n\n{marker}"


def is_synced_comment(comment):

    if not comment:
        return False

    return "[REST-EBONDING:" in comment

def should_skip_comment(source, incident_id, comment_id, comment):

    # Skip empty comments
    if not comment or not comment.strip():
        return True

    # Skip previously processed comments
    if is_processed(
        source,
        incident_id,
        "comment",
        comment_id
    ):
        return True

    # Skip comments received from the opposite system
    if is_synced_copy(
        source,
        incident_id,
        "comment",
        comment_id
    ):
        return True

    # Backward compatibility for old synchronized comments
    if is_synced_comment(comment):
        return True

    return False

def mark_pending(source, incident_id, item_type, item_id,
                 destination_incident_id):

    key = f"{source}:{incident_id}:{item_type}:{item_id}"

    with _lock:
        data = read_tracking()

        data[key] = {
            "source": source,
            "incident_id": incident_id,
            "item_type": item_type,
            "item_id": item_id,
            "destination_incident_id": destination_incident_id,
            "destination_id": None,
            "status": "pending"
        }

        write_tracking(data)


def has_pending_comment(source, incident_id):

    opposite_source = {
        "sdp": "servicenow",
        "servicenow": "sdp"
    }[source]

    with _lock:
        return any(
            record.get("source") == opposite_source
            and record.get("item_type") == "comment"
            and record.get("status") == "pending"
            and str(record.get("destination_incident_id"))
                == str(incident_id)
            for record in read_tracking().values()
        )