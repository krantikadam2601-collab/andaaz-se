# Andaaz Se — Context Beyond Words

**Andaaz Se** is a multimodal AI-powered transcription system that analyzes spoken audio and video context together. It preserves exact spoken words untouched while generating a separate, timestamped, context-enriched interpretation backed by visual evidence, confidence scores, and explicit uncertainty.

### Example
- **Spoken words (preserved verbatim):** `"Add a little more."`
- **Visible action (from video frames):** A person spoons sugar from a jar into a mixing bowl.
- **Context-enriched interpretation:** `"Add a little more sugar to the bowl."` *(confidence: 0.89, citing frame timestamp & observed action)*

---

## Key Principles

- **Verbatim Integrity:** The original speech transcript is never rewritten or altered.
- **Evidence-Grounded Context:** Enriched interpretations cite timestamped visual evidence (objects, gestures, actions).
- **No Hallucinated Context:** When visual evidence is unclear or absent, uncertainty is explicitly reported instead of guessing.
- **Local-First Mock Adapters:** All AWS services (`S3`, `DynamoDB`, `Amazon Transcribe`, `Amazon Bedrock`) have local/mock adapters so the MVP runs without AWS credentials.

---

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | React, Vite, TypeScript, Tailwind CSS |
| Backend API | Python, FastAPI |
| Video & Audio | FFmpeg, OpenCV |
| Speech Transcription | Amazon Transcribe (+ local mock adapter) |
| Multimodal Reasoning | Amazon Bedrock (+ local mock adapter) |
| Storage & Database | Amazon S3, Amazon DynamoDB (+ local mock adapters) |
| Deployment | AWS Amplify (Frontend) |

---

## Repository Structure

```text
andaaz-se/
├── frontend/          # React + Vite + TypeScript + Tailwind UI
├── backend/           # FastAPI app, FFmpeg/OpenCV, AI pipeline, AWS/mock adapters
├── DEVELOPMENT.md     # Detailed architecture, API contracts & 4-developer guide
└── README.md
```

See [DEVELOPMENT.md](./DEVELOPMENT.md) for the complete module layout, API contracts, and team branch responsibilities.

---

## Quickstart (Local MVP with Mock Adapters)

### Prerequisites
- **Python 3.11+**
- **Node.js 20+**
- **FFmpeg** available in your system `PATH`

### 1. Backend
```bash
cd backend
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS/Linux:        source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### 2. Frontend
```bash
cd frontend
npm install
npm run dev
```

### 3. Configuration
Copy `.env.example` to `.env` (once scaffolded) to customize adapter modes (`local`/`mock` by default, or `aws`/`s3`/`dynamodb` when AWS credentials are configured via standard AWS SDK environment/IAM chains).
