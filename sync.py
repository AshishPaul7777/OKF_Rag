"""
Incremental Drive -> SQLite manifest -> Chroma sync.

Run repeatedly (e.g. via cron). Each run:
  1. Loads the stored startPageToken (or bootstraps one on first run).
  2. Fetches only what changed since that token via Drive's changes.list.
  3. For each changed/new file: downloads it, hashes the content, skips it
     if the hash matches what's already in the manifest, otherwise parses +
     re-indexes it (deleting old Chroma chunks first).
  4. Persists the new page token so the next run starts from here.

Set LOCAL_SAMPLE_MODE=true to run this against sample_okf/ instead of a real
Drive folder, for local testing without credentials.
"""
import hashlib
import sys
from pathlib import Path

from app import db
from app.config import DRIVE_FOLDER_ID, LOCAL_SAMPLE_DIR, LOCAL_SAMPLE_MODE
from app.indexer import index_file_chunks
from app.parser import OKFParseError, chunk_text, extract_markdown_links, parse_okf

SYNC_STATE_KEY = "drive_page_token"


def content_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def process_file(conn, file_id: str, name: str, modified_time: str, raw_text: str) -> str:
    """Parse, chunk, index, and update the manifest for one file.

    Returns "new", "changed", or "skipped".
    """
    existing = db.get_manifest_entry(conn, file_id)
    new_hash = content_hash(raw_text)

    if existing and existing["content_hash"] == new_hash and existing["status"] == "active":
        return "skipped"

    outcome = "changed" if existing else "new"

    try:
        doc = parse_okf(raw_text, source_name=name)
    except OKFParseError as e:
        print(f"  [SKIP] {name}: {e}", file=sys.stderr)
        return "skipped"

    for warning in doc.warnings:
        print(f"  [WARN] {warning}", file=sys.stderr)

    db.upsert_manifest_entry(conn, file_id, name, modified_time, new_hash, status="active")

    links = extract_markdown_links(doc.body)
    db.replace_links_for_file(conn, file_id, name, links)

    chunks = chunk_text(doc.body)
    index_file_chunks(file_id, name, chunks, doc.frontmatter)

    return outcome


def run_local_sample_sync():
    """Process every .md file in LOCAL_SAMPLE_DIR. Ignores Drive entirely."""
    sample_dir = Path(LOCAL_SAMPLE_DIR)
    if not sample_dir.exists():
        print(f"Local sample dir not found: {sample_dir}", file=sys.stderr)
        sys.exit(1)

    counts = {"new": 0, "changed": 0, "skipped": 0}

    with db.get_conn() as conn:
        for md_file in sorted(sample_dir.glob("*.md")):
            raw_text = md_file.read_text(encoding="utf-8")
            # stable synthetic file_id for local mode: path-based
            file_id = f"local::{md_file.name}"
            modified_time = str(md_file.stat().st_mtime)
            outcome = process_file(conn, file_id, md_file.name, modified_time, raw_text)
            counts[outcome] += 1
            print(f"  {outcome:8s} {md_file.name}")

    print(f"\n{counts['new']} new, {counts['changed']} changed, {counts['skipped']} skipped")


def run_drive_sync():
    from app.drive_client import (
        MARKDOWN_MIME_TYPES,
        download_file_content,
        get_drive_service,
        get_start_page_token,
        list_all_files_in_folder,
        list_changes,
    )

    if not DRIVE_FOLDER_ID:
        print("DRIVE_FOLDER_ID env var is not set", file=sys.stderr)
        sys.exit(1)

    service = get_drive_service()
    counts = {"new": 0, "changed": 0, "skipped": 0}

    with db.get_conn() as conn:
        stored_token = db.get_sync_state(conn, SYNC_STATE_KEY)

        if stored_token is None:
            print("No stored page token found — bootstrapping with a full listing.")
            files = list_all_files_in_folder(service, DRIVE_FOLDER_ID)
            for f in files:
                mime_type = f.get("mimeType", "")
                if mime_type not in MARKDOWN_MIME_TYPES and mime_type != "application/vnd.google-apps.document":
                    continue
                raw_text = download_file_content(service, f["id"], mime_type)
                outcome = process_file(conn, f["id"], f["name"], f["modifiedTime"], raw_text)
                counts[outcome] += 1
                print(f"  {outcome:8s} {f['name']}")

            new_token = get_start_page_token(service)
            db.set_sync_state(conn, SYNC_STATE_KEY, new_token)
        else:
            changes, new_token = list_changes(service, stored_token, DRIVE_FOLDER_ID)

            for change in changes:
                if change["removed"]:
                    db.mark_manifest_deleted(conn, change["file_id"])
                    from app.indexer import delete_chunks_for_file
                    delete_chunks_for_file(change["file_id"])
                    print(f"  removed  {change['file_id']}")
                    continue

                f = change["file"]
                mime_type = f.get("mimeType", "")
                if mime_type not in MARKDOWN_MIME_TYPES and mime_type != "application/vnd.google-apps.document":
                    continue
                raw_text = download_file_content(service, f["id"], mime_type)
                outcome = process_file(conn, f["id"], f["name"], f["modifiedTime"], raw_text)
                counts[outcome] += 1
                print(f"  {outcome:8s} {f['name']}")

            if new_token:
                db.set_sync_state(conn, SYNC_STATE_KEY, new_token)

    print(f"\n{counts['new']} new, {counts['changed']} changed, {counts['skipped']} skipped")


def main():
    db.init_db()
    if LOCAL_SAMPLE_MODE:
        print("Running in LOCAL_SAMPLE_MODE (reading from sample_okf/, no Drive calls).")
        run_local_sample_sync()
    else:
        run_drive_sync()


if __name__ == "__main__":
    main()
