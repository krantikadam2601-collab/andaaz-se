from io import BytesIO
import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.ai.configuration import PipelineConfig
from app.ai.exceptions import VisionAnalysisError
from app.ai.interpretation import BedrockInterpreter
from app.ai.pipeline import AndaazSePipeline
from app.ai.schemas import TranscriptSegment
from app.ai.vision_adapter import BedrockVisionAdapter
from app.api.dependencies import get_ai_pipeline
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


def test_upload_background_process_status_and_honest_mock_transcript_flow(
    client: TestClient,
    test_settings: Settings,
    sample_video_path: Path,
) -> None:
    video_bytes = sample_video_path.read_bytes()
    upload_res = client.post(
        "/upload",
        files={"file": ("french_toast.mp4", BytesIO(video_bytes), "video/mp4")},
        data={"title": "French Toast Demo", "language_code": "hi-IN"},
    )
    assert upload_res.status_code == 201
    upload_data = upload_res.json()
    video_id = upload_data["video_id"]
    assert video_id.startswith("vid_")
    assert upload_data["status"] == "uploaded"
    assert upload_data["title"] == "French Toast Demo"
    assert upload_data["language_code"] == "hi-IN"
    assert upload_data["size_bytes"] == len(video_bytes)

    saved_file = Path(test_settings.uploads_dir) / video_id / "french_toast.mp4"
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
    assert status_data["is_placeholder"] is True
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

    # Mock output must honestly label itself and never fabricate sugar/batter observations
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
    assert "[MOCK TRANSCRIPT]" in transcript_data["spoken_transcript"]["full_text"]
    assert "hi-IN" in transcript_data["spoken_transcript"]["full_text"]
    assert len(transcript_data["frame_analyses"]) == 2
    for fa in transcript_data["frame_analyses"]:
        assert fa["objects"] == []
        assert fa["gestures"] == []
        assert fa["actions"] == []
        assert "[MOCK VISION]" in fa["scene_summary"]

    spoken_segments = transcript_data["spoken_transcript"]["segments"]
    enrichments = transcript_data["enriched_interpretations"]
    assert len(spoken_segments) == len(enrichments) == 1
    assert enrichments[0]["original_text"] == spoken_segments[0]["text"]
    assert enrichments[0]["enriched_text"] == spoken_segments[0]["text"]
    assert enrichments[0]["context_added"] is False
    assert enrichments[0]["confidence"] is None
    assert enrichments[0]["uncertainty"] is not None


