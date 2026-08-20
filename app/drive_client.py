"""
Thin wrapper around the Google Drive API v3, authenticated via a service
account. Handles listing files in the target folder, incremental change
detection via changes.list/startPageToken, and file content download.
"""
import io

from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload

from app.config import DRIVE_SCOPES, GOOGLE_SERVICE_ACCOUNT_JSON

MARKDOWN_MIME_TYPES = {"text/markdown", "text/plain"}
GOOGLE_DOC_MIME_TYPE = "application/vnd.google-apps.document"


def get_drive_service():
    if not GOOGLE_SERVICE_ACCOUNT_JSON:
        raise RuntimeError("GOOGLE_SERVICE_ACCOUNT_JSON env var is not set")
    credentials = service_account.Credentials.from_service_account_file(
        GOOGLE_SERVICE_ACCOUNT_JSON, scopes=DRIVE_SCOPES
    )
    return build("drive", "v3", credentials=credentials, cache_discovery=False)


def get_start_page_token(service) -> str:
    response = service.changes().getStartPageToken().execute()
    return response["startPageToken"]


def list_all_files_in_folder(service, folder_id: str) -> list[dict]:
    """Used only for the very first sync (no page token stored yet)."""
    files = []
    page_token = None
    query = f"'{folder_id}' in parents and trashed = false"
    while True:
        response = service.files().list(
            q=query,
            spaces="drive",
            fields="nextPageToken, files(id, name, mimeType, modifiedTime, md5Checksum)",
            pageToken=page_token,
        ).execute()
        files.extend(response.get("files", []))
        page_token = response.get("nextPageToken")
        if not page_token:
            break
    return files


def list_changes(service, page_token: str, folder_id: str) -> tuple[list[dict], str]:
    """Return (changed_files, new_start_page_token) for changes since page_token.

    Changes are filtered to files that are (still) inside the target folder,
    or that were removed/trashed (surfaced regardless of parents so deletions
    are detected).
    """
    changes = []
    next_token = page_token
    while next_token:
        response = service.changes().list(
            pageToken=next_token,
            spaces="drive",
            fields=(
                "nextPageToken, newStartPageToken, "
                "changes(fileId, removed, file(id, name, mimeType, modifiedTime, md5Checksum, parents, trashed))"
            ),
        ).execute()

        for change in response.get("changes", []):
            file_info = change.get("file")
            if change.get("removed") or (file_info and file_info.get("trashed")):
                changes.append({"file_id": change["fileId"], "removed": True})
                continue
            if file_info and folder_id in (file_info.get("parents") or []):
                changes.append({"file_id": change["fileId"], "removed": False, "file": file_info})

        if "newStartPageToken" in response:
            next_token = response["newStartPageToken"]
            break
        next_token = response.get("nextPageToken")

    return changes, next_token


def download_file_content(service, file_id: str, mime_type: str) -> str:
    """Download a file's raw text content. Google Docs are exported as
    plain text; everything else is downloaded as-is and decoded as UTF-8.
    """
    if mime_type == GOOGLE_DOC_MIME_TYPE:
        request = service.files().export_media(fileId=file_id, mimeType="text/plain")
    else:
        request = service.files().get_media(fileId=file_id)

    buffer = io.BytesIO()
    downloader = MediaIoBaseDownload(buffer, request)
    done = False
    while not done:
        _, done = downloader.next_chunk()
    return buffer.getvalue().decode("utf-8", errors="replace")
