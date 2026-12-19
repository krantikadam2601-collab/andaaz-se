# DEVELOPMENT.md — Andaaz Se: Context Beyond Words

## 1. System Overview

**Andaaz Se** is a multimodal AI transcription system that processes video and audio together. It enforces a strict separation between:

1. **Exact Spoken Transcript** (verbatim speech from Amazon Transcribe — never modified or rewritten).
2. **Context-Enriched Interpretation** (generated separately by Amazon Bedrock using timestamp-aligned video keyframes, citing visual evidence, confidence scores, and explicit uncertainty).

If visual evidence is ambiguous or absent, the system **must not invent context**; instead, it preserves the literal meaning and records the uncertainty.

---

## 2. High-Level Architecture

```text
+---------------------------+        REST / JSON         +-----------------------------------+
|  Frontend (AWS Amplify)   | <------------------------> |     Backend API (FastAPI)         |
|  React + Vite + TS + TW   |   POST /api/v1/jobs        |  app/api/                         |
|                           |   GET  /api/v1/jobs/{id}   |  (Validation, BackgroundTasks)    |
+---------------------------+                            +-----------------+-----------------+
                                                                           |
                    +------------------------------------------------------+-----------------------------------+
                    |                                                      |                                   |
                    v                                                      v                                   v
      +---------------------------+                          +---------------------------+       +---------------------------+
      |   Video & Audio Module    |                          |     AI Pipeline Module    |       |   Storage & Persistence   |
      |   app/video/              |                          |     app/ai/               |       |   app/storage/            |
      |  - FFmpeg audio extract   |                          |  - Transcribe (AWS/Mock)  |       |  - S3 (AWS/Local FS Mock) |
      |  - OpenCV keyframe sample |                          |  - Timestamp alignment    |       |  - DynamoDB (AWS/Local)   |
      +---------------------------+                          |  - Bedrock (AWS/Mock)     |       +---------------------------+
                                                             +---------------------------+
```

### Processing Flow (MVP)
1. **Upload**: Frontend uploads a video file via `POST /api/v1/jobs`.
2. **Persist & Enqueue**: Backend stores the raw video in `ObjectStorage` (S3 or local filesystem), creates a `queued` job record in `JobRepository` (DynamoDB or local JSON/memory store), and schedules a FastAPI `BackgroundTask`. Returns `202 Accepted` with `job_id`.
3. **Media Extraction (`app/video/`)**:
   - FFmpeg extracts mono 16kHz WAV audio + video metadata (duration, fps, resolution).
   - OpenCV samples timestamped keyframes (fixed interval + scene-change detection).
   - Extracted audio and keyframes are uploaded to `ObjectStorage`.
4. **Speech Transcription (`app/ai/`)**:
   - `Transcriber` (Amazon Transcribe or mock adapter) returns verbatim `SpokenSegment[]` with timestamps and speaker/word confidence.
   - Spoken segments are saved untouched.
5. **Multimodal Alignment & Reasoning (`app/ai/`)**:
   - `FrameAligner` pairs each `SpokenSegment` with keyframes inside `[start_time - window, end_time + window]`.
   - `MultimodalReasoner` (Amazon Bedrock or mock adapter) produces `EnrichedInterpretation[]` containing `enriched_text`, `visual_evidence[]`, `confidence`, and `uncertainty`.
6. **Delivery**: Frontend polls `GET /api/v1/jobs/{job_id}` until `status === "completed"` and renders the video player alongside synchronized spoken vs. enriched panels.

---

## 3. Repository & Folder Structure

