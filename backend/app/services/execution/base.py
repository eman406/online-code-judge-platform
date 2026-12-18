from abc import ABC, abstractmethod
from dataclasses import dataclass

from app.models.submission import ProgrammingLanguage, SubmissionVerdict


def normalize_output(text: str | None) -> str:
    """Normalize line endings and trailing whitespace for deterministic comparison."""
    if not text:
        return ""
    lines = [line.rstrip() for line in text.replace("\r\n", "\n").split("\n")]
    while lines and lines[-1] == "":
        lines.pop()
    return "\n".join(lines)


def truncate_output(text: str | None, max_kb: int) -> tuple[str | None, bool]:
    """Truncate output to max_kb and report whether output limit was exceeded."""
    if text is None:
        return None, False
    max_bytes = max(1024, max_kb * 1024)
    encoded = text.encode("utf-8", errors="replace")
    if len(encoded) <= max_bytes:
        return text, False
    truncated = encoded[:max_bytes].decode("utf-8", errors="ignore") + "\n...[truncated]"
    return truncated, True


@dataclass(frozen=True)
class ExecutionRequest:
    source_code: str
    language: ProgrammingLanguage
    stdin: str
    expected_output: str
    time_limit_ms: int
    memory_limit_kb: int
    output_limit_kb: int


@dataclass
class ExecutionResult:
    verdict: SubmissionVerdict
    stdout: str | None = None
    stderr: str | None = None
    compile_output: str | None = None
    execution_time_ms: int | None = None
    memory_used_kb: int | None = None
    error_message: str | None = None


class CodeExecutionProvider(ABC):
    """Abstract interface for isolated code execution backends."""

    provider_name: str = "base"

    @abstractmethod
    def execute(self, request: ExecutionRequest) -> ExecutionResult:
        """Execute source code against one test input inside an isolated sandbox."""

    @abstractmethod
    def health_check(self) -> bool:
        """Return True if the external execution backend is reachable."""
