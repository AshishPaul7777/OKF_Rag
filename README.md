# OKF Drive-to-RAG POC

Syncs Google Drive files written in Open Knowledge Format (OKF — markdown
with YAML frontmatter) into a Chroma vector index, and exposes a RAG chatbot
over that index via FastAPI.

## Project layout

```
.
├── app/
│   ├── config.py        # env-driven configuration
│   ├── db.py             # SQLite manifest + links + sync-state tables
│   ├── parser.py         # OKF frontmatter/body parsing, link extraction, chunking
│   ├── embeddings.py     # pluggable embedding providers
│   ├── indexer.py        # Chroma upsert / delete-before-reinsert
│   ├── drive_client.py   # Drive API v3 wrapper (service account, changes.list)
│   ├── llm.py            # Gemini API call for answer generation
│   └── rag.py            # retrieval + link expansion + answer assembly
├── sample_okf/           # sample OKF files for local end-to-end testing
├── data/                 # SQLite DB + Chroma persistence (gitignored)
├── sync.py               # incremental Drive sync entrypoint
├── main.py                # FastAPI app (/chat endpoint)
├── requirements.txt
└── .env.example
```

## 1. Google Cloud setup

1. Create (or pick) a GCP project.
2. Enable the **Google Drive API** for that project:
   `APIs & Services > Library > Google Drive API > Enable`.
3. Create a **service account**:
   `APIs & Services > Credentials > Create Credentials > Service Account`.
4. Create a **JSON key** for that service account and download it. Keep this
   file outside version control.
5. Note the service account's email address (looks like
   `okf-sync@your-project.iam.gserviceaccount.com`).

## 2. Share the Drive folder

1. In Google Drive, create (or pick) the folder that holds your OKF files.
2. Share that folder with the service account's email address, with at least
   **Viewer** access.
3. Copy the folder ID from its URL:
   `https://drive.google.com/drive/folders/<FOLDER_ID>`

## 3. Environment variables

Copy `.env.example` to `.env` and fill in:

- `GOOGLE_SERVICE_ACCOUNT_JSON` — absolute path to the downloaded service
  account key file.
- `DRIVE_FOLDER_ID` — the folder ID from step 2.
- `GEMINI_API_KEY` — API key for Gemini, used for both answer generation
  (`GEMINI_MODEL`) and embeddings (`GEMINI_EMBEDDING_MODEL`, free tier). Get
  one from [Google AI Studio](https://aistudio.google.com/apikey).
- Leave `EMBEDDING_PROVIDER=gemini` unless you want a local model with no API
  key (`sentence_transformers`) or an OpenAI-compatible endpoint
  (`openai_compatible`, then set `OPENAI_COMPATIBLE_API_KEY`).

## 4. Install dependencies

```bash
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## 5. Try it locally first (no Drive credentials needed)

Set `LOCAL_SAMPLE_MODE=true` in `.env`, then run:

```bash
python sync.py
```

This parses and indexes the files in `sample_okf/` directly, skipping Drive
entirely. You should see a summary like:

```
7 new, 0 changed, 0 skipped
```

Run it again and everything should show as `skipped` (nothing changed).
Edit any file in `sample_okf/` and re-run — it should show as `changed`, and
its old chunks will be deleted from Chroma before the new ones are inserted.

## 6. Run against real Drive

Set `LOCAL_SAMPLE_MODE=false` (or remove it) once your service account and
folder are set up, then:

```bash
python sync.py
```

- **First run**: no page token is stored yet, so it does a full listing of
  the folder, indexes everything, then stores a `startPageToken`.
- **Subsequent runs**: it calls `changes.list` starting from the stored
  token, so it only processes what actually changed — new files, edited
  files, and deletions (which remove the file's chunks from Chroma and mark
  it `deleted` in the manifest).

Re-run `sync.py` on a schedule (cron, Task Scheduler, etc.) to keep the index
up to date.

## 7. Run the chatbot

```bash
uvicorn main:app --reload
```

Then query it:

```bash
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"question": "How does the recommendation engine handle new users?"}'
```

Response shape:

```json
{
  "answer": "...",
  "sources": [
    {
      "title": "Cold Start Problem",
      "resource": "https://drive.google.com/file/d/.../view",
      "file_name": "cold-start-problem.md",
      "type": "Concept"
    }
  ]
}
```

`sources` traces every answer back to the original Drive file via its `resource`
frontmatter field, so answers are always auditable.

## How the "incremental, no reprocessing" guarantees work

- **Sync**: `sync.py` stores a Drive `startPageToken` in the `sync_state`
  SQLite table. Every run after the first calls `changes.list` from that
  token instead of re-listing the whole folder.
- **Dedup within a run**: each file's SHA-256 content hash is compared
  against the `manifest` table; unchanged files are skipped before any
  parsing, chunking, or embedding work happens.
- **No stale/duplicate chunks**: `app/indexer.py::delete_chunks_for_file`
  deletes every existing Chroma chunk for a `file_id` (via a metadata
  `where` filter) before any new chunks for that file are upserted — this
  runs unconditionally on every reprocess, including the very first index,
  so it's a no-op when nothing exists yet and a full replace when something
  does.