```text
andaaz-se/
├── README.md                          # Project overview and quickstart
├── DEVELOPMENT.md                     # Architecture, API contracts, setup & team guide
├── .env.example                       # Environment template (no secrets)
├── .gitignore                         # Python, Node, and local media ignores
├── amplify.yml                        # AWS Amplify frontend build configuration
│
├── frontend/                          # [feature/frontend] React + Vite + TS + Tailwind
│   ├── package.json
│   ├── tsconfig.json
│   ├── vite.config.ts
│   ├── tailwind.config.ts
│   ├── index.html
│   └── src/
│       ├── main.tsx
│       ├── App.tsx
│       ├── types/api.ts               # TypeScript contracts mirroring backend schemas
│       ├── api/client.ts              # Typed HTTP client for /api/v1
│       ├── pages/HomePage.tsx
│       └── components/
│           ├── VideoUpload.tsx
│           ├── VideoPlayer.tsx        # Playback synced with segment timestamps
│           ├── TranscriptPanel.tsx    # Side-by-side exact vs. enriched view
│           ├── EvidenceBadge.tsx      # Visual cues, confidence & uncertainty display
│           └── JobStatusBar.tsx       # Polling & stage progress indicator
│
└── backend/                           # FastAPI + modular Python packages
    ├── requirements.txt
    ├── pyproject.toml
    ├── app/
    │   ├── main.py                    # FastAPI app, CORS, router mounting
    │   ├── config.py                  # Pydantic settings & backend adapter flags
    │   ├── schemas/                   # Shared contracts (source of truth)
    │   │   ├── __init__.py
    │   │   ├── common.py              # JobStatus, VisualEvidence, KeyframeRef
    │   │   ├── jobs.py                # CreateJobResponse, JobSummary, JobDetailResponse
    │   │   ├── transcript.py          # SpokenSegment, EnrichedInterpretation
    │   │   └── pipeline.py            # ExtractedAudioResult, AlignedSegmentWindow
    │   ├── api/                       # [feature/backend-video] HTTP endpoints
    │   │   ├── __init__.py
    │   │   ├── health.py
    │   │   └── jobs.py
    │   ├── video/                     # [feature/backend-video] FFmpeg + OpenCV
    │   │   ├── __init__.py
    │   │   ├── audio_extractor.py
    │   │   └── frame_sampler.py
    │   ├── ai/                        # [feature/ai-pipeline] Transcribe + Bedrock
    │   │   ├── __init__.py
    │   │   ├── interfaces.py          # Transcriber, MultimodalReasoner protocols
    │   │   ├── transcribe_aws.py
    │   │   ├── transcribe_mock.py
    │   │   ├── bedrock_aws.py
    │   │   ├── bedrock_mock.py
    │   │   ├── aligner.py
    │   │   └── orchestrator.py
    │   └── storage/                   # [feature/aws-integration] S3 + DynamoDB + mocks
    │       ├── __init__.py
    │       ├── interfaces.py          # ObjectStorage, JobRepository protocols
    │       ├── s3_storage.py
    │       ├── local_storage.py
    │       ├── dynamo_repo.py
    │       ├── memory_repo.py
    │       └── factory.py
    └── tests/
        ├── conftest.py
        ├── test_api_jobs.py
        ├── test_video_processing.py
        ├── test_ai_pipeline.py
        └── test_storage_adapters.py
```

---

## 4. Module Responsibilities & 4-Developer Branch Ownership

The repository is organized around four feature branches so four developers can work in parallel with minimal merge conflicts. **`backend/app/schemas/`** and the **`interfaces.py`** files act as the shared contracts.

| Developer / Branch | Owned Paths | Responsibilities |
|---|---|---|
| **Dev 1 — `feature/frontend`** | `frontend/`, `amplify.yml` | Video upload UI, job polling status bar, synchronized HTML5 video player, side-by-side exact transcript vs. enriched interpretation view, visual evidence/confidence/uncertainty UI, Amplify deployment config. |
| **Dev 2 — `feature/backend-video`** | `backend/app/main.py`, `backend/app/api/`, `backend/app/video/` | FastAPI endpoints, multipart upload validation, background task lifecycle, FFmpeg audio/metadata extraction, OpenCV keyframe sampling, local media serving route. |
| **Dev 3 — `feature/ai-pipeline`** | `backend/app/ai/` | `Transcriber` & `MultimodalReasoner` protocols, Amazon Transcribe adapter, Amazon Bedrock multimodal prompt & parser (strict anti-hallucination rules), timestamp frame aligner, deterministic local mock adapters. |
| **Dev 4 — `feature/aws-integration`** | `backend/app/config.py`, `backend/app/storage/`, `.env.example` | `ObjectStorage` (S3 + local FS mock) and `JobRepository` (DynamoDB + local JSON/memory mock), adapter factory via env flags, presigned URL generation, IAM/AWS resource documentation. |

