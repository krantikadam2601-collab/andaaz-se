from io import BytesIO
from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.main import create_app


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


def test_upload_background_process_status_and_transcript_flow(
    client: TestClient,
    test_settings: Settings,
    sample_video_path: Path,
) -> None:
    video_bytes = sample_video_path.read_bytes()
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

    # Background processing returns 202 queued immediately; TestClient executes the task
    process_res = client.post(f"/process/{video_id}?interval_seconds=1.0")
    assert process_res.status_code == 202
    process_data = process_res.json()
    assert process_data["video_id"] == video_id
    assert process_data["status"] == "queued"
    assert process_data["is_placeholder"] is True

    # Status check verifies background pipeline completed and stored metadata/frames
    status_res = client.get(f"/status/{video_id}")
    assert status_res.status_code == 200
    status_data = status_res.json()
    assert status_data["status"] == "completed"
    assert status_data["progress_stage"] == "completed"
    assert status_data["metadata"]["width"] == 320
    assert status_data["metadata"]["height"] == 240
    assert status_data["metadata"]["fps"] == 10.0
    assert status_data["metadata"]["has_audio"] is True
    assert [f["timestamp"] for f in status_data["sampled_frames"]] == [0.0, 1.0]

    output_dir = Path(status_data["output_dir"])
    assert (output_dir / "audio.wav").is_file()
    assert (output_dir / "metadata.json").is_file()
    assert (output_dir / "frames" / "frame_0000.jpg").is_file()
    assert (output_dir / "frames" / "frame_0001.jpg").is_file()

    # Transcript check (verbatim spoken segments preserved separately from enrichments)
    transcript_res = client.get(f"/transcript/{video_id}")
    assert transcript_res.status_code == 200
    transcript_data = transcript_res.json()
    assert transcript_data["is_placeholder"] is True
    assert transcript_data["pipeline_status"] == "completed"
    assert transcript_data["adapters"] == {
        "storage": "local",
        "repository": "local",
        "transcribe": "mock",
        "bedrock": "mock",
    }
    assert len(transcript_data["frame_analyses"]) == 2
    assert transcript_data["frame_analyses"][0]["objects"]
    assert transcript_data["frame_analyses"][0]["gestures"]
    assert transcript_data["frame_analyses"][0]["actions"]

    spoken_segments = transcript_data["spoken_transcript"]["segments"]
    enrichments = transcript_data["enriched_interpretations"]
    assert len(spoken_segments) == len(enrichments) == 2

    # Ensure original spoken text is never altered in enriched interpretations
    for seg, interp in zip(spoken_segments, enrichments, strict=True):
        assert interp["spoken_segment_id"] == seg["segment_id"]
        assert interp["original_text"] == seg["text"]

    # Verify visual evidence cites sampled frame IDs and preserves uncertainty
    assert enrichments[0]["context_added"] is True
    assert enrichments[0]["enriched_text"] == "Add a little more sugar to the mixture"
    assert enrichments[0]["visual_evidence"][0]["frame_id"] == "frame_0000"
    assert enrichments[1]["context_added"] is False
    assert enrichments[1]["enriched_text"] == spoken_segments[1]["text"]
    assert enrichments[1]["uncertainty"] is not None


def test_synchronous_process_mode_returns_completed_metadata(
    client: TestClient,
    sample_video_path: Path,
) -> None:
    upload_res = client.post(
        "/upload",
        files={"file": ("sync_demo.mp4", BytesIO(sample_video_path.read_bytes()), "video/mp4")},
    )
    assert upload_res.status_code == 201
    video_id = upload_res.json()["video_id"]

    process_res = client.post(f"/process/{video_id}?interval_seconds=1.0&background=false")
    assert process_res.status_code == 202
    data = process_res.json()
    assert data["status"] == "completed"
    assert data["frame_count_sampled"] == 2
    assert data["metadata"]["width"] == 320


def test_process_corrupt_video_updates_failed_status_in_background_and_sync(
    client: TestClient,
) -> None:
    corrupt_bytes = b"\x00\x00\x00\x18ftypmp42" + b"corrupt" * 16
    upload_res = client.post(
        "/upload",
        files={"file": ("broken.mp4", BytesIO(corrupt_bytes), "video/mp4")},
    )
    assert upload_res.status_code == 201
    video_id = upload_res.json()["video_id"]

    # Background mode queues (202) and updates job status to failed
    process_res = client.post(f"/process/{video_id}")
    assert process_res.status_code == 202

    status_res = client.get(f"/status/{video_id}")
    assert status_res.status_code == 200
    status_data = status_res.json()
    assert status_data["status"] == "failed"
    assert status_data["progress_stage"] == "video_processing_failed"
    assert status_data["error"] is not None

    # Synchronous mode surfaces 422 directly
    sync_res = client.post(f"/process/{video_id}?background=false")
    assert sync_res.status_code == 422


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
    oversized = b"x" * (5 * 1024 * 1024 + 10)  # > 5 MB test limit
    response = client.post(
        "/upload",
        files={"file": ("big.mp4", BytesIO(oversized), "video/mp4")},
    )
    assert response.status_code == 413


def test_unknown_video_id_returns_404(client: TestClient) -> None:
    assert client.post("/process/vid_missing").status_code == 404
    assert client.get("/status/vid_missing").status_code == 404
    assert client.get("/transcript/vid_missing").status_code == 404


def test_aws_transcribe_without_s3_bucket_returns_503_in_sync_and_marks_failed(
    tmp_path: Path,
    sample_video_path: Path,
) -> None:
    aws_settings = Settings(
        local_data_dir=tmp_path / "data",
        transcribe_backend="aws",
        s3_bucket_name="",
    )
    app = create_app(aws_settings)
    app.dependency_overrides[get_settings] = lambda: aws_settings

    with TestClient(app) as aws_client:
        upload_res = aws_client.post(
            "/upload",
            files={"file": ("demo.mp4", BytesIO(sample_video_path.read_bytes()), "video/mp4")},
        )
        assert upload_res.status_code == 201
        video_id = upload_res.json()["video_id"]

        process_res = aws_client.post(f"/process/{video_id}?background=false")
        assert process_res.status_code == 503

        status_res = aws_client.get(f"/status/{video_id}")
        assert status_res.status_code == 200
        assert status_res.json()["status"] == "failed"
        assert status_res.json()["progress_stage"] == "ai_configuration_error"