def test_explicit_aws_mode_endpoint_reports_non_placeholder_with_mocked_clients(
    tmp_path: Path,
    sample_video_path: Path,
) -> None:
    aws_settings = Settings(
        local_data_dir=tmp_path / "data",
        ai_mode="aws",
        s3_bucket_name="andaaz-test-bucket",
        bedrock_model_id="amazon.nova-lite-v1:0",
        frame_sample_interval_seconds=1.0,
    )

    class FakeTranscribe:
        provider_name = "amazon_transcribe"

        def transcribe(self, audio_path, *, video_id, language_code=None, duration_seconds=None):
            assert audio_path is not None and Path(audio_path).is_file()
            assert language_code == "en-IN"
            return [
                TranscriptSegment(
                    timestamp_start=0.0,
                    timestamp_end=1.8,
                    text="Flip it gently.",
                    confidence=0.95,
                    speaker_label="spk_0",
                    is_mock=False,
                )
            ]

    class FakeBedrock:
        def converse(self, **kwargs) -> dict:
            user_content = kwargs["messages"][0]["content"]
            if any("image" in b for b in user_content):
                payload = {
                    "action": "Flipping French toast in pan",
                    "objects": ["French toast", "pan", "spatula"],
                    "gestures": ["lifting with spatula"],
                    "raw_observation": "Spatula turns a slice of French toast.",
                    "is_ambiguous": False,
                    "uncertainty_note": None,
                }
            else:
                payload = {
                    "referenced_object": "French toast",
                    "enriched_interpretation": "Flip the French toast slice gently.",
                    "uncertainty": None,
                }
            return {"output": {"message": {"content": [{"text": json.dumps(payload)}]}}}

    pipe_cfg = PipelineConfig.from_settings(aws_settings, language_code="en-IN")
    fake_bedrock = FakeBedrock()
    aws_pipeline = AndaazSePipeline(
        config=pipe_cfg,
        transcription_adapter=FakeTranscribe(),
        vision_adapter=BedrockVisionAdapter(pipe_cfg, bedrock_client=fake_bedrock),
        interpreter=BedrockInterpreter(pipe_cfg, bedrock_client=fake_bedrock),
    )

    app = create_app(aws_settings)
    app.dependency_overrides[get_settings] = lambda: aws_settings
    app.dependency_overrides[get_ai_pipeline] = lambda: aws_pipeline

    with TestClient(app) as aws_client:
        health = aws_client.get("/health").json()
        assert health["mode"] == "local-storage-aws-ai"

        upload_res = aws_client.post(
            "/upload",
            files={"file": ("french_toast.mp4", BytesIO(sample_video_path.read_bytes()), "video/mp4")},
            data={"language_code": "en-IN"},
        )
        assert upload_res.status_code == 201
        video_id = upload_res.json()["video_id"]

        process_res = aws_client.post(f"/process/{video_id}?background=false&interval_seconds=1.0")
        assert process_res.status_code == 202
        proc_data = process_res.json()
        assert proc_data["is_placeholder"] is False
        assert proc_data["status"] == "completed"

        tr = aws_client.get(f"/transcript/{video_id}").json()
        assert tr["is_placeholder"] is False
        assert tr["spoken_transcript"]["full_text"] == "Flip it gently."
        assert tr["frame_analyses"][0]["objects"] == ["French toast", "pan", "spatula"]
        assert tr["enriched_interpretations"][0]["original_text"] == "Flip it gently."
        assert tr["enriched_interpretations"][0]["enriched_text"] == "Flip the French toast slice gently."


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