### Shared Contract Rules
- Changes to `backend/app/schemas/` or `interfaces.py` require quick review from affected teammates and matching updates to `frontend/src/types/api.ts`.
- Never put credentials or AWS account IDs in code or `.env.example`.
- All AWS adapters must have a working mock counterpart selected cleanly via environment variables.

---

## 5. API & Inter-Module Contracts

### 5.1 Frontend <-> Backend REST API (`/api/v1`)

#### `GET /api/v1/health`
Returns service health and active adapter modes (AWS vs. mock).
```json
{
  "status": "ok",
  "adapters": {
    "storage": "local",
    "repository": "local",
    "transcribe": "mock",
    "bedrock": "mock"
  }
}
```

#### `POST /api/v1/jobs`
- **Request**: `multipart/form-data`
  - `file` (required): Video file (`.mp4`, `.mov`, `.webm`)
  - `title` (optional `string`): Display title
  - `language_code` (optional `string`, default `"en-US"`)
- **Response (`202 Accepted`)**:
```json
{
  "job_id": "job_9f4c2b1a",
  "title": "Kitchen demo",
  "status": "queued",
  "created_at": "2026-12-18T16:40:00Z"
}
```

#### `GET /api/v1/jobs`
Lists recent jobs (most recent first).
```json
{
  "items": [
    {
      "job_id": "job_9f4c2b1a",
      "title": "Kitchen demo",
      "status": "completed",
      "duration_seconds": 18.4,
      "created_at": "2026-12-18T16:40:00Z"
    }
  ]
}
```

#### `GET /api/v1/jobs/{job_id}`
Returns complete job status, media metadata, verbatim transcript, and context-enriched interpretations.
```json
{
  "job_id": "job_9f4c2b1a",
  "title": "Kitchen demo",
  "status": "completed",
  "progress_stage": "done",
  "error": null,
  "created_at": "2026-12-18T16:40:00Z",
  "updated_at": "2026-12-18T16:40:19Z",
  "media": {
    "video_url": "/api/v1/media/job_9f4c2b1a/source.mp4",
    "audio_url": "/api/v1/media/job_9f4c2b1a/audio.wav",
    "duration_seconds": 18.4,
    "fps": 30.0,
    "width": 1280,
    "height": 720,
    "keyframes": [
      {
        "frame_id": "frame_0003",
        "timestamp": 6.2,
        "image_url": "/api/v1/media/job_9f4c2b1a/frames/frame_0003.jpg",
        "trigger_reason": "interval"
      }
    ]
  },
  "spoken_transcript": {
    "language_code": "en-US",
    "full_text": "Add a little more.",
    "segments": [
      {
        "segment_id": "seg_001",
        "start_time": 5.8,
        "end_time": 7.4,
        "text": "Add a little more.",
        "speaker_label": "spk_0",
        "confidence": 0.96
      }
    ]
  },
  "enriched_interpretations": [
    {
      "interpretation_id": "interp_001",
      "spoken_segment_id": "seg_001",
      "start_time": 5.8,
      "end_time": 7.4,
      "original_text": "Add a little more.",
      "enriched_text": "Add a little more sugar to the bowl.",
      "context_added": true,
      "visual_evidence": [
        {
          "timestamp": 6.2,
          "frame_id": "frame_0003",
          "image_url": "/api/v1/media/job_9f4c2b1a/frames/frame_0003.jpg",
          "category": "action",
          "observation": "Person spooning white granular sugar from a jar into a mixing bowl."
        }
      ],
      "confidence": 0.89,
      "uncertainty": null
    }
  ]
}
```

#### Job Status Lifecycle
`queued` -> `processing_media` -> `transcribing` -> `reasoning` -> `completed` (or `failed`)

---

### 5.2 Backend <-> Video Processing (`app/video/`)

