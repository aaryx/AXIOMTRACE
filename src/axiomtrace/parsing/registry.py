"""Language parser registry mapping canonical language IDs to adapters."""

from __future__ import annotations

from axiomtrace.parsing.protocol import ParserAdapter
from axiomtrace.parsing.python_parser import PythonTreeSitterParser


class ParserRegistry:
    """Deterministic registry of supported language parsers."""

    def __init__(self) -> None:
        self._adapters: dict[str, ParserAdapter] = {}

    def register(self, adapter: ParserAdapter) -> None:
        self._adapters[adapter.language] = adapter

    def get(self, language: str) -> ParserAdapter | None:
        return self._adapters.get(language)

    def supported_languages(self) -> tuple[str, ...]:
        return tuple(sorted(self._adapters.keys()))

    @classmethod
    def default(cls) -> ParserRegistry:
        reg = cls()
        reg.register(PythonTreeSitterParser())
        return reg
