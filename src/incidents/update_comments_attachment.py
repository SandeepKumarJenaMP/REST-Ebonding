from src.utils.update_tracking import (
    is_processed,
    mark_processed,
    is_synced_copy,
    build_synced_comment,
    is_synced_comment,
    should_skip_comment,
    mark_pending,
    has_pending_comment
)
def list_incident_attachments(incident_sys_id):

    result = servicenow_service.snow_api_request(
        "GET",
        "/api/now/attachment",
        params={
            "sysparm_query": (
                f"table_name=incident^table_sys_id={incident_sys_id}"
            ),
            "sysparm_fields": (
                "sys_id,file_name,content_type,size_bytes"
            ),
            "sysparm_limit": 100
        }
    )

    return result.get("result", [])


def download_incident_attachment(attachment_sys_id):

    return servicenow_service.snow_api_request(
        "GET",
        f"/api/now/attachment/{attachment_sys_id}/file",
        headers={
            "Accept": "*/*"
        }
    )


def upload_incident_attachment(
    incident_sys_id,
    file_name,
    file_content,
    content_type="application/octet-stream"
):

    result = servicenow_service.snow_api_request(
        "POST",
        "/api/now/attachment/file",
        params={
            "table_name": "incident",
            "table_sys_id": incident_sys_id,
            "file_name": file_name
        },
        data=file_content,
        headers={
            "Content-Type": content_type
        }
    )

    return result.get("result", {})


from src.services import sdp_service
from src.services import servicenow_service
from src.utils.incident_mapping import (
    find_by_sdp_id,
    find_by_snow_id
)


def update_from_sdp(sdp_id, comment, attachment_ids=None,comment_id=None):

    attachment_ids = attachment_ids or []
    if comment and comment.strip() and not comment_id:
        raise ValueError("Source comment ID is required")

    # Step 1: Find existing incident mapping
    mapping = find_by_sdp_id(sdp_id)

    if not mapping or mapping.get("status") != "completed":
        raise ValueError("Completed incident mapping not found")

    snow_sys_id = mapping.get("snow_sys_id")

    if not snow_sys_id:
        raise ValueError("ServiceNow sys_id not found")

    # Step 2: Retrieve source attachments

    attachments = sdp_service.list_all_request_attachments(sdp_id)

    attachment_map = {
        str(item["id"]): item
        for item in attachments
    }

    # Step 3: Validate and download selected attachments
    files = []

    for attachment_id in dict.fromkeys(map(str, attachment_ids)):

        # Prevent reverse synchronization
        if is_synced_copy(
            "sdp",
            sdp_id,
            "attachment",
            attachment_id
        ):
            continue

        # Prevent duplicate synchronization
        if is_processed(
            "sdp",
            sdp_id,
            "attachment",
            attachment_id
        ):
            continue

        attachment = attachment_map.get(attachment_id)

        if not attachment:
            raise ValueError(
                f"Attachment {attachment_id} not found"
            )

        file_id = attachment.get("file_id")

        if not file_id:
            raise ValueError(
                f"Attachment {attachment_id} has no file_id"
            )

        note_id = attachment.get("note_id")

        if note_id:

            file_content = (
                sdp_service.download_sdp_note_attachment(
                    sdp_id,
                    note_id,
                    file_id
                )
            )

        else:

            file_content = (
                sdp_service.download_sdp_attachment(
                    sdp_id,
                    file_id
                )
            )

        files.append({
            "id": attachment_id,
            "name": attachment.get("name", "attachment"),
            "content": file_content,
            "content_type": (
                attachment.get("content_type")
                or "application/octet-stream"
            )
        })
    # Step 4: Upload attachments to ServiceNow
    transferred_files = []

    for file in files:

        response = servicenow_service.upload_incident_attachment(
            snow_sys_id,
            file["name"],
            file["content"],
            file["content_type"]
        )

        destination_id = response.get("result", {}).get("sys_id")
        if not destination_id:
            raise RuntimeError(
                "ServiceNow destination attachment ID not found"
            )

        mark_processed(
            "sdp",
            sdp_id,
            "attachment",
            file["id"],
            destination_id=destination_id,
            destination_incident_id=snow_sys_id
        )

        transferred_files.append(file["name"])

    # Step 5: Add comment as an internal work note
    
    comment_updated = False

    if (
        not has_pending_comment("sdp", sdp_id)
        and not should_skip_comment(
            "sdp", sdp_id, comment_id, comment
        )
    ):

        mark_pending(
            "sdp",
            sdp_id,
            "comment",
            comment_id,
            snow_sys_id
        )

        destination_id = (
            servicenow_service.add_incident_comment_with_id(
                snow_sys_id,
                comment,
                journal_type="work_notes"
            )
        )

        mark_processed(
            "sdp",
            sdp_id,
            "comment",
            comment_id,
            destination_id=str(destination_id),
            destination_incident_id=snow_sys_id
        )

        comment_updated = True    
    # Step 6: Return synchronization result
    return {
        "status": "success",
        "direction": "SDP_TO_SERVICENOW",
        "sdp_id": sdp_id,
        "snow_sys_id": snow_sys_id,
        "comment_updated": comment_updated,
        "attachments_transferred": transferred_files
    }

