#!/usr/bin/env python3
"""Download a changed investment workbook from the configured private Drive folder."""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import sys
import zipfile
from datetime import datetime
from pathlib import Path


EXCEL_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
FOLDER_MIME = "application/vnd.google-apps.folder"
MAX_DOWNLOAD_BYTES = 10 * 1024 * 1024
MAX_UNCOMPRESSED_BYTES = 100 * 1024 * 1024
MAX_ARCHIVE_MEMBERS = 2000
SOURCE_HASH = re.compile(r'"sourceSha256"\s*:\s*"([0-9a-f]{64})"')
FOLDER_ID = re.compile(r"^[A-Za-z0-9_-]+$")


def modified_at(item: dict) -> datetime:
    return datetime.fromisoformat(item["modifiedTime"].replace("Z", "+00:00"))


def select_workbook(items: list[dict]) -> dict:
    candidates = [
        item for item in items
        if item.get("mimeType") == EXCEL_MIME
        and re.fullmatch(r"投資試算表.*\.xlsx", item.get("name", ""), re.IGNORECASE)
    ]
    if not candidates:
        raise ValueError("No matching investment .xlsx file in the specified folder")
    candidates.sort(key=modified_at, reverse=True)
    if len(candidates) > 1 and modified_at(candidates[0]) == modified_at(candidates[1]):
        raise ValueError("Multiple investment workbooks share the latest modification time")
    return candidates[0]


def imported_sha256(core_path: Path) -> str | None:
    match = SOURCE_HASH.search(core_path.read_text(encoding="utf-8"))
    return match.group(1) if match else None


def validate_xlsx(contents: bytes) -> None:
    if not contents or len(contents) > MAX_DOWNLOAD_BYTES:
        raise ValueError("Workbook exceeds the permitted download size")
    with zipfile.ZipFile(io.BytesIO(contents)) as archive:
        members = archive.infolist()
        if len(members) > MAX_ARCHIVE_MEMBERS:
            raise ValueError("Workbook archive has too many members")
        if sum(member.file_size for member in members) > MAX_UNCOMPRESSED_BYTES:
            raise ValueError("Workbook archive expands beyond the permitted size")
        if "[Content_Types].xml" not in archive.namelist():
            raise ValueError("File is not an Excel workbook")


def list_folder_files(service, folder_id: str) -> list[dict]:
    folder = service.files().get(fileId=folder_id, fields="id,mimeType").execute()
    if folder.get("mimeType") != FOLDER_MIME:
        raise ValueError("Configured Drive ID is not a folder")
    items = []
    page_token = None
    while True:
        result = service.files().list(
            q=f"'{folder_id}' in parents and trashed = false",
            fields="nextPageToken,files(id,name,mimeType,modifiedTime,size)",
            orderBy="modifiedTime desc",
            pageSize=100,
            pageToken=page_token,
        ).execute()
        items.extend(result.get("files", []))
        page_token = result.get("nextPageToken")
        if not page_token:
            return items


def download_workbook(service, item: dict) -> bytes:
    from googleapiclient.http import MediaIoBaseDownload

    size = int(item.get("size") or 0)
    if not 0 < size <= MAX_DOWNLOAD_BYTES:
        raise ValueError("Workbook file size is missing or exceeds 10 MB")
    stream = io.BytesIO()
    downloader = MediaIoBaseDownload(stream, service.files().get_media(fileId=item["id"]))
    complete = False
    while not complete:
        _, complete = downloader.next_chunk()
        if stream.tell() > MAX_DOWNLOAD_BYTES:
            raise ValueError("Workbook download exceeds 10 MB")
    contents = stream.getvalue()
    validate_xlsx(contents)
    return contents


def write_github_output(changed: bool) -> None:
    output_path = os.environ.get("GITHUB_OUTPUT")
    if output_path:
        with open(output_path, "a", encoding="utf-8") as output:
            output.write(f"changed={'true' if changed else 'false'}\n")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--metadata-output", type=Path, required=True)
    parser.add_argument("--core", type=Path, default=Path(__file__).resolve().parents[1] / "shared/core.js")
    args = parser.parse_args()

    folder_id = os.environ.get("DRIVE_FOLDER_ID", "").strip()
    credentials_json = os.environ.get("GOOGLE_DRIVE_SERVICE_ACCOUNT_JSON", "")
    if not FOLDER_ID.fullmatch(folder_id) or not credentials_json:
        raise ValueError("Drive folder ID or service account credentials are not configured")

    from google.oauth2 import service_account
    from googleapiclient.discovery import build

    credentials = service_account.Credentials.from_service_account_info(
        json.loads(credentials_json),
        scopes=["https://www.googleapis.com/auth/drive.readonly"],
    )
    service = build("drive", "v3", credentials=credentials, cache_discovery=False)
    selected = select_workbook(list_folder_files(service, folder_id))
    contents = download_workbook(service, selected)
    checksum = hashlib.sha256(contents).hexdigest()
    changed = checksum != imported_sha256(args.core)
    if changed:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_bytes(contents)
        args.metadata_output.parent.mkdir(parents=True, exist_ok=True)
        args.metadata_output.write_text(json.dumps({
            "name": selected["name"],
            "modifiedTime": selected["modifiedTime"],
            "sha256": checksum,
        }, ensure_ascii=False), encoding="utf-8")
    write_github_output(changed)
    print("Changed investment workbook found" if changed else "Investment workbook is unchanged")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        print(f"Drive workbook check failed ({type(error).__name__}); verify folder access and file format.", file=sys.stderr)
        raise SystemExit(1)
