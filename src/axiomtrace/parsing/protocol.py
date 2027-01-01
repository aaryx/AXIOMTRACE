"""Protocol interface for AXIOMTRACE parser adapters."""

from __future__ import annotations

from typing import Protocol

from axiomtrace.core.limits import ResourceLimits
from axiomtrace.parsing.diagnostics import ParseResult


class ParserAdapter(Protocol):
    """Language parser adapter contract."""

    @property
    def language(self) -> str: ...

    @property
    def parser_version(self) -> str: ...

    @property
    def grammar_abi_version(self) -> int: ...

    def parse_bytes(
        self,
        file_id: str,
        relative_path: str,
        source_bytes: bytes,
        limits: ResourceLimits,
    ) -> ParseResult: ...
