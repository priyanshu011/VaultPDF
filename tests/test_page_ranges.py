"""Unit tests for 1-based page range parsing and validation."""

import pytest

from vaultpdf.core.page_ranges import PageRangeError, format_page_summary, parse_page_range


def test_parse_all_and_blank() -> None:
    assert parse_page_range("all", 4) == [0, 1, 2, 3]
    assert parse_page_range(" ALL ", 3) == [0, 1, 2]
    assert parse_page_range("", 2) == [0, 1]


def test_parse_single_and_ranges() -> None:
    assert parse_page_range("1-3, 5", 6) == [0, 1, 2, 4]
    assert parse_page_range("4-2, 1", 5) == [3, 2, 1, 0]
    assert parse_page_range("2, 2, 1", 3) == [1, 1, 0]


@pytest.mark.parametrize(
    "expr",
    [
        "0",
        "6",
        "1-6",
        "5-0",
        "abc",
        "1,,2",
        "1,",
        "1-",
        "-3",
        "1-2-3",
    ],
)
def test_invalid_expressions_raise(expr: str) -> None:
    with pytest.raises(PageRangeError):
        parse_page_range(expr, 5)


def test_zero_total_pages_raises() -> None:
    with pytest.raises(PageRangeError):
        parse_page_range("all", 0)


def test_format_page_summary() -> None:
    assert format_page_summary(5, 5) == "All 5 pages"
    assert format_page_summary(1, 1) == "All 1 page"
    assert format_page_summary(2, 5) == "2 of 5 pages"
