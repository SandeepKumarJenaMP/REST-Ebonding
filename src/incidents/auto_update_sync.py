from src.config import config
from src.services import sdp_service, servicenow_service
from src.utils import incident_mapping
from src.utils.logger import logger

from src.utils.update_tracking import (
    is_processed,
    is_synced_copy,
    is_synced_comment,
    should_skip_comment
)

from src.incidents.update_comments_attachment import (
    update_from_sdp,
    update_from_servicenow
)


def sync_sdp_updates(sdp_id):

    notes = sdp_service.get_request_notes(sdp_id)
    attachments = sdp_service.list_all_request_attachments(sdp_id)

    logger.info("Checking SDP request: %s", sdp_id)
    logger.info("SDP attachments detected: %s", len(attachments))

    # Synchronize new attachments
    attachment_ids = []

    for attachment in attachments:

        attachment_id = str(attachment["id"])

        processed = is_processed(
            "sdp", sdp_id, "attachment", attachment_id
        )

        synced_copy = is_synced_copy(
            "sdp", sdp_id, "attachment", attachment_id
        )

        logger.info(
            "SDP attachment: %s | Source: %s | "
            "ID: %s | Processed: %s | Synced copy: %s",
            attachment.get("name"),
            attachment.get("attachment_source", "request"),
            attachment_id,
            processed,
            synced_copy
        )

        if processed or synced_copy:
            continue

        attachment_ids.append(attachment_id)

    if attachment_ids:

        result = update_from_sdp(
            sdp_id,
            "",
            attachment_ids
        )

        logger.info(
            "SDP attachments synchronized: %s",
            len(result["attachments_transferred"])
        )

    # Synchronize new comments
    for note in notes:

        note_id = str(note["id"])
        comment = note.get("description") or ""

        if not comment.strip():
            continue

        if should_skip_comment(
            "sdp",
            sdp_id,
            note_id,
            comment
        ):
            continue

        result = update_from_sdp(
            sdp_id,
            comment,
            [],
            comment_id=note_id
        )

        logger.info(
            "SDP comment synchronized: %s",
            result["comment_updated"]
        )


def sync_servicenow_updates(snow_sys_id):

    attachments = (
        servicenow_service.list_incident_attachments(
            snow_sys_id
        )
    )

    comments = servicenow_service.get_incident_journal(
        snow_sys_id,
        "comments"
    )

    work_notes = servicenow_service.get_incident_journal(
        snow_sys_id,
        "work_notes"
    )

    logger.info(
        "Checking ServiceNow incident: %s",
        snow_sys_id
    )

    logger.info(
        "ServiceNow attachments detected: %s",
        len(attachments)
    )

    logger.info(
        "ServiceNow journal entries detected: %s",
        len(comments) + len(work_notes)
    )

    # Synchronize new attachments
    attachment_ids = []

    for attachment in attachments:

        attachment_id = str(attachment["sys_id"])

        if is_processed(
            "servicenow",
            snow_sys_id,
            "attachment",
            attachment_id
        ):
            continue

        if is_synced_copy(
            "servicenow",
            snow_sys_id,
            "attachment",
            attachment_id
        ):
            continue

        attachment_ids.append(attachment_id)

    if attachment_ids:

        result = update_from_servicenow(
            snow_sys_id,
            "",
            attachment_ids
        )

        logger.info(
            "ServiceNow attachments synchronized: %s",
            len(result["attachments_transferred"])
        )

    # Synchronize comments independently
    for journal in comments + work_notes:

        journal_id = str(journal["sys_id"])
        comment = journal.get("value") or ""

        if should_skip_comment(
            "servicenow",
            snow_sys_id,
            journal_id,
            comment
        ):
            continue

        result = update_from_servicenow(
            snow_sys_id,
            comment,
            [],
            comment_id=journal_id
        )

        logger.info(
            "ServiceNow comment synchronized: %s",
            result["comment_updated"]
        )
        
def sync_all_updates():
    prefix = config.SYNC_TEST_PREFIX

    if not prefix or not prefix.strip():
        raise ValueError("Sync test prefix cannot be empty")

    mappings = incident_mapping.read_mappings()

    for mapping in mappings:

        if mapping.get("status") != "completed":
            continue

        sdp_id = mapping.get("sdp_id")
        snow_sys_id = mapping.get("snow_sys_id")

        if not sdp_id or not snow_sys_id:
            continue

        # Verify that both incidents belong to the test scope
        try:
            sdp_incident = sdp_service.get_request(sdp_id)

            snow_incident = (
                servicenow_service.get_incident(snow_sys_id)
            )

            sdp_subject = str(
                sdp_incident.get("subject") or ""
            )

            snow_subject = str(
                snow_incident.get("short_description") or ""
            )

            if not (
                sdp_subject.startswith(prefix)
                and snow_subject.startswith(prefix)
            ):
                continue

        except Exception as error:
            logger.error(
                "Incident scope verification failed: %s",
                type(error).__name__
            )
            continue

        try:
            sync_sdp_updates(sdp_id)

        except Exception as error:
            logger.error(
                "SDP update synchronization failed: %s",
                type(error).__name__
            )

        try:
            sync_servicenow_updates(snow_sys_id)

        except Exception as error:
            logger.error(
                "ServiceNow update synchronization failed: %s",
                type(error).__name__
            )