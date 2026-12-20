"""Core offline PDF processing, page-range parsing, and zero-trace settings."""

from .models import (
    ExportOptions,
    ImagePageFit,
    MergeResult,
    PageItem,
    SourceDocument,
    SourceKind,
)
from .page_ranges import PageRangeError, format_page_summary, parse_page_range
from .pdf_engine import (
    EncryptedPdfError,
    MergeCancelledError,
    PdfEngineError,
    UnsupportedFileError,
    WrongPasswordError,
    inspect_source,
    is_supported_file,
    merge_pages,
    render_page_rgba,
)
from .privacy_settings import (
    ALLOWED_PALETTES,
    ALLOWED_THEMES,
    AppPreferences,
    default_preferences_path,
    load_preferences,
    save_preferences,
)

__all__ = [
    "ALLOWED_PALETTES",
    "ALLOWED_THEMES",
    "AppPreferences",
    "EncryptedPdfError",
    "ExportOptions",
    "ImagePageFit",
    "MergeCancelledError",
    "MergeResult",
    "PageItem",
    "PageRangeError",
    "PdfEngineError",
    "SourceDocument",
    "SourceKind",
    "UnsupportedFileError",
    "WrongPasswordError",
    "default_preferences_path",
    "format_page_summary",
    "inspect_source",
    "is_supported_file",
    "load_preferences",
    "merge_pages",
    "parse_page_range",
    "render_page_rgba",
    "save_preferences",
]
