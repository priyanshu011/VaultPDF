"""Typed domain models for VaultPDF's in-memory PDF organizer and exporter."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from uuid import uuid4


class SourceKind(str, Enum):
    """Supported local input source types."""

    PDF = "pdf"
    IMAGE = "image"


class ImagePageFit(str, Enum):
    """Target page sizing strategy when embedding image files into PDF."""

    FIT_A4 = "fit_a4"
    FIT_LETTER = "fit_letter"
    MATCH_FIRST_PDF = "match_first_pdf"
    ORIGINAL_DPI = "original_dpi"


@dataclass
class SourceDocument:
    """Represents a loaded PDF or image source held strictly in memory."""

    id: str
    path: Path
    display_name: str
    kind: SourceKind
    total_pages: int
    is_encrypted: bool = False
    password: str | None = field(default=None, repr=False)
    page_range_expr: str = "all"
    page_sizes_pt: list[tuple[float, float]] = field(default_factory=list)
    accent_index: int = 0
    size_bytes: int = 0

    @property
    def is_locked(self) -> bool:
        """Return True if this PDF is encrypted and has not yet been unlocked."""
        return self.is_encrypted and self.password is None

    def page_size_pt(self, page_index: int) -> tuple[float, float]:
        """Return (width_pt, height_pt) for the 0-based source page."""
        if 0 <= page_index < len(self.page_sizes_pt):
            return self.page_sizes_pt[page_index]
        return (595.28, 841.89)


@dataclass
class PageItem:
    """Represents a single page card inside the visual merge organizer."""

    uid: str
    source_id: str
    source_page_index: int
    rotation_deg: int = 0
    width_pt: float = 595.28
    height_pt: float = 841.89

    def __post_init__(self) -> None:
        self.rotation_deg %= 360

    @classmethod
    def create(
        cls,
        source_id: str,
        source_page_index: int,
        width_pt: float = 595.28,
        height_pt: float = 841.89,
        rotation_deg: int = 0,
    ) -> PageItem:
        """Construct a new PageItem with a unique identifier."""
        return cls(
            uid=uuid4().hex,
            source_id=source_id,
            source_page_index=source_page_index,
            rotation_deg=rotation_deg % 360,
            width_pt=width_pt,
            height_pt=height_pt,
        )

    def rotated(self, delta_deg: int) -> PageItem:
        """Return a copy rotated clockwise by delta_deg degrees."""
        return PageItem(
            uid=self.uid,
            source_id=self.source_id,
            source_page_index=self.source_page_index,
            rotation_deg=(self.rotation_deg + delta_deg) % 360,
            width_pt=self.width_pt,
            height_pt=self.height_pt,
        )

    def effective_size_pt(self) -> tuple[float, float]:
        """Return displayed (width, height) in points after rotation."""
        if self.rotation_deg in (90, 270):
            return (self.height_pt, self.width_pt)
        return (self.width_pt, self.height_pt)


@dataclass
class ExportOptions:
    """Privacy, structure, and formatting settings for the merged output PDF."""

    output_path: Path
    strip_metadata: bool = True
    output_password: str | None = field(default=None, repr=False)
    create_bookmarks: bool = True
    image_fit: ImagePageFit = ImagePageFit.FIT_A4


@dataclass(frozen=True)
class MergeResult:
    """Summary returned after a completed local merge."""

    output_path: Path
    total_pages: int
    output_size_bytes: int
    bookmarks_added: int
    metadata_stripped: bool
    encrypted: bool
