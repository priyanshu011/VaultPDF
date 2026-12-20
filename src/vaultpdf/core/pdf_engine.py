"""Offline, strictly in-memory PDF & image inspection, rendering, and merging."""

from __future__ import annotations

from contextlib import ExitStack
import io
from pathlib import Path
import threading
from typing import Callable
from uuid import uuid4

from PIL import Image, ImageOps
from pypdf import PageObject, PasswordType, PdfReader, PdfWriter, Transformation
import pypdfium2 as pdfium

from .models import (
    ExportOptions,
    ImagePageFit,
    MergeResult,
    PageItem,
    SourceDocument,
    SourceKind,
)

PDF_EXTENSIONS: frozenset[str] = frozenset({".pdf"})
IMAGE_EXTENSIONS: frozenset[str] = frozenset(
    {".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".bmp"}
)
SUPPORTED_EXTENSIONS: frozenset[str] = PDF_EXTENSIONS | IMAGE_EXTENSIONS

A4_PT: tuple[float, float] = (595.28, 841.89)
LETTER_PT: tuple[float, float] = (612.0, 792.0)
DEFAULT_IMAGE_DPI: float = 150.0


class PdfEngineError(Exception):
    """Base error for local PDF/image inspection and merging failures."""


class UnsupportedFileError(PdfEngineError):
    """Raised when an input file extension is not a supported PDF or image."""


class EncryptedPdfError(PdfEngineError):
    """Raised when a PDF requires a password before pages can be read."""


class WrongPasswordError(PdfEngineError):
    """Raised when a provided password fails to decrypt an encrypted PDF."""


class MergeCancelledError(PdfEngineError):
    """Raised when an active merge is cancelled by the user."""


def is_supported_file(path: Path) -> bool:
    """Return True if path has a supported PDF or image suffix."""
    return path.suffix.lower() in SUPPORTED_EXTENSIONS


def inspect_source(
    path: Path,
    password: str | None = None,
    source_id: str | None = None,
    accent_index: int = 0,
) -> SourceDocument:
    """Inspect a local PDF or image file and return its SourceDocument metadata.

    Raises EncryptedPdfError if an encrypted PDF needs a password, or
    WrongPasswordError if the supplied password is incorrect.
    """
    resolved = Path(path)
    if not resolved.exists() or not resolved.is_file():
        raise PdfEngineError(f"File not found: {resolved}")

    ext = resolved.suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise UnsupportedFileError(f"Unsupported file format: {resolved.name}")

    doc_id = source_id or uuid4().hex
    size_bytes = resolved.stat().st_size

    if ext in PDF_EXTENSIONS:
        return _inspect_pdf(resolved, doc_id, size_bytes, password, accent_index)
    return _inspect_image(resolved, doc_id, size_bytes, accent_index)


def _inspect_pdf(
    path: Path,
    doc_id: str,
    size_bytes: int,
    password: str | None,
    accent_index: int,
) -> SourceDocument:
    try:
        with path.open("rb") as fh:
            reader = PdfReader(fh, strict=False)
            is_encrypted = bool(reader.is_encrypted)
            unlocked_pw: str | None = None

            if is_encrypted:
                if password is None:
                    res = reader.decrypt("")
                    if res == PasswordType.NOT_DECRYPTED:
                        raise EncryptedPdfError(f"'{path.name}' is password-protected.")
                    unlocked_pw = ""
                else:
                    res = reader.decrypt(password)
                    if res == PasswordType.NOT_DECRYPTED:
                        raise WrongPasswordError(f"Incorrect password for '{path.name}'.")
                    unlocked_pw = password

            total_pages = len(reader.pages)
            if total_pages <= 0:
                raise PdfEngineError(f"'{path.name}' contains no pages.")

            page_sizes: list[tuple[float, float]] = []
            for page in reader.pages:
                w = float(page.mediabox.width)
                h = float(page.mediabox.height)
                rot = int(page.rotation or 0) % 360
                if rot in (90, 270):
                    w, h = h, w
                page_sizes.append((max(1.0, w), max(1.0, h)))
    except PdfEngineError:
        raise
    except Exception as exc:
        raise PdfEngineError(f"Unable to read PDF '{path.name}': {exc}") from exc

    return SourceDocument(
        id=doc_id,
        path=path,
        display_name=path.name,
        kind=SourceKind.PDF,
        total_pages=total_pages,
        is_encrypted=is_encrypted,
        password=unlocked_pw,
        page_range_expr="all",
        page_sizes_pt=page_sizes,
        accent_index=accent_index,
        size_bytes=size_bytes,
    )


def _inspect_image(
    path: Path,
    doc_id: str,
    size_bytes: int,
    accent_index: int,
) -> SourceDocument:
    try:
        with Image.open(path) as img:
            n_frames = max(1, int(getattr(img, "n_frames", 1)))
            page_sizes: list[tuple[float, float]] = []
            for idx in range(n_frames):
                if n_frames > 1:
                    img.seek(idx)
                transposed = ImageOps.exif_transpose(img)
                dpi_x, dpi_y = _extract_dpi(transposed)
                w_pt = max(1.0, transposed.width * 72.0 / dpi_x)
                h_pt = max(1.0, transposed.height * 72.0 / dpi_y)
                page_sizes.append((w_pt, h_pt))
    except Exception as exc:
        raise PdfEngineError(f"Unable to read image '{path.name}': {exc}") from exc

    return SourceDocument(
        id=doc_id,
        path=path,
        display_name=path.name,
        kind=SourceKind.IMAGE,
        total_pages=len(page_sizes),
        is_encrypted=False,
        password=None,
        page_range_expr="all",
        page_sizes_pt=page_sizes,
        accent_index=accent_index,
        size_bytes=size_bytes,
    )


def _extract_dpi(img: Image.Image) -> tuple[float, float]:
    raw_dpi = img.info.get("dpi")
    if isinstance(raw_dpi, (tuple, list)) and len(raw_dpi) >= 2:
        try:
            dx = float(raw_dpi[0])
            dy = float(raw_dpi[1])
            if 10.0 <= dx <= 2400.0 and 10.0 <= dy <= 2400.0:
                return (dx, dy)
        except (TypeError, ValueError):
            pass
    return (DEFAULT_IMAGE_DPI, DEFAULT_IMAGE_DPI)


def render_page_rgba(
    source: SourceDocument,
    page_index: int,
    rotation_deg: int = 0,
    max_px: int = 360,
) -> tuple[bytes, int, int]:
    """Render a single page to RGBA bytes strictly in RAM (zero disk cache)."""
    if source.is_locked:
        raise EncryptedPdfError(f"'{source.display_name}' must be unlocked before preview.")

    if source.kind == SourceKind.PDF:
        return _render_pdf_page_rgba(source, page_index, rotation_deg, max_px)
    return _render_image_page_rgba(source, page_index, rotation_deg, max_px)


def _render_pdf_page_rgba(
    source: SourceDocument,
    page_index: int,
    rotation_deg: int,
    max_px: int,
) -> tuple[bytes, int, int]:
    doc = pdfium.PdfDocument(str(source.path), password=source.password)
    try:
        page = doc[page_index]
        try:
            w_pt, h_pt = page.get_size()
            longest = max(float(w_pt), float(h_pt), 1.0)
            scale = max(0.15, min(6.0, float(max_px) / longest))
            bitmap = page.render(scale=scale, rotation=rotation_deg % 360)
            pil_img = bitmap.to_pil().convert("RGBA")
            return pil_img.tobytes("raw", "RGBA"), pil_img.width, pil_img.height
        finally:
            page.close()
    finally:
        doc.close()


def _render_image_page_rgba(
    source: SourceDocument,
    page_index: int,
    rotation_deg: int,
    max_px: int,
) -> tuple[bytes, int, int]:
    with Image.open(source.path) as raw_img:
        if source.total_pages > 1:
            raw_img.seek(page_index)
        img = ImageOps.exif_transpose(raw_img).convert("RGBA")
        rot = rotation_deg % 360
        if rot == 90:
            img = img.transpose(Image.Transpose.ROTATE_270)
        elif rot == 180:
            img = img.transpose(Image.Transpose.ROTATE_180)
        elif rot == 270:
            img = img.transpose(Image.Transpose.ROTATE_90)
        img.thumbnail((max_px, max_px), Image.Resampling.LANCZOS)
        return img.tobytes("raw", "RGBA"), img.width, img.height


def merge_pages(
    sources: dict[str, SourceDocument],
    pages: list[PageItem],
    options: ExportOptions,
    progress_cb: Callable[[int, int], None] | None = None,
    cancel_event: threading.Event | None = None,
) -> MergeResult:
    """Merge selected PageItems in order into a local PDF strictly in memory before saving."""
    if not pages:
        raise PdfEngineError("No pages selected to merge.")

    for item in pages:
        src = sources.get(item.source_id)
        if src is None:
            raise PdfEngineError(f"Missing source document for page {item.uid}.")
        if src.is_locked:
            raise EncryptedPdfError(f"'{src.display_name}' must be unlocked before merging.")

    first_pdf_size = _find_first_pdf_size(sources, pages)
    writer = PdfWriter()
    bookmarks_added = 0
    prev_source_id: str | None = None
    total = len(pages)

    with ExitStack() as stack:
        pdf_readers: dict[str, PdfReader] = {}
        for idx, item in enumerate(pages):
            if cancel_event is not None and cancel_event.is_set():
                raise MergeCancelledError("Merge cancelled.")

            src = sources[item.source_id]
            if src.kind == SourceKind.PDF:
                reader = pdf_readers.get(src.id)
                if reader is None:
                    fh = stack.enter_context(src.path.open("rb"))
                    reader = PdfReader(fh, strict=False)
                    if reader.is_encrypted:
                        pw = src.password if src.password is not None else ""
                        if reader.decrypt(pw) == PasswordType.NOT_DECRYPTED:
                            raise EncryptedPdfError(
                                f"Unable to decrypt '{src.display_name}' during merge."
                            )
                    pdf_readers[src.id] = reader
                page_obj = writer.add_page(reader.pages[item.source_page_index])
            else:
                page_obj = _build_image_pdf_page(
                    src=src,
                    page_index=item.source_page_index,
                    image_fit=options.image_fit,
                    first_pdf_size=first_pdf_size,
                )
                page_obj = writer.add_page(page_obj)

            rot = item.rotation_deg % 360
            if rot != 0:
                page_obj.rotate(rot)

            if options.create_bookmarks and src.id != prev_source_id:
                writer.add_outline_item(title=src.display_name, page_number=idx)
                bookmarks_added += 1
            prev_source_id = src.id

            if progress_cb is not None:
                progress_cb(idx + 1, total)

        if options.strip_metadata:
            _scrub_writer_metadata(writer)

        encrypted = bool(options.output_password)
        if options.output_password:
            writer.encrypt(options.output_password, algorithm="AES-256")

        out_buffer = io.BytesIO()
        writer.write(out_buffer)
        output_bytes = out_buffer.getvalue()

    target_path = Path(options.output_path)
    target_path.parent.mkdir(parents=True, exist_ok=True)
    target_path.write_bytes(output_bytes)

    return MergeResult(
        output_path=target_path,
        total_pages=total,
        output_size_bytes=len(output_bytes),
        bookmarks_added=bookmarks_added,
        metadata_stripped=options.strip_metadata,
        encrypted=encrypted,
    )


def _find_first_pdf_size(
    sources: dict[str, SourceDocument],
    pages: list[PageItem],
) -> tuple[float, float]:
    for item in pages:
        src = sources.get(item.source_id)
        if src is not None and src.kind == SourceKind.PDF:
            return src.page_size_pt(item.source_page_index)
    return A4_PT


def _build_image_pdf_page(
    src: SourceDocument,
    page_index: int,
    image_fit: ImagePageFit,
    first_pdf_size: tuple[float, float],
) -> PageObject:
    with Image.open(src.path) as raw_img:
        if src.total_pages > 1:
            raw_img.seek(page_index)
        img = ImageOps.exif_transpose(raw_img)
        dpi_x, dpi_y = _extract_dpi(img)
        rgb = _flatten_to_rgb(img)

    img_buf = io.BytesIO()
    if image_fit == ImagePageFit.ORIGINAL_DPI:
        avg_dpi = (dpi_x + dpi_y) / 2.0
        rgb.save(img_buf, format="PDF", resolution=avg_dpi)
        img_buf.seek(0)
        return PdfReader(img_buf).pages[0]

    rgb.save(img_buf, format="PDF", resolution=72.0)
    img_buf.seek(0)
    img_page = PdfReader(img_buf).pages[0]
    img_w = float(img_page.mediabox.width)
    img_h = float(img_page.mediabox.height)

    target_w, target_h = _resolve_target_canvas(
        image_fit=image_fit,
        img_w=img_w,
        img_h=img_h,
        first_pdf_size=first_pdf_size,
    )

    scale = min(target_w / max(1.0, img_w), target_h / max(1.0, img_h))
    dx = (target_w - img_w * scale) / 2.0
    dy = (target_h - img_h * scale) / 2.0

    canvas = PageObject.create_blank_page(width=target_w, height=target_h)
    canvas.merge_transformed_page(
        img_page,
        Transformation().scale(scale, scale).translate(dx, dy),
    )
    return canvas


def _flatten_to_rgb(img: Image.Image) -> Image.Image:
    if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
        rgba = img.convert("RGBA")
        bg = Image.new("RGB", rgba.size, (255, 255, 255))
        bg.paste(rgba, mask=rgba.split()[3])
        return bg
    if img.mode != "RGB":
        return img.convert("RGB")
    return img.copy()


def _resolve_target_canvas(
    image_fit: ImagePageFit,
    img_w: float,
    img_h: float,
    first_pdf_size: tuple[float, float],
) -> tuple[float, float]:
    if image_fit == ImagePageFit.FIT_A4:
        base_w, base_h = A4_PT
        return (base_h, base_w) if img_w > img_h else (base_w, base_h)
    if image_fit == ImagePageFit.FIT_LETTER:
        base_w, base_h = LETTER_PT
        return (base_h, base_w) if img_w > img_h else (base_w, base_h)
    return first_pdf_size


def _scrub_writer_metadata(writer: PdfWriter) -> None:
    """Remove /Info dictionary entries and root XMP /Metadata stream."""
    writer.add_metadata({})
    if getattr(writer, "_info", None) is not None:
        writer._info.clear()
    writer._root_object.pop("/Metadata", None)
