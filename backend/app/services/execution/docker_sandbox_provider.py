import shutil
import subprocess
from typing import ClassVar

from app.models.submission import ProgrammingLanguage, SubmissionVerdict
from app.services.execution.base import (
    CodeExecutionProvider,
    ExecutionRequest,
    ExecutionResult,
)


class DockerSandboxExecutionProvider(CodeExecutionProvider):
    """Hardened Docker-container sandbox builder; never executes code in-process."""

    provider_name = "docker"

    _IMAGE_BY_LANGUAGE: ClassVar[dict[ProgrammingLanguage, str]] = {
        ProgrammingLanguage.PYTHON: "python:3.12-alpine",
        ProgrammingLanguage.CPP: "gcc:14",
        ProgrammingLanguage.JAVA: "eclipse-temurin:21-jdk",
        ProgrammingLanguage.JAVASCRIPT: "node:20-alpine",
    }

    def build_sandbox_command(
        self,
        *,
        language: ProgrammingLanguage,
        work_dir: str,
        inner_command: str,
        memory_limit_kb: int,
    ) -> list[str]:
        image = self._IMAGE_BY_LANGUAGE[language]
        memory_mb = max(32, memory_limit_kb // 1024)
        return [
            "docker",
            "run",
            "--rm",
            "--interactive",
            "--network=none",
            "--read-only",
            "--tmpfs",
            "/tmp:rw,noexec,nosuid,size=64m",
            "--user",
            "65534:65534",
            "--pids-limit=32",
            f"--memory={memory_mb}m",
            f"--memory-swap={memory_mb}m",
            "--cpus=0.5",
            "--cap-drop=ALL",
            "--security-opt=no-new-privileges",
            "--volume",
            f"{work_dir}:/workspace:ro",
            "--workdir",
            "/workspace",
            image,
            "sh",
            "-c",
            inner_command,
        ]

    def health_check(self) -> bool:
        docker_bin = shutil.which("docker")
        if not docker_bin:
            return False
        try:
            proc = subprocess.run(
                [docker_bin, "info"],
                capture_output=True,
                timeout=5,
                check=False,
            )
            return proc.returncode == 0
        except (OSError, subprocess.SubprocessError):
            return False

    def execute(self, request: ExecutionRequest) -> ExecutionResult:
        if not self.health_check():
            return ExecutionResult(
                verdict=SubmissionVerdict.IE,
                error_message="Docker execution daemon is unavailable in this environment.",
            )
        return ExecutionResult(
            verdict=SubmissionVerdict.IE,
            error_message="Use Judge0 service via docker compose for full multi-language sandboxing.",
        )
