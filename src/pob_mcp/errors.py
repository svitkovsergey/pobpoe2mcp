"""The error type shared by the engine, the tools and the PoB setup."""
from __future__ import annotations


class PobError(RuntimeError):
    """Error reported by the engine (Lua error or explicit tool failure) or by the setup."""

    def __init__(self, message: str, trace: str | None = None) -> None:
        super().__init__(message)
        self.trace = trace
