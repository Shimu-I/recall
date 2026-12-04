from typing import Literal

from pydantic import BaseModel


class CheckResult(BaseModel):
    ok: bool
    detail: str | None = None


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    app: str
    version: str
    checks: dict[str, CheckResult]


class SystemStatusResponse(BaseModel):
    """Optional external tools. Their absence never blocks the core app."""

    tools: dict[str, CheckResult]
