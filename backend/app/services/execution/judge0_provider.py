import base64
import binascii
import logging
import time

import httpx

from app.core.config import settings
from app.models.submission import SubmissionVerdict
from app.services.execution.base import (
    CodeExecutionProvider,
    ExecutionRequest,
    ExecutionResult,
    normalize_output,
    truncate_output,
)
from app.services.language_registry import get_language_spec

logger = logging.getLogger(__name__)


def _b64_encode(value: str) -> str:
    return base64.b64encode(value.encode("utf-8")).decode("ascii")


def _b64_decode(value: str | None) -> str | None:
    if not value:
        return None
    try:
        return base64.b64decode(value).decode("utf-8", errors="replace")
    except (binascii.Error, ValueError, UnicodeDecodeError):
        return value


class Judge0ExecutionProvider(CodeExecutionProvider):
    """Executes code via Judge0 CE REST API inside Judge0's isolated sandbox."""

    provider_name = "judge0"

    def __init__(
        self,
        base_url: str | None = None,
        api_key: str | None = None,
        timeout_seconds: float | None = None,
    ) -> None:
        self.base_url = (base_url or settings.JUDGE0_URL).rstrip("/")
        self.api_key = api_key if api_key is not None else settings.JUDGE0_API_KEY
        self.timeout = timeout_seconds or settings.EXECUTION_HTTP_TIMEOUT_SECONDS

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["X-Auth-Token"] = self.api_key
        return headers

    def health_check(self) -> bool:
        try:
            with httpx.Client(timeout=5.0) as client:
                response = client.get(
                    f"{self.base_url}/system_info", headers=self._headers()
                )
                return response.status_code < 500
        except httpx.HTTPError:
            return False

    def execute(self, request: ExecutionRequest) -> ExecutionResult:
        spec = get_language_spec(request.language)
        cpu_limit = max(0.1, round(request.time_limit_ms / 1000.0, 2))
        wall_limit = max(1.0, round(cpu_limit * 2.0, 2))

        payload = {
            "source_code": _b64_encode(request.source_code),
            "language_id": spec.judge0_language_id,
            "stdin": _b64_encode(request.stdin),
            "expected_output": _b64_encode(request.expected_output),
            "cpu_time_limit": cpu_limit,
            "wall_time_limit": wall_limit,
            "memory_limit": request.memory_limit_kb,
            "max_processes_and_or_threads": 60,
            "enable_network": False,
            "max_file_size": request.output_limit_kb,
        }

        try:
            request_timeout = min(10.0, max(1.0, self.timeout))
            with httpx.Client(timeout=request_timeout) as client:
                create_res = client.post(
                    f"{self.base_url}/submissions?base64_encoded=true&wait=false",
                    json=payload,
                    headers=self._headers(),
                )
                create_res.raise_for_status()
                create_data = create_res.json()
                if not isinstance(create_data, dict):
                    return ExecutionResult(
                        verdict=SubmissionVerdict.IE,
                        error_message="Judge0 returned an invalid submission response.",
                    )
                token = create_data.get("token")
                if not token:
                    return ExecutionResult(
                        verdict=SubmissionVerdict.IE,
                        error_message="Judge0 did not return a submission token.",
                    )

                deadline = time.monotonic() + self.timeout
                data: dict = {}
                while time.monotonic() < deadline:
                    remaining = deadline - time.monotonic()
                    poll_res = client.get(
                        f"{self.base_url}/submissions/{token}?base64_encoded=true",
                        headers=self._headers(),
                        timeout=min(10.0, max(0.5, remaining)),
                    )
                    poll_res.raise_for_status()
                    data = poll_res.json()
                    if not isinstance(data, dict):
                        return ExecutionResult(
                            verdict=SubmissionVerdict.IE,
                            error_message="Judge0 returned a malformed status payload.",
                        )
                    status_obj = data.get("status")
                    status_id = (
                        status_obj.get("id") if isinstance(status_obj, dict) else None
                    )
                    if status_id not in {1, 2, None}:
                        break
                    sleep_for = min(0.25, max(0.0, deadline - time.monotonic()))
                    if sleep_for > 0:
                        time.sleep(sleep_for)
                else:
                    return ExecutionResult(
                        verdict=SubmissionVerdict.IE,
                        error_message="Timed out waiting for Judge0 execution result.",
                    )
        except (httpx.HTTPError, ValueError, TypeError) as exc:
            logger.warning("Judge0 execution request failed (%s)", type(exc).__name__)
            return ExecutionResult(
                verdict=SubmissionVerdict.IE,
                error_message="Code execution service (Judge0) is unavailable or returned an invalid response.",
            )

        return self._map_judge0_response(data, request)

    def _map_judge0_response(
        self, data: dict, request: ExecutionRequest
    ) -> ExecutionResult:
        if not isinstance(data, dict):
            return ExecutionResult(
                verdict=SubmissionVerdict.IE,
                error_message="Malformed response from Judge0.",
            )

        status_obj = data.get("status")
        status_id = status_obj.get("id") if isinstance(status_obj, dict) else None

        raw_stdout = _b64_decode(data.get("stdout"))
        raw_stderr = _b64_decode(data.get("stderr"))
        compile_output = _b64_decode(data.get("compile_output"))
        message = _b64_decode(data.get("message"))

        stdout, stdout_exceeded = truncate_output(raw_stdout, request.output_limit_kb)
        stderr, _ = truncate_output(raw_stderr, request.output_limit_kb)
        compile_out, _ = truncate_output(compile_output, request.output_limit_kb)

        raw_time = data.get("time")
        try:
            exec_time_ms = int(float(raw_time) * 1000) if raw_time is not None else None
        except (TypeError, ValueError):
            exec_time_ms = None

        raw_mem = data.get("memory")
        try:
            memory_kb = int(raw_mem) if raw_mem is not None else None
        except (TypeError, ValueError):
            memory_kb = None

        if status_id == 6:
            verdict = SubmissionVerdict.CE
        elif status_id == 5:
            verdict = SubmissionVerdict.TLE
        elif memory_kb is not None and memory_kb > request.memory_limit_kb:
            verdict = SubmissionVerdict.MLE
        elif stdout_exceeded:
            verdict = SubmissionVerdict.OLE
        elif status_id in {7, 8, 9, 10, 11, 12, 14}:
            verdict = SubmissionVerdict.RE
        elif status_id == 13 or status_id is None:
            verdict = SubmissionVerdict.IE
        elif status_id == 3:
            verdict = SubmissionVerdict.AC
        elif status_id == 4:
            # Double-check normalized comparison so minor trailing whitespace matches fairly.
            if normalize_output(stdout) == normalize_output(request.expected_output):
                verdict = SubmissionVerdict.AC
            else:
                verdict = SubmissionVerdict.WA
        else:
            verdict = SubmissionVerdict.IE

        return ExecutionResult(
            verdict=verdict,
            stdout=stdout,
            stderr=stderr,
            compile_output=compile_out,
            execution_time_ms=exec_time_ms,
            memory_used_kb=memory_kb,
            error_message=message,
        )
