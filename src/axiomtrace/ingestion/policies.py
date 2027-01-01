"""Path security policies for untrusted repository ingestion."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict


class PathSecurityPolicy(BaseModel):
    """Central security rules governing repository path acceptance."""

    model_config = ConfigDict(frozen=True)

    follow_symlinks: bool = False
    follow_junctions: bool = False
    reject_windows_reserved_names: bool = True
    reject_alternate_data_streams: bool = True
    reject_control_characters: bool = True
    unicode_normalization_form: Literal["NFC", "NFKC"] = "NFC"
    skip_internal_git_dir: bool = True