def test_aws_mode_without_s3_bucket_fails_fast_with_503(
    tmp_path: Path,
    sample_video_path: Path,
) -> None:
    aws_settings = Settings(
        local_data_dir=tmp_path / "data",
        ai_mode="aws",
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
        assert "S3_BUCKET_NAME" in process_res.json()["detail"]

        status_res = aws_client.get(f"/status/{video_id}")
        assert status_res.status_code == 200
        assert status_res.json()["status"] == "failed"
        assert status_res.json()["progress_stage"] == "ai_configuration_error"


def test_aws_mode_without_bedrock_model_id_fails_fast_with_503(
    tmp_path: Path,
    sample_video_path: Path,
) -> None:
    aws_settings = Settings(
        local_data_dir=tmp_path / "data",
        ai_mode="aws",
        s3_bucket_name="andaaz-test-bucket",
        bedrock_model_id="",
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
        assert "BEDROCK_MODEL_ID" in process_res.json()["detail"]

        status_res = aws_client.get(f"/status/{video_id}")
        assert status_res.status_code == 200
        assert status_res.json()["status"] == "failed"
        assert status_res.json()["progress_stage"] == "ai_configuration_error"


def test_runtime_bedrock_vision_failure_marks_incomplete_not_completed(
    tmp_path: Path,
    sample_video_path: Path,
) -> None:
    aws_settings = Settings(
        local_data_dir=tmp_path / "data",
        ai_mode="aws",
        s3_bucket_name="andaaz-test-bucket",
        bedrock_model_id="amazon.nova-lite-v1:0",
    )

    class FakeTranscribe:
        provider_name = "amazon_transcribe"

        def transcribe(self, audio_path, *, video_id, language_code=None, duration_seconds=None):
            return [
                TranscriptSegment(
                    timestamp_start=0.0,
                    timestamp_end=1.8,
                    text="Flip it now.",
                    confidence=0.94,
                    is_mock=False,
                )
            ]

    class BrokenVision:
        provider_name = "bedrock"

        def analyze_frames(self, frames, *, video_id, min_interval_seconds=None):
            raise VisionAnalysisError("Bedrock returned malformed JSON.")

    pipe_cfg = PipelineConfig.from_settings(aws_settings)
    aws_pipeline = AndaazSePipeline(
        config=pipe_cfg,
        transcription_adapter=FakeTranscribe(),
        vision_adapter=BrokenVision(),
        interpreter=BedrockInterpreter(pipe_cfg, bedrock_client=object()),
    )

    app = create_app(aws_settings)
    app.dependency_overrides[get_settings] = lambda: aws_settings
    app.dependency_overrides[get_ai_pipeline] = lambda: aws_pipeline

    with TestClient(app) as aws_client:
        upload_res = aws_client.post(
            "/upload",
            files={"file": ("french_toast.mp4", BytesIO(sample_video_path.read_bytes()), "video/mp4")},
        )
        assert upload_res.status_code == 201
        video_id = upload_res.json()["video_id"]

        process_res = aws_client.post(f"/process/{video_id}?background=false&interval_seconds=1.0")
        assert process_res.status_code == 202
        proc = process_res.json()
        assert proc["status"] == "incomplete"
        assert proc["progress_stage"] == "incomplete_vision"
        assert proc["is_placeholder"] is False

        status_data = aws_client.get(f"/status/{video_id}").json()
        assert status_data["status"] == "incomplete"
        assert "malformed JSON" in (status_data["error"] or "")

        transcript_res = aws_client.get(f"/transcript/{video_id}")
        assert transcript_res.status_code == 200
        tr = transcript_res.json()
        assert tr["status"] == "incomplete"
        assert tr["pipeline_status"] == "incomplete"
        assert tr["spoken_transcript"]["full_text"] == "Flip it now."
        assert "Visual analysis unavailable" in (tr["enriched_interpretations"][0]["uncertainty"] or "")


def test_s3_storage_reuses_synced_audio_uri_for_transcribe(
    tmp_path: Path,
    sample_video_path: Path,
) -> None:
    from app.api.dependencies import get_storage_service
    from app.services.storage_service import S3StorageService

    aws_settings = Settings(
        local_data_dir=tmp_path / "data",
        ai_mode="aws",
        storage_backend="s3",
        s3_bucket_name="andaaz-test-bucket",
        bedrock_model_id="amazon.nova-lite-v1:0",
    )

    uploaded_keys: list[str] = []

    class FakeS3:
        def upload_file(self, filename: str, bucket: str, key: str, ExtraArgs=None) -> None:
            uploaded_keys.append(key)

    received_audio_paths: list[str] = []

    class CaptureTranscribe:
        provider_name = "amazon_transcribe"

        def transcribe(self, audio_path, *, video_id, language_code=None, duration_seconds=None):
            received_audio_paths.append(str(audio_path))
            return [
                TranscriptSegment(
                    timestamp_start=0.0,
                    timestamp_end=1.0,
                    text="Test line.",
                    confidence=0.95,
                    is_mock=False,
                )
            ]

    class StubVision:
        provider_name = "bedrock"

        def analyze_frames(self, frames, *, video_id, min_interval_seconds=None):
            return []

    pipe_cfg = PipelineConfig.from_settings(aws_settings)
    aws_pipeline = AndaazSePipeline(
        config=pipe_cfg,
        transcription_adapter=CaptureTranscribe(),
        vision_adapter=StubVision(),
        interpreter=BedrockInterpreter(pipe_cfg, bedrock_client=object()),
    )

    app = create_app(aws_settings)
    app.dependency_overrides[get_settings] = lambda: aws_settings
    app.dependency_overrides[get_storage_service] = lambda: S3StorageService(
        aws_settings, s3_client=FakeS3()
    )
    app.dependency_overrides[get_ai_pipeline] = lambda: aws_pipeline

    with TestClient(app) as aws_client:
        upload_res = aws_client.post(
            "/upload",
            files={"file": ("demo.mp4", BytesIO(sample_video_path.read_bytes()), "video/mp4")},
        )
        assert upload_res.status_code == 201
        video_id = upload_res.json()["video_id"]

        process_res = aws_client.post(f"/process/{video_id}?background=false&interval_seconds=1.0")
        assert process_res.status_code == 202

    expected_uri = f"s3://andaaz-test-bucket/processed/{video_id}/audio.wav"
    assert received_audio_paths == [expected_uri]
    audio_uploads = [k for k in uploaded_keys if k.endswith("audio.wav")]
    assert audio_uploads == [f"processed/{video_id}/audio.wav"]
