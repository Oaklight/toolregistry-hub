"""Backward-compatible re-exports of :mod:`polyseek.academics.base`."""

from polyseek.academics.base import (
    TIMEOUT_DEFAULT,
    AcademicSearchBackendError,
    BaseAcademicSearch,
)

__all__ = ["TIMEOUT_DEFAULT", "AcademicSearchBackendError", "BaseAcademicSearch"]
