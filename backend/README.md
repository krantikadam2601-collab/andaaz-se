# Andaaz Se — Backend Foundation

FastAPI backend foundation for **Andaaz Se — Context Beyond Words**. Runs completely locally using filesystem storage and deterministic placeholder responses—no AWS credentials required.

## Folder Structure

```text
backend/
├── app/
│   ├── main.py                  # FastAPI entrypoint & CORS setup
│   ├── core/config.py           # Environment-driven Pydantic settings
│   ├── models/                  # Pydantic request/response schemas
│   │   ├── common.py
│   │   ├── video.py
│   │   └── transcript.py
│   ├── api/                     # Modular route definitions
│   │   ├── dependencies.py
│   │   ├── health.py
│   │   ├── videos.py
│   │   └── router.py
│   ├── services/                # Local & optional S3/DynamoDB storage, state & orchestration
│   │   ├── storage_service.py
│   │   ├── state_service.py
│   │   └── processing_service.py
│   ├── video/                   # Local FFmpeg audio & OpenCV frame pipeline
│   │   ├── audio_extractor.py
│   │   ├── frame_sampler.py
│   │   ├── pipeline.py
│   │   └── exceptions.py
│   └── ai/                      # Reconciled AI pipeline (Transcribe, Vision, Alignment, Interpretation)
│       ├── configuration.py
│       ├── schemas.py
│       ├── transcription_adapter.py
│       ├── vision_adapter.py
│       ├── alignment.py
│       ├── interpretation.py
│       ├── pipeline.py
│       ├── factory.py
│       └── exceptions.py
├── tests/
│   ├── conftest.py
│   ├── test_endpoints.py
│   ├── test_video_processing.py
│   ├── test_ai_pipeline.py
│   └── test_storage_adapters.py
├── .env.example
├── .gitignore
├── pyproject.toml
└── requirements.txt
```

## Endpoints

- `GET /health` — Service health and active adapter modes (`local`/`mock` vs AWS)
- `POST /upload` — Multipart video upload with extension, MIME type, and size validation
- `POST /process/{video_id}` — Schedules background (or optional `?background=false` synchronous) FFmpeg audio extraction, OpenCV frame sampling into `data/processed/{video_id}/`, speech transcription, visual analysis, temporal/semantic alignment, and context-enriched interpretation
- `GET /status/{video_id}` — Returns current job status, extracted video metadata, sampled frame info, and errors
- `GET /transcript/{video_id}` — Returns verbatim `spoken_transcript` and separate `enriched_interpretations`

## Running on Windows (PowerShell)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Interactive API docs will be available at:
- Swagger UI: `http://127.0.0.1:8000/docs`
- ReDoc: `http://127.0.0.1:8000/redoc`

## Running Tests

```powershell
cd backend
pytest -v
```
