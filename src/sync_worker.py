import time
from threading import Event, Thread, Lock

from src.config import config
from src.services import sdp_service
from src.services import servicenow_service
from src.incidents.create_incident import (
    create_from_sdp,
    create_from_servicenow
)
from src.utils import incident_mapping
from src.utils.logger import logger

import os

from src.incidents.auto_update_sync import (
    sync_all_updates
)

_stop_event = Event()
_worker_thread = None
_worker_lock = Lock()


def sync_sdp(since_ms):
    records = sdp_service.list_new_requests(
        since_ms,
        config.SYNC_TEST_PREFIX,
        config.SYNC_BATCH_SIZE
    )

    for record in records:
        sdp_id = str(record["id"])

        try:
            existing = incident_mapping.find_by_sdp_id(sdp_id)

            if existing:
                if existing.get("status") == "pending":
                    logger.warning(
                        "SDP mapping pending verification"
                    )
                continue

            result = create_from_sdp(sdp_id)

            logger.info(
                "Automatic SDP -> ServiceNow: %s",
                result["status"]
            )

        except Exception as error:
            logger.error(
                "SDP synchronization failed: %s",
                type(error).__name__
            )


def sync_servicenow(since_ms):
    records = servicenow_service.list_new_incidents(
        since_ms,
        config.SYNC_TEST_PREFIX,
        config.SYNC_BATCH_SIZE
    )

    for record in records:
        snow_sys_id = str(record["sys_id"])

        try:
            existing = incident_mapping.find_by_snow_id(
                snow_sys_id
            )

            if existing:
                if existing.get("status") == "pending":
                    logger.warning(
                        "ServiceNow mapping pending verification"
                    )
                continue

            result = create_from_servicenow(snow_sys_id)

            logger.info(
                "Automatic ServiceNow -> SDP: %s",
                result["status"]
            )

        except Exception as error:
            logger.error(
                "ServiceNow synchronization failed: %s",
                type(error).__name__
            )


def sync_once(since_ms):

    # Existing SDP incident creation
    try:
        sync_sdp(since_ms)

    except Exception as error:
        logger.error(
            "SDP polling failed: %s",
            type(error).__name__
        )

    # Existing ServiceNow incident creation
    try:
        sync_servicenow(since_ms)

    except Exception as error:
        logger.error(
            "ServiceNow polling failed: %s",
            type(error).__name__
        )

    # Automatic comment and attachment synchronization
    if os.getenv(
        "AUTO_UPDATE_ENABLED", "false"
    ).lower() == "true":

        try:
            sync_all_updates()

        except Exception as error:
            logger.error(
                "Automatic update polling failed: %s",
                type(error).__name__
            )
            

def run_worker(since_ms):
    logger.info("Automatic synchronization worker started")

    while not _stop_event.is_set():
        sync_once(since_ms)

        _stop_event.wait(config.SYNC_INTERVAL)

    logger.info("Automatic synchronization worker stopped")


def start_sync_worker():
    global _worker_thread

    with _worker_lock:
        if not config.SYNC_ENABLED:
            logger.info("Automatic synchronization is disabled")
            return None

        if not config.SYNC_TEST_PREFIX.strip():
            raise ValueError("Sync test prefix cannot be empty")

        if config.SYNC_INTERVAL < 10:
            raise ValueError(
                "Sync interval must be at least 10 seconds"
            )

        if not 1 <= config.SYNC_BATCH_SIZE <= 100:
            raise ValueError("Invalid sync batch size")

        if _worker_thread and _worker_thread.is_alive():
            return _worker_thread

        _stop_event.clear()

        since_ms = int(time.time() * 1000)

        _worker_thread = Thread(
            target=run_worker,
            args=(since_ms,),
            name="incident-sync-worker",
            daemon=True
        )

        _worker_thread.start()

        return _worker_thread


def stop_sync_worker():
    with _worker_lock:
        _stop_event.set()
