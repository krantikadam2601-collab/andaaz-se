from io import BytesIO
from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import Settings


def test_health_endpoint(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["mode"] == "local-mock"
    assert payload["adapters"] == {
        "storage": "local",
        "repository": "local",
        "transcribe": "mock",
        "bedrock": "mock",
    }


def test_cors_headers_for_frontend_origin(client: TestClient) -> None:
    response = client.options(
        "/health",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "http://localhost:5173"


def test_upload_process_status_and_transcript_flow(
    client: TestClient,
    test_settings: Settings,
) -> None:
    video_bytes = b"\x00\x00\x00\x18ftypmp42" + b"0" * 1024
    upload_res = client.post(
        "/upload",
        files={"file": ("kitchen_demo.mp4", BytesIO(video_bytes), "video/mp4")},
        data={"title": "Kitchen Demo", "language_code": "en-US"},
    )
    assert upload_res.status_code == 201
    upload_data = upload_res.json()
    video_id = upload_data["video_id"]
    assert video_id.startswith("vid_")
    assert upload_data["status"] == "uploaded"
    assert upload_data["title"] == "Kitchen Demo"
    assert upload_data["size_bytes"] == len(video_bytes)

    saved_file = Path(test_settings.uploads_dir) / video_id / "kitchen_demo.mp4"
    assert saved_file.exists()
    assert saved_file.read_bytes() == video_bytes

    # Transcript before processing returns 409 Conflict
    premature_res = client.get(f"/transcript/{video_id}")
    assert premature_res.status_code == 409

    # Process video (placeholder)
    process_res = client.post(f"/process/{video_id}")
    assert process_res.status_code == 202
    process_data = process_res.json()
    assert process_data["video_id"] == video_id
    assert process_data["status"] == "completed"
    assert process_data["is_placeholder"] is True

    # Status check
    status_res = client.get(f"/status/{video_id}")
    assert status_res.status_code == 200
    status_data = status_res.json()
    assert status_data["status"] == "completed"
    assert status_data["progress_stage"] == "placeholder_completed"

    # Transcript check (verbatim spoken segments preserved separately from enrichments)
    transcript_res = client.get(f"/transcript/{video_id}")
    assert transcript_res.status_code == 200
    transcript_data = transcript_res.json()
    assert transcript_data["is_placeholder"] is True

    spoken_segments = transcript_data["spoken_transcript"]["segments"]
    enrichments = transcript_data["enriched_interpretations"]
    assert len(spoken_segments) == len(enrichments) == 2

    # Ensure original spoken text is never altered in enriched interpretations
    for seg, interp in zip(spoken_segments, enrichments, strict=True):
        assert interp["spoken_segment_id"] == seg["segment_id"]
        assert interp["original_text"] == seg["text"]
        assert 0.0 <= interp["confidence"] <= 1.0

    # Verify visual evidence and uncertainty semantics
    assert enrichments[0]["context_added"] is True
    assert len(enrichments[0]["visual_evidence"]) >= 1
    assert enrichments[1]["context_added"] is False
    assert enrichments[1]["uncertainty"] is not None


def test_upload_validation_rejects_invalid_extension(client: TestClient) -> None:
    response = client.post(
        "/upload",
        files={"file": ("notes.txt", BytesIO(b"hello"), "text/plain")},
    )
    assert response.status_code == 400
    assert "Unsupported video extension" in response.json()["detail"]


def test_upload_validation_rejects_non_video_mime_type(client: TestClient) -> None:
    response = client.post(
        "/upload",
        files={"file": ("fake.mp4", BytesIO(b"not a video"), "text/plain")},
    )
    assert response.status_code == 415
    assert "Unsupported content type" in response.json()["detail"]


def test_upload_validation_rejects_empty_file(client: TestClient) -> None:
    response = client.post(
        "/upload",
        files={"file": ("empty.mp4", BytesIO(b""), "video/mp4")},
    )
    assert response.status_code == 400
    assert "empty" in response.json()["detail"].lower()


def test_upload_validation_rejects_oversized_file(client: TestClient) -> None:
    oversized = b"x" * (1024 * 1024 + 10)  # > 1 MB test limit
    response = client.post(
        "/upload",
        files={"file": ("big.mp4", BytesIO(oversized), "video/mp4")},
    )
    assert response.status_code == 413


def test_unknown_video_id_returns_404(client: TestClient) -> None:
    assert client.post("/process/vid_missing").status_code == 404
    assert client.get("/status/vid_missing").status_code == 404
    assert client.get("/transcript/vid_missing").status_code == 404
