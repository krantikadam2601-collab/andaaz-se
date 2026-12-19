# Andaaz Se — Multimodal AI Pipeline

Standalone, credential-free Python package implementing:
1. Timestamped speech transcription adapter (`mock` + **Amazon Transcribe**)
2. Factual visual understanding adapter (`mock` + **Amazon Bedrock** vision via Converse API)
3. Cross-modal temporal & semantic relevance alignment
4. Conservative contextual interpretation (`rule_based` + **Amazon Bedrock** LLM)
5. End-to-end orchestration validating the agreed shared JSON output contract

Original speech (`original_speech`) is **always preserved verbatim**. Observations, inferences, and uncertainties remain strictly separate, and `confidence` is `null` unless provided by a real model/provider score.

## Run Locally in Mock Mode (No AWS Credentials Required)

```powershell
# Run the full cooking demo pipeline and print the shared JSON contract
python -m ai_pipeline.pipeline --mode mock --video-id video_001

# Write output to a file
python -m ai_pipeline.pipeline --mode mock --video-id video_001 --output sample_output.json

# Run all unit tests
python -m unittest discover -s ai_pipeline/tests -v
```

## Calling from the Backend

```python
from ai_pipeline import AndaazSePipeline, PipelineConfig, SampledFrame

pipeline = AndaazSePipeline(PipelineConfig.from_env())
result = pipeline.run_as_dict(
    video_id="video_001",
    audio_path="/path/to/extracted_audio.wav",  # or pass transcript_segments=[...]
    sampled_frames=[
        SampledFrame(frame_reference="frame_001", timestamp=12.5, image_path="/path/to/frame_001.jpg")
    ],
)
```

The pipeline does **not** perform video decoding or frame extraction; it accepts sampled frames and timestamps produced by the backend.

## AWS Configuration & Permissions (Optional Live Mode)

Install `boto3` (`pip install -r ai_pipeline/requirements.txt`), copy `.env.example` to your environment, and provide AWS credentials via the standard boto3 chain (IAM role, SSO, or profile — never hardcode keys).

- **Amazon Transcribe** (`TRANSCRIBE_BACKEND=aws`): requires `S3_BUCKET_NAME` (for local audio upload), `AWS_REGION`, and IAM permissions: `s3:PutObject`, `s3:GetObject`, `transcribe:StartTranscriptionJob`, `transcribe:GetTranscriptionJob`.
- **Amazon Bedrock** (`BEDROCK_BACKEND=aws` / `ANDAAZ_INTERPRETATION_PROVIDER=bedrock`): requires `BEDROCK_MODEL_ID` (vision-capable model enabled in your region), `AWS_REGION`, and IAM permission: `bedrock:InvokeModel`.

## Module Map

- `configuration.py` — environment-driven `PipelineConfig`
- `exceptions.py` — domain exceptions
- `schemas.py` — typed dataclasses + `validate_output_contract()`
- `transcription_adapter.py` — `MockTranscriptionAdapter` & `AmazonTranscribeAdapter`
- `vision_adapter.py` — `select_meaningful_frames()`, `MockVisionAdapter`, & `BedrockVisionAdapter`
- `alignment.py` — overlap/proximity/continuity/object-relevance aligner
- `interpretation.py` — `RuleBasedInterpreter` & `BedrockInterpreter`
- `pipeline.py` — `AndaazSePipeline` orchestrator & CLI
- `tests/test_ai_pipeline.py` — credential-free unit & contract tests
