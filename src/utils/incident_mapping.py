
import json
from datetime import datetime, timezone
from threading import RLock

from src.config import config


_lock = RLock()


def read_mappings():
    with _lock:
        file_path = config.MAPPING_FILE

        if not file_path.exists():
            return []

        with open(file_path, "r", encoding="utf-8") as file:
            return json.load(file)


def write_mappings(mappings):
    with _lock:
        file_path = config.MAPPING_FILE

        file_path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        temp_path = file_path.with_suffix(".tmp")

        with open(temp_path, "w", encoding="utf-8") as file:
            json.dump(mappings, file, indent=4)

        temp_path.replace(file_path)


def find_by_sdp_id(sdp_id):
    sdp_id = str(sdp_id)

    for item in read_mappings():
        if item.get("sdp_id") == sdp_id:
            return item

    return None


def find_by_snow_id(snow_sys_id):
    snow_sys_id = str(snow_sys_id)

    for item in read_mappings():
        if item.get("snow_sys_id") == snow_sys_id:
            return item

    return None


def reserve_mapping(source, source_id):
    with _lock:
        if source == "SDP":
            existing = find_by_sdp_id(source_id)
        else:
            existing = find_by_snow_id(source_id)

        if existing:
            return existing, False

        mappings = read_mappings()

        mapping = {
            "sdp_id": str(source_id) if source == "SDP" else None,
            "snow_sys_id": str(source_id) if source == "ServiceNow" else None,
            "snow_number": None,
            "source": source,
            "status": "pending",
            "created_at": datetime.now(timezone.utc).isoformat()
        }

        mappings.append(mapping)
        write_mappings(mappings)

        return mapping, True


def save_mapping(sdp_id, snow_sys_id, snow_number, source):
    with _lock:
        mappings = read_mappings()

        sdp_id = str(sdp_id)
        snow_sys_id = str(snow_sys_id)

        matching = [
            item for item in mappings
            if item.get("sdp_id") == sdp_id
            or item.get("snow_sys_id") == snow_sys_id
        ]

        if len(matching) > 1:
            raise RuntimeError("Conflicting incident mappings")

        if matching:
            mapping = matching[0]

            if mapping.get("sdp_id") not in (None, sdp_id):
                raise RuntimeError("Conflicting SDP request ID")

            if mapping.get("snow_sys_id") not in (None, snow_sys_id):
                raise RuntimeError("Conflicting ServiceNow sys_id")
        else:
            mapping = {
                "created_at": datetime.now(timezone.utc).isoformat()
            }

            mappings.append(mapping)

        mapping.update({
            "sdp_id": sdp_id,
            "snow_sys_id": snow_sys_id,
            "snow_number": snow_number,
            "source": source,
            "status": "completed"
        })

        write_mappings(mappings)

        return mapping
