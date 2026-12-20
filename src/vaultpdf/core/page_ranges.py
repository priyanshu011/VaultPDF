"""Pure parser and validator for 1-based page range expressions."""

from __future__ import annotations


class PageRangeError(ValueError):
    """Raised when a user-provided page range string is invalid or out of bounds."""


def parse_page_range(expr: str, total_pages: int) -> list[int]:
    """Parse a 1-based page range expression into 0-based page indices.

    Supports ``"all"`` (or empty string), single pages (``"3"``), ascending ranges
    (``"1-3"``), and descending ranges (``"4-2"``), comma-separated in explicit order.
    """
    if total_pages <= 0:
        raise PageRangeError("Document has no pages.")

    cleaned = expr.strip()
    if not cleaned or cleaned.lower() == "all":
        return list(range(total_pages))

    indices: list[int] = []
    parts = cleaned.split(",")
    for raw_part in parts:
        part = raw_part.strip()
        if not part:
            raise PageRangeError("Empty segment in page range (check stray commas).")

        if "-" in part:
            bounds = part.split("-")
            if len(bounds) != 2 or not bounds[0].strip() or not bounds[1].strip():
                raise PageRangeError(f"Invalid range segment '{part}'. Expected 'start-end'.")
            start = _parse_positive_int(bounds[0].strip(), part)
            end = _parse_positive_int(bounds[1].strip(), part)
            _validate_bounds(start, total_pages)
            _validate_bounds(end, total_pages)
            step = 1 if start <= end else -1
            for page_num in range(start, end + step, step):
                indices.append(page_num - 1)
        else:
            page_num = _parse_positive_int(part, part)
            _validate_bounds(page_num, total_pages)
            indices.append(page_num - 1)

    return indices


def _parse_positive_int(token: str, segment: str) -> int:
    if not token.isdigit():
        raise PageRangeError(f"Invalid page number '{token}' in '{segment}'.")
    value = int(token)
    if value < 1:
        raise PageRangeError("Page numbers must be 1 or greater.")
    return value


def _validate_bounds(page_num: int, total_pages: int) -> None:
    if page_num > total_pages:
        raise PageRangeError(
            f"Page {page_num} exceeds document page count ({total_pages})."
        )


def format_page_summary(selected_count: int, total_pages: int) -> str:
    """Format a concise human-readable summary of active pages."""
    if selected_count == total_pages:
        noun = "page" if total_pages == 1 else "pages"
        return f"All {total_pages} {noun}"
    noun = "page" if total_pages == 1 else "pages"
    return f"{selected_count} of {total_pages} {noun}"
