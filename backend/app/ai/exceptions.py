"""Custom exceptions and AWS error mapping for the Andaaz Se AI pipeline."""

from __future__ import annotations

from typing import Any


class PipelineError(Exception):
    """Base error for all AI pipeline failures."""


class ConfigurationError(PipelineError):
    """Raised when required provider, credentials, permissions, or AWS config is missing."""


class TranscriptionError(PipelineError):
    """Raised when audio transcription fails or receives invalid input."""


class VisionAnalysisError(PipelineError):
    """Raised when frame vision analysis fails or returns malformed output."""


class ValidationError(PipelineError):
    """Raised when pipeline input or output violates the agreed data contract."""


# Aliases for backend service compatibility
AIPipelineError = PipelineError
AIConfigurationError = ConfigurationError
VisionReasoningError = VisionAnalysisError


_AWS_CONFIG_ERROR_CODES = {
    "AccessDenied",
    "AccessDeniedException",
    "BadRequestException",
    "ExpiredToken",
    "ExpiredTokenException",
    "InvalidAccessKeyId",
    "InvalidClientTokenId",
    "ModelNotReadyException",
    "NoSuchBucket",
    "ResourceNotFoundException",
    "SignatureDoesNotMatch",
    "SubscriptionRequiredException",
    "UnauthorizedOperation",
    "UnrecognizedClientException",
}

_AWS_CONFIG_EXCEPTION_NAMES = {
    "CredentialRetrievalError",
    "InvalidRegionError",
    "NoCredentialsError",
    "NoRegionError",
    "PartialCredentialsError",
    "ProfileNotFound",
}


def classify_aws_exception(
    exc: Exception,
    *,
    service: str,
    runtime_error_cls: type[PipelineError],
) -> PipelineError:
    """Convert botocore credential/region/permission/access exceptions into explicit errors.

    Missing credentials, invalid regions/profiles, IAM permissions, or Bedrock model
    access always raise ConfigurationError so AWS mode fails loudly instead of falling
    back to mock.
    """
    exc_name = type(exc).__name__
    if exc_name in _AWS_CONFIG_EXCEPTION_NAMES:
        return ConfigurationError(
            f"AWS configuration/credentials error ({exc_name}) for {service}: {exc} "
            "Configure valid AWS credentials and region, or set AI_MODE=mock."
        )

    response: dict[str, Any] = getattr(exc, "response", None) or {}
    err = response.get("Error") or {}
    code = str(err.get("Code", ""))
    message = str(err.get("Message", "") or exc)

    if code in _AWS_CONFIG_ERROR_CODES or (
        code == "ValidationException"
        and any(k in message.lower() for k in ("model", "access", "identifier", "use case"))
    ):
        return ConfigurationError(
            f"AWS {service} configuration/permission error ({code or exc_name}): {message}"
        )

    return runtime_error_cls(f"AWS {service} error ({code or exc_name}): {message}")