- `extract_audio_and_metadata(video_path: Path, output_dir: Path) -> ExtractedAudioResult`
  - Extracts 16kHz mono `.wav` via FFmpeg and returns `audio_path`, `duration_seconds`, `fps`, `width`, `height`.
- `sample_keyframes(video_path: Path, output_dir: Path, interval_seconds: float = 2.0, scene_threshold: float = 0.35) -> list[ExtractedKeyframe]`
  - Samples `.jpg` frames via OpenCV with timestamps and `trigger_reason` (`"interval"` or `"scene_change"`).

---

### 5.3 Backend <-> AI Pipeline (`app/ai/`)

- `Transcriber.transcribe(audio_uri: str, language_code: str) -> SpokenTranscript`
  - Implementations: `AWSTranscribeAdapter`, `MockTranscribeAdapter`.
- `FrameAligner.align(segments: list[SpokenSegment], keyframes: list[KeyframeRef], window_seconds: float = 2.0) -> list[AlignedSegmentWindow]`
  - Pairs each spoken segment with nearby keyframes without altering `SpokenSegment.text`.
- `MultimodalReasoner.enrich(windows: list[AlignedSegmentWindow]) -> list[EnrichedInterpretation]`
  - Implementations: `BedrockMultimodalAdapter`, `MockBedrockAdapter`.
  - Must preserve `original_text` verbatim, cite `visual_evidence`, include `confidence` (`0.0..1.0`), and populate `uncertainty` whenever visual cues are missing or ambiguous.

---

### 5.4 Backend <-> Storage (`app/storage/`)

- `ObjectStorage` (`S3ObjectStorage` / `LocalObjectStorage`):
  - `upload_file(local_path: Path, key: str, content_type: str) -> str`
  - `download_file(key: str, dest_path: Path) -> Path`
  - `get_access_url(key: str, expires_in: int = 3600) -> str`
- `JobRepository` (`DynamoJobRepository` / `LocalJobRepository`):
  - `create_job(job: JobDetailResponse) -> None`
  - `update_status(job_id: str, status: JobStatus, progress_stage: str | None = None, error: str | None = None) -> None`
  - `save_result(job: JobDetailResponse) -> None`
  - `get_job(job_id: str) -> JobDetailResponse | None`
  - `list_jobs(limit: int = 20) -> list[JobSummary]`

---

## 6. Environment Configuration

Copy `.env.example` to `.env` for local development. Default values should run completely offline using mock adapters:

```ini
# Adapter selection: mock/local by default for zero-credential local MVP
STORAGE_BACKEND=local          # local | s3
REPO_BACKEND=local             # local | dynamodb
TRANSCRIBE_BACKEND=mock        # mock | aws
BEDROCK_BACKEND=mock           # mock | aws

# Local development paths
LOCAL_DATA_DIR=./data
MAX_UPLOAD_MB=100

# AWS configuration (only required when using aws/s3/dynamodb backends)
AWS_REGION=us-east-1
S3_BUCKET_NAME=
DYNAMODB_TABLE_NAME=
BEDROCK_MODEL_ID=anthropic.claude-3-5-sonnet-20241022-v2:0
```

> **Security Rule**: Never commit `.env` or hardcode `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY`. In AWS environments, rely on IAM roles or standard AWS CLI/SDK credential resolution.

---

## 7. Local Setup & Verification

### Prerequisites
- Python 3.11+
- Node.js 20+ and npm
- FFmpeg installed and available on `PATH`

### Backend Setup
```bash
cd backend
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS/Linux:        source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### Frontend Setup
```bash
cd frontend
npm install
npm run dev
```

### Running Tests
```bash
cd backend
pytest
```

---

## 8. Git Workflow for Parallel Teams

1. Branch off `main` using your designated feature branch:
   - `feature/frontend`
   - `feature/backend-video`
   - `feature/ai-pipeline`
   - `feature/aws-integration`
2. Keep pull requests focused on your owned module paths.
3. Rebase or merge `main` regularly to pick up shared schema updates.
4. Never commit `.env`, `node_modules/`, `.venv/`, or local uploaded media files.
