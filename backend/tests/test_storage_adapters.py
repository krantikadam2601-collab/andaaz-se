from io import BytesIO
from pathlib import Path
from unittest.mock import MagicMock

from fastapi import HTTPException, UploadFile
import pytest

from app.api.dependencies import get_state_service, get_storage_service
from app.core.config import Settings
from app.models.common import SampledFrame, VideoMetadata, VideoProcessingResult, VideoStatus
from app.models.transcript import (
    SpokenSegment,
    SpokenTranscript,
    TranscriptResponse,
)
from app.services.state_service import DynamoStateService, LocalStateService, utc_now
from app.services.storage_service import LocalStorageService, S3StorageService


def test_dependency_factories_default_to_local_and_switch_to_aws(tmp_path: Path) -> None:
    local_settings = Settings(local_data_dir=tmp_path / "data")
    assert isinstance(get_storage_service(local_settings), LocalStorageService)
    assert isinstance(get_state_service(local_settings), LocalStateService)

    aws_settings = Settings(
        local_data_dir=tmp_path / "data",
        storage_backend="s3",
        repo_backend="dynamodb",
    )
    assert isinstance(get_storage_service(aws_settings), S3StorageService)
    assert isinstance(get_state_service(aws_settings), DynamoStateService)


@pytest.mark.anyio
async def test_s3_storage_service_uploads_caches_and_syncs_processed_dir(tmp_path: Path) -> None:
    fake_s3 = MagicMock()
    settings = Settings(
        local_data_dir=tmp_path / "data",
        storage_backend="s3",
        s3_bucket_name="andaaz-test-bucket",
    )
    service = S3StorageService(settings, s3_client=fake_s3)

    upload = UploadFile(filename="clip.mp4", file=BytesIO(b"0000ftypmp42data"))
    stored = await service.save_upload(upload)
    video_id = str(stored["video_id"])

    assert str(stored["storage_path"]).startswith("s3://andaaz-test-bucket/uploads/")
    fake_s3.upload_file.assert_called_once()

    local_video = service.ensure_local_video(video_id, str(stored["storage_path"]))
    assert local_video.is_file()

    # Sync processed outputs to S3
    processed_dir = settings.processed_dir / video_id
    (processed_dir / "frames").mkdir(parents=True, exist_ok=True)
    (processed_dir / "audio.wav").write_bytes(b"RIFF")
    (processed_dir / "frames" / "frame_0000.jpg").write_bytes(b"JPEG")
    uris = service.sync_processed_dir(video_id, processed_dir)
    assert fake_s3.upload_file.call_count == 3
    assert uris["audio.wav"] == f"s3://andaaz-test-bucket/processed/{video_id}/audio.wav"
    assert uris["frames/frame_0000.jpg"] == f"s3://andaaz-test-bucket/processed/{video_id}/frames/frame_0000.jpg"


def test_s3_storage_requires_bucket_name(tmp_path: Path) -> None:
    service = S3StorageService(Settings(local_data_dir=tmp_path / "data", storage_backend="s3"))
    with pytest.raises(HTTPException) as exc:
        service._get_client()
    assert exc.value.status_code == 503


def test_dynamo_state_service_roundtrip_with_mocked_table(tmp_path: Path) -> None:
    store: dict[str, dict] = {}

    class FakeTable:
        def put_item(self, Item: dict) -> None:
            store[Item["video_id"]] = Item

        def get_item(self, Key: dict) -> dict:
            item = store.get(Key["video_id"])
            return {"Item": item} if item else {}

    settings = Settings(
        local_data_dir=tmp_path / "data",
        repo_backend="dynamodb",
        dynamodb_table_name="andaaz-jobs",
    )
    repo = DynamoStateService(settings, table=FakeTable())

    created = repo.create_record(
        video_id="vid_dyn_1",
        filename="demo.mp4",
        title="Dynamo Demo",
        content_type="video/mp4",
        size_bytes=512,
        language_code="en-US",
        storage_path="s3://bucket/demo.mp4",
    )
    assert created["status"] == "uploaded"

    repo.save_processing_result(
        "vid_dyn_1",
        VideoProcessingResult(
            video_id="vid_dyn_1",
            output_dir="data/processed/vid_dyn_1",
            metadata=VideoMetadata(
                duration_seconds=2.0,
                fps=10.0,
                width=320,
                height=240,
                frame_count=20,
                has_audio=True,
                audio_path="data/processed/vid_dyn_1/audio.wav",
                audio_sample_rate=16000,
            ),
            frames=[
                SampledFrame(
                    frame_id="frame_0000",
                    frame_index=0,
                    timestamp=0.0,
                    file_path="data/processed/vid_dyn_1/frames/frame_0000.jpg",
                )
            ],
        ),
    )
    updated = repo.update_status(
        "vid_dyn_1",
        status=VideoStatus.COMPLETED,
        progress_stage="completed",
        is_placeholder=True,
    )
    assert updated["metadata"]["fps"] == 10.0

    transcript = TranscriptResponse(
        video_id="vid_dyn_1",
        title="Dynamo Demo",
        status=VideoStatus.COMPLETED,
        is_placeholder=True,
        language_code="en-US",
        generated_at=utc_now(),
        spoken_transcript=SpokenTranscript(
            language_code="en-US",
            full_text="Add a little more",
            segments=[
                SpokenSegment(
                    segment_id="seg_001",
                    start_time=0.0,
                    end_time=1.0,
                    text="Add a little more",
                    confidence=None,
                )
            ],
        ),
        enriched_interpretations=[],
    )
    repo.save_transcript("vid_dyn_1", transcript)
    loaded = repo.get_transcript("vid_dyn_1")
    assert loaded is not None
    assert loaded.spoken_transcript.full_text == "Add a little more"
