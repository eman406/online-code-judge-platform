from app.core.config import settings
from app.services.execution.base import CodeExecutionProvider
from app.services.execution.judge0_provider import Judge0ExecutionProvider


def get_execution_provider() -> CodeExecutionProvider:
    provider_key = settings.EXECUTION_PROVIDER.strip().lower()
    if provider_key == "judge0":
        return Judge0ExecutionProvider()
    if provider_key == "docker":
        raise ValueError(
            "EXECUTION_PROVIDER='docker' is not supported for live execution; "
            "configure EXECUTION_PROVIDER='judge0' and run Judge0."
        )
    raise ValueError(
        f"Unsupported EXECUTION_PROVIDER={provider_key!r}; expected 'judge0'."
    )
