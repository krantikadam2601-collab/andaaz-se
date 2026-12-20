"""Unit tests for separate BEDROCK_REGION configuration and client routing.

All tests mock boto3.client and make zero live AWS calls.
Transcription stays on mock mode throughout.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from app.ai.configuration import PipelineConfig
from app.ai.interpretation import BedrockInterpreter
from app.ai.vision_adapter import BedrockVisionAdapter
from app.core.config import Settings


def test_settings_bedrock_region_defaults_to_aws_region() -> None:
    default_settings = Settings(_env_file=None)
    assert default_settings.aws_region == "us-east-1"
    assert default_settings.bedrock_region == "us-east-1"

    regional_settings = Settings(_env_file=None, aws_region="ap-south-1")
    assert regional_settings.aws_region == "ap-south-1"
    assert regional_settings.bedrock_region == "ap-south-1"

    blank_settings = Settings(_env_file=None, aws_region="ap-south-1", bedrock_region="   ")
    assert blank_settings.aws_region == "ap-south-1"
    assert blank_settings.bedrock_region == "ap-south-1"


def test_settings_preserves_explicit_bedrock_region_independently() -> None:
    settings = Settings(
        _env_file=None,
        aws_region="ap-south-1",
        bedrock_region="ap-southeast-2",
        transcribe_backend="mock",
        bedrock_backend="aws",
    )
    assert settings.aws_region == "ap-south-1"
    assert settings.bedrock_region == "ap-southeast-2"
    assert settings.transcribe_backend == "mock"

    cfg = PipelineConfig.from_settings(settings)
    assert cfg.aws_region == "ap-south-1"
    assert cfg.bedrock_region == "ap-southeast-2"
    assert cfg.transcribe_provider == "mock"
    assert cfg.vision_provider == "aws"


def test_pipeline_config_bedrock_region_defaults_to_aws_region() -> None:
    cfg = PipelineConfig(aws_region="ap-south-1")
    assert cfg.aws_region == "ap-south-1"
    assert cfg.bedrock_region == "ap-south-1"

    cfg_blank = PipelineConfig(aws_region="ap-south-1", bedrock_region="  ")
    assert cfg_blank.bedrock_region == "ap-south-1"


def test_pipeline_config_from_env_uses_bedrock_region_or_falls_back(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("AI_MODE", raising=False)
    monkeypatch.setenv("TRANSCRIBE_BACKEND", "mock")
    monkeypatch.setenv("BEDROCK_BACKEND", "aws")
    monkeypatch.setenv("AWS_REGION", "ap-south-1")
    monkeypatch.delenv("BEDROCK_REGION", raising=False)

    cfg_fallback = PipelineConfig.from_env()
    assert cfg_fallback.aws_region == "ap-south-1"
    assert cfg_fallback.bedrock_region == "ap-south-1"
    assert cfg_fallback.transcribe_provider == "mock"

    monkeypatch.setenv("BEDROCK_REGION", "   ")
    cfg_blank = PipelineConfig.from_env()
    assert cfg_blank.aws_region == "ap-south-1"
    assert cfg_blank.bedrock_region == "ap-south-1"

    monkeypatch.setenv("BEDROCK_REGION", "ap-southeast-2")
    cfg_explicit = PipelineConfig.from_env()
    assert cfg_explicit.aws_region == "ap-south-1"
    assert cfg_explicit.bedrock_region == "ap-southeast-2"
    assert cfg_explicit.transcribe_provider == "mock"


def test_bedrock_vision_adapter_uses_bedrock_region_not_aws_region() -> None:
    cfg = PipelineConfig(
        transcribe_provider="mock",
        vision_provider="bedrock",
        interpretation_provider="bedrock",
        aws_region="ap-south-1",
        bedrock_region="ap-southeast-2",
        bedrock_model_id="amazon.nova-lite-v1:0",
    )
    adapter = BedrockVisionAdapter(cfg)
    fake_client = MagicMock()

    with patch("boto3.client", return_value=fake_client) as mock_client:
        result = adapter._get_client()

    assert result is fake_client
    mock_client.assert_called_once_with("bedrock-runtime", region_name="ap-southeast-2")


def test_bedrock_interpreter_uses_bedrock_region_not_aws_region() -> None:
    cfg = PipelineConfig(
        transcribe_provider="mock",
        vision_provider="bedrock",
        interpretation_provider="bedrock",
        aws_region="ap-south-1",
        bedrock_region="ap-southeast-2",
        bedrock_model_id="amazon.nova-lite-v1:0",
    )
    interpreter = BedrockInterpreter(cfg)
    fake_client = MagicMock()

    with patch("boto3.client", return_value=fake_client) as mock_client:
        result = interpreter._get_client()

    assert result is fake_client
    mock_client.assert_called_once_with("bedrock-runtime", region_name="ap-southeast-2")


def test_bedrock_adapters_fall_back_to_aws_region_when_bedrock_region_omitted() -> None:
    cfg = PipelineConfig(
        transcribe_provider="mock",
        vision_provider="bedrock",
        interpretation_provider="bedrock",
        aws_region="ap-south-1",
        bedrock_model_id="amazon.nova-lite-v1:0",
    )
    fake_client = MagicMock()

    with patch("boto3.client", return_value=fake_client) as mock_client:
        BedrockVisionAdapter(cfg)._get_client()
        BedrockInterpreter(cfg)._get_client()

    assert mock_client.call_count == 2
    for call in mock_client.call_args_list:
        assert call.args == ("bedrock-runtime",)
        assert call.kwargs == {"region_name": "ap-south-1"}