def update_from_servicenow(
    snow_sys_id,
    comment,
    attachment_ids=None,
    comment_id=None
    ):

    attachment_ids = attachment_ids or []
    if comment and comment.strip() and not comment_id:
        raise ValueError("Source comment ID is required")

    # Step 1: Find existing incident mapping
    mapping = find_by_snow_id(snow_sys_id)

    if not mapping or mapping.get("status") != "completed":
        raise ValueError("Completed incident mapping not found")

    sdp_id = mapping.get("sdp_id")

    if not sdp_id:
        raise ValueError("SDP request ID not found")

    # Step 2: Retrieve ServiceNow attachments
    attachments = (
        servicenow_service.list_incident_attachments(
            snow_sys_id
        )
    )

    attachment_map = {
        str(item["sys_id"]): item
        for item in attachments
    }

    # Step 3: Validate and download selected attachments
    files = []

    for attachment_id in dict.fromkeys(map(str, attachment_ids)):
        if is_synced_copy(
            "servicenow",
            snow_sys_id,
            "attachment",
            attachment_id
        ):
            continue
        if is_processed(
            "servicenow", snow_sys_id, "attachment", attachment_id
            ):
            continue
        attachment = attachment_map.get(attachment_id)

        if not attachment:
            raise ValueError(
                f"Attachment {attachment_id} not found"
            )

        file_content = (
            servicenow_service.download_incident_attachment(
                attachment_id
            )
        )

        files.append({
            "id": attachment_id,
            "name": attachment["file_name"],
            "content": file_content,
            "content_type": attachment.get(
                "content_type",
                "application/octet-stream"
            )
        })

    # Step 4: Upload attachments to SDP
    transferred_files = []

    for file in files:

        response = sdp_service.upload_request_attachment(
            sdp_id,
            file["name"],
            file["content"],
            file["content_type"]
        )

        uploaded_files = response.get("files", [])

        destination_id = None

        if uploaded_files:
            destination_id = (
                uploaded_files[0].get("id")
                or uploaded_files[0].get("file_id")
            )

        mark_processed(
            "servicenow",
            snow_sys_id,
            "attachment",
            file["id"],
            destination_id=destination_id,
            destination_incident_id=sdp_id
        )

        transferred_files.append(file["name"])

    # Step 5: Add comment to SDP
        
    comment_updated = False

    if (
        not has_pending_comment("servicenow", snow_sys_id)
        and not should_skip_comment(
            "servicenow", snow_sys_id, comment_id, comment
        )
    ):

        mark_pending(
            "servicenow",
            snow_sys_id,
            "comment",
            comment_id,
            sdp_id
        )

        response = sdp_service.add_request_note(
            sdp_id,
            comment,
            public=False
        )

        destination_id = response.get(
            "request_note", {}
        ).get("id")

        if not destination_id:
            raise RuntimeError(
                "SDP destination note ID not found"
            )

        mark_processed(
            "servicenow",
            snow_sys_id,
            "comment",
            comment_id,
            destination_id=str(destination_id),
            destination_incident_id=sdp_id
        )

        comment_updated = True

    # Step 6: Return synchronization result
    return {
        "status": "success",
        "direction": "SERVICENOW_TO_SDP",
        "snow_sys_id": snow_sys_id,
        "sdp_id": sdp_id,
        "comment_updated": comment_updated,
        "attachments_transferred": transferred_files
    }