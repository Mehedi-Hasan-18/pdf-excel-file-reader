"""
Handles talking to Google Drive: authenticating with a saved token,
listing files in a folder (recursively), and downloading their bytes.
"""

import io
import json
import streamlit as st
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload

SCOPES = ["https://www.googleapis.com/auth/drive.readonly"]

# MIME types we care about
PDF_MIME = "application/pdf"
XLSX_MIMES = [
    "application/vnd.openxmlformats-officedocument.spreadsheetsml.sheet",  # .xlsx
    "application/vnd.ms-excel",  # .xls
    "application/vnd.google-apps.spreadsheet",  # native Google Sheet
]
FOLDER_MIME = "application/vnd.google-apps.folder"


def get_drive_service():
    """Build an authenticated Drive API client from the stored token secret."""
    token_info = json.loads(st.secrets["GOOGLE_TOKEN_JSON"])
    creds = Credentials.from_authorized_user_info(token_info, SCOPES)

    if creds.expired and creds.refresh_token:
        creds.refresh(Request())

    return build("drive", "v3", credentials=creds)


def list_files_in_folder(service, folder_id, _seen=None):
    """Recursively list all PDF/Excel files inside a Drive folder (and subfolders)."""
    if _seen is None:
        _seen = set()
    if folder_id in _seen:
        return []
    _seen.add(folder_id)

    files = []
    page_token = None
    query = f"'{folder_id}' in parents and trashed = false"

    while True:
        response = service.files().list(
            q=query,
            fields="nextPageToken, files(id, name, mimeType, modifiedTime)",
            pageToken=page_token,
        ).execute()

        for f in response.get("files", []):
            if f["mimeType"] == FOLDER_MIME:
                files.extend(list_files_in_folder(service, f["id"], _seen))
            elif f["mimeType"] == PDF_MIME or f["mimeType"] in XLSX_MIMES:
                files.append(f)

        page_token = response.get("nextPageToken")
        if not page_token:
            break

    return files


def download_file_bytes(service, file_id, mime_type):
    """Download a file's raw bytes. Handles native Google Sheets via export."""
    if mime_type == "application/vnd.google-apps.spreadsheet":
        request = service.files().export_media(
            fileId=file_id,
            mimeType="application/vnd.openxmlformats-officedocument.spreadsheetsml.sheet",
        )
    else:
        request = service.files().get_media(fileId=file_id)

    buf = io.BytesIO()
    downloader = MediaIoBaseDownload(buf, request)
    done = False
    while not done:
        _, done = downloader.next_chunk()
    buf.seek(0)
    return buf.read()


def extract_folder_id(folder_link_or_id: str) -> str:
    """Accepts either a raw folder ID or a full Drive folder URL."""
    if "/folders/" in folder_link_or_id:
        part = folder_link_or_id.split("/folders/")[1]
        return part.split("?")[0].split("/")[0]
    return folder_link_or_id.strip()
