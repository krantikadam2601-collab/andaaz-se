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
│   └── services/                # Storage, state & placeholder processing
│       ├── storage_service.py
│       ├── state_service.py
│       └── processing_service.py
├── tests/
│   ├── conftest.py
│   └── test_endpoints.py
├── .env.example
├── .gitignore
├── pyproject.toml
└── requirements.txt
```

## Endpoints

- `GET /health` — Service health and active adapter modes (`local`/`mock` vs AWS)
- `POST /upload` — Multipart video upload with extension, MIME type, and size validation
- `POST /process/{video_id}` — Triggers placeholder processing and stores mock transcript output
- `GET /status/{video_id}` — Returns current job status and timestamps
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
