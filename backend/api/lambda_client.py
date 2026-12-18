"""AWS SDK (boto3) client wrapper for invoking the local SAM Lambda solver."""

from __future__ import annotations

import json
import os
from functools import lru_cache
from typing import Any

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

DEFAULT_EXECUTION_MODE = "local"
DEFAULT_LAMBDA_ENDPOINT_URL = "http://127.0.0.1:3001"
DEFAULT_LAMBDA_FUNCTION_NAME = "ShaadiSmartSolverFunction"
DEFAULT_LAMBDA_REGION = "ap-south-1"
DEFAULT_LAMBDA_TIMEOUT_SECONDS = 15.0


class LambdaInvocationError(RuntimeError):
    """Raised when invoking the local SAM Lambda function fails."""

    def __init__(self, message: str, *, status_code: int = 502) -> None:
        super().__init__(message)
        self.status_code = status_code


def get_execution_mode() -> str:
    """Return configured solver execution mode (``local`` or ``lambda``)."""
    mode = os.getenv("SHAADISMART_EXECUTION_MODE", DEFAULT_EXECUTION_MODE).strip().lower()
    if mode not in ("local", "lambda"):
        raise LambdaInvocationError(
            f"Unsupported SHAADISMART_EXECUTION_MODE '{mode}'. Expected 'local' or 'lambda'.",
            status_code=500,
        )
    return mode


def _get_lambda_settings() -> tuple[str, str, str, float]:
    endpoint_url = os.getenv(
        "SHAADISMART_LAMBDA_ENDPOINT_URL", DEFAULT_LAMBDA_ENDPOINT_URL
    ).strip()
    if not endpoint_url:
        raise LambdaInvocationError(
            "SHAADISMART_LAMBDA_ENDPOINT_URL must be set when SHAADISMART_EXECUTION_MODE='lambda' "
            "so real AWS endpoints are not invoked accidentally.",
            status_code=503,
        )
    function_name = (
        os.getenv("SHAADISMART_LAMBDA_FUNCTION_NAME", DEFAULT_LAMBDA_FUNCTION_NAME).strip()
        or DEFAULT_LAMBDA_FUNCTION_NAME
    )
    region_name = (
        os.getenv("SHAADISMART_LAMBDA_REGION", DEFAULT_LAMBDA_REGION).strip()
        or DEFAULT_LAMBDA_REGION
    )
    raw_timeout = os.getenv(
        "SHAADISMART_LAMBDA_TIMEOUT_SECONDS", str(DEFAULT_LAMBDA_TIMEOUT_SECONDS)
    ).strip()
    try:
        timeout_seconds = float(raw_timeout)
        if timeout_seconds <= 0:
            raise ValueError
    except ValueError as exc:
        raise LambdaInvocationError(
            f"Invalid SHAADISMART_LAMBDA_TIMEOUT_SECONDS '{raw_timeout}'.",
            status_code=500,
        ) from exc
    return endpoint_url, function_name, region_name, timeout_seconds


@lru_cache(maxsize=8)
def _get_lambda_client(
    endpoint_url: str, region_name: str, timeout_seconds: float
) -> Any:
    """Create and reuse a boto3 Lambda client configured for local SAM emulation."""
    sdk_config = Config(
        retries={"total_max_attempts": 1},
        connect_timeout=min(5.0, timeout_seconds),
        read_timeout=timeout_seconds,
    )
    # Local SAM endpoint requires non-empty credentials for SigV4 header construction;
    # these placeholder values are strictly for local emulation, never real AWS keys.
    return boto3.client(
        "lambda",
        endpoint_url=endpoint_url,
        region_name=region_name,
        aws_access_key_id="local-sam-key",
        aws_secret_access_key="local-sam-secret",
        config=sdk_config,
    )


def invoke_solve_lambda(
    payload: dict[str, Any], client: Any | None = None
) -> dict[str, Any]:
    """Invoke the ShaadiSmart solver Lambda synchronously and return its JSON dict."""
    endpoint_url, function_name, region_name, timeout_seconds = _get_lambda_settings()
    lambda_client = (
        client
        if client is not None
        else _get_lambda_client(endpoint_url, region_name, timeout_seconds)
    )

    try:
        raw_response = lambda_client.invoke(
            FunctionName=function_name,
            InvocationType="RequestResponse",
            Payload=json.dumps(payload).encode("utf-8"),
        )
    except ClientError as exc:
        raise LambdaInvocationError(
            f"AWS Lambda client error invoking '{function_name}': {exc}",
            status_code=502,
        ) from exc
    except BotoCoreError as exc:
        raise LambdaInvocationError(
            f"Could not reach local Lambda endpoint at {endpoint_url}: {exc}",
            status_code=503,
        ) from exc

    http_status = raw_response.get("StatusCode", 200)
    if http_status < 200 or http_status >= 300:
        raise LambdaInvocationError(
            f"Local Lambda returned unexpected status code {http_status}.",
            status_code=502,
        )

    payload_stream = raw_response.get("Payload")
    raw_bytes = payload_stream.read() if payload_stream is not None else b""
    text = (
        raw_bytes.decode("utf-8", errors="replace")
        if isinstance(raw_bytes, (bytes, bytearray))
        else str(raw_bytes)
    )

    if raw_response.get("FunctionError"):
        raise LambdaInvocationError(
            f"Local Lambda execution error ({raw_response['FunctionError']}): {text}",
            status_code=502,
        )

    try:
        parsed = json.loads(text)
    except json.JSONDecodeError as exc:
        raise LambdaInvocationError(
            "Local Lambda returned invalid JSON payload.",
            status_code=502,
        ) from exc

    if not isinstance(parsed, dict):
        raise LambdaInvocationError(
            "Local Lambda payload must decode to a JSON object.",
            status_code=502,
        )
    return parsed
