from app.core.errors import RecallError


class OllamaUnavailableError(RecallError):
    status_code = 503
    code = "ollama_unavailable"


class ModelNotInstalledError(RecallError):
    status_code = 409
    code = "model_not_installed"


class InsufficientMemoryError(RecallError):
    status_code = 507
    code = "insufficient_memory"


class LlmTimeoutError(RecallError):
    status_code = 504
    code = "llm_timeout"


class LlmOutputError(RecallError):
    """The model kept returning output that fails schema validation."""

    status_code = 502
    code = "llm_invalid_output"
