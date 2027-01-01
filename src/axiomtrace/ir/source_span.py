"""Strict UTF-8 byte-offset and line/column source span definitions."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, model_validator


class SourceSpan(BaseModel):
    """Source location using Tree-sitter byte offsets (0-indexed, [start, end)).

    Conventions:
    - start_byte / end_byte: 0-indexed byte offsets in raw file bytes, half-open [start, end).
    - start_line / end_line: 1-indexed line numbers.
    - start_column / end_column: 0-indexed UTF-8 byte column offsets on the respective line.
    """

    model_config = ConfigDict(frozen=True)

    start_byte: int = Field(ge=0)
    end_byte: int = Field(ge=0)
    start_line: int = Field(ge=1)
    start_column: int = Field(ge=0)
    end_line: int = Field(ge=1)
    end_column: int = Field(ge=0)

    @model_validator(mode="after")
    def _validate_ordering(self) -> SourceSpan:
        if self.end_byte < self.start_byte:
            raise ValueError(f"end_byte ({self.end_byte}) < start_byte ({self.start_byte})")
        if self.end_line < self.start_line:
            raise ValueError(f"end_line ({self.end_line}) < start_line ({self.start_line})")
        if self.end_line == self.start_line and self.end_column < self.start_column:
            raise ValueError("end_column < start_column on same line")
        return self

    def validate_within_file(self, file_byte_length: int) -> None:
        """Ensure span does not exceed the owning file's byte length."""
        if self.end_byte > file_byte_length:
            raise ValueError(
                f"Span end_byte ({self.end_byte}) exceeds file length ({file_byte_length})"
            )

    def contains(self, child: SourceSpan) -> bool:
        """Return True if this span encloses child byte offsets."""
        return self.start_byte <= child.start_byte and child.end_byte <= self.end_byte
