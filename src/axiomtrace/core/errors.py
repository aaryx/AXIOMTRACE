"""Typed domain exceptions for AXIOMTRACE."""

from __future__ import annotations


class AxiomTraceError(Exception):
    """Base exception for AXIOMTRACE engine failures."""


class IngestionError(AxiomTraceError):
    """Raised when repository ingestion cannot establish a valid root snapshot."""


class UnsafePathError(AxiomTraceError):
    """Raised when a path violates containment or platform path-safety rules."""


class ResourceLimitExceededError(AxiomTraceError):
    """Raised when configured resource bounds are invalid or exceeded."""


class IRValidationError(AxiomTraceError):
    """Raised when normalized IR fails structural or provenance invariants."""
