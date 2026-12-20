"""Custom Material 3 controls with animated state layers, ripples, switches, and snackbars."""

from __future__ import annotations

from typing import Callable

from PySide6.QtCore import (
    QEasingCurve,
    QPointF,
    QPropertyAnimation,
    QRectF,
    QSize,
    Qt,
    QTimer,
    QVariantAnimation,
    Property,
    Signal,
)
from PySide6.QtGui import QColor, QFontMetrics, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QAbstractButton,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QToolButton,
    QWidget,
)

from ..theme import M3Tokens, mix_colors, resolve_tokens


class M3Button(QPushButton):
    """Material 3 button supporting filled, tonal, outlined, and text variants with ripple."""

    def __init__(
        self,
        text: str = "",
        variant: str = "filled",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(text, parent)
        self._variant = variant
        self._tokens: M3Tokens = resolve_tokens("light", "indigo")
        self._hover_ratio = 0.0
        self._ripple_progress = 0.0
        self._ripple_alpha = 0.0
        self._ripple_origin = QPointF(0.0, 0.0)
        self._hovered = False

        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(38)
        self.setSizePolicy(QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)

        self._hover_anim = QVariantAnimation(self)
        self._hover_anim.setDuration(140)
        self._hover_anim.valueChanged.connect(self._on_hover_step)

        self._ripple_anim = QVariantAnimation(self)
        self._ripple_anim.setDuration(320)
        self._ripple_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._ripple_anim.valueChanged.connect(self._on_ripple_step)

    def set_tokens(self, tokens: M3Tokens) -> None:
        """Apply updated Material 3 color tokens."""
        self._tokens = tokens
        self.update()

    def sizeHint(self) -> QSize:
        fm = QFontMetrics(self.font())
        text_w = fm.horizontalAdvance(self.text().replace("&", ""))
        icon_w = self.iconSize().width() + 8 if not self.icon().isNull() else 0
        pad_x = 40 if self._variant in ("filled", "tonal", "outlined") else 24
        return QSize(max(72, text_w + icon_w + pad_x), max(38, fm.height() + 18))

    def _on_hover_step(self, value: float) -> None:
        self._hover_ratio = float(value)
        self.update()

    def _on_ripple_step(self, value: float) -> None:
        progress = float(value)
        self._ripple_progress = progress
        self._ripple_alpha = max(0.0, 0.22 * (1.0 - progress))
        self.update()

    def enterEvent(self, event) -> None:  # noqa: N802
        self._hovered = True
        self._hover_anim.stop()
        self._hover_anim.setStartValue(self._hover_ratio)
        self._hover_anim.setEndValue(1.0)
        self._hover_anim.start()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._hovered = False
        self._hover_anim.stop()
        self._hover_anim.setStartValue(self._hover_ratio)
        self._hover_anim.setEndValue(0.0)
        self._hover_anim.start()
        super().leaveEvent(event)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if self.isEnabled() and event.button() == Qt.MouseButton.LeftButton:
            self._ripple_origin = QPointF(event.position())
            self._ripple_anim.stop()
            self._ripple_anim.setStartValue(0.0)
            self._ripple_anim.setEndValue(1.0)
            self._ripple_anim.start()
        super().mousePressEvent(event)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        radius = rect.height() / 2.0
        t = self._tokens

        enabled = self.isEnabled()
        if self._variant == "filled":
            bg_hex = t.primary if enabled else t.surface_container_highest
            fg_hex = t.on_primary if enabled else t.on_surface_variant
            border_hex = None
        elif self._variant == "tonal":
            bg_hex = t.secondary_container if enabled else t.surface_container_highest
            fg_hex = t.on_secondary_container if enabled else t.on_surface_variant
            border_hex = None
        elif self._variant == "outlined":
            bg_hex = t.surface
            fg_hex = t.primary if enabled else t.on_surface_variant
            border_hex = t.outline if enabled else t.outline_variant
        else:
            bg_hex = None
            fg_hex = t.primary if enabled else t.on_surface_variant
            border_hex = None

        path = QPainterPath()
        path.addRoundedRect(rect, radius, radius)

        if bg_hex is not None:
            fill = QColor(bg_hex)
            if enabled and self._hover_ratio > 0:
                fill = mix_colors(bg_hex, fg_hex, 0.08 * self._hover_ratio)
            if not enabled:
                fill.setAlpha(150)
            painter.fillPath(path, fill)
        elif enabled and self._hover_ratio > 0:
            tint = QColor(fg_hex)
            tint.setAlpha(round(20 * self._hover_ratio))
            painter.fillPath(path, tint)

        if enabled and self._ripple_alpha > 0.005:
            painter.save()
            painter.setClipPath(path)
            max_r = max(rect.width(), rect.height()) * 1.15
            ripple_color = QColor(fg_hex)
            ripple_color.setAlphaF(self._ripple_alpha)
            painter.setBrush(ripple_color)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(
                self._ripple_origin,
                max_r * self._ripple_progress,
                max_r * self._ripple_progress,
            )
            painter.restore()

        if border_hex is not None:
            painter.setPen(QPen(QColor(border_hex), 1.0))
            painter.drawPath(path)

        fg_color = QColor(fg_hex)
        if not enabled:
            fg_color.setAlpha(140)
        painter.setPen(fg_color)
        font = self.font()
        font.setWeight(font.Weight.DemiBold)
        painter.setFont(font)

        text_rect = rect
        if not self.icon().isNull():
            icon_sz = self.iconSize()
            fm = QFontMetrics(font)
            total_w = icon_sz.width() + 8 + fm.horizontalAdvance(self.text())
            start_x = rect.center().x() - total_w / 2.0
            icon_y = rect.center().y() - icon_sz.height() / 2.0
            self.icon().paint(
                painter,
                int(start_x),
                int(icon_y),
                icon_sz.width(),
                icon_sz.height(),
            )
            text_rect = QRectF(
                start_x + icon_sz.width() + 8,
                rect.top(),
                rect.right() - (start_x + icon_sz.width() + 8),
                rect.height(),
            )
            painter.drawText(text_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, self.text())
        else:
            painter.drawText(text_rect, Qt.AlignmentFlag.AlignCenter, self.text())

        painter.end()


class M3IconButton(QToolButton):
    """Circular Material 3 icon button supporting standard and tonal styles."""

    def __init__(
        self,
        variant: str = "standard",
        size: int = 36,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._variant = variant
        self._tokens: M3Tokens = resolve_tokens("light", "indigo")
        self._hovered = False
        self._pressed = False
        self.setFixedSize(size, size)
        self.setIconSize(QSize(round(size * 0.52), round(size * 0.52)))
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_tokens(self, tokens: M3Tokens) -> None:
        """Apply updated Material 3 color tokens."""
        self._tokens = tokens
        self.update()

    def enterEvent(self, event) -> None:  # noqa: N802
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._hovered = False
        self._pressed = False
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        self._pressed = True
        self.update()
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        self._pressed = False
        self.update()
        super().mouseReleaseEvent(event)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(1.0, 1.0, -1.0, -1.0)
        t = self._tokens

        if self._variant == "tonal":
            bg = QColor(t.secondary_container if self.isEnabled() else t.surface_container_highest)
            fg_hex = t.on_secondary_container
        elif self._variant == "filled":
            bg = QColor(t.primary if self.isEnabled() else t.surface_container_highest)
            fg_hex = t.on_primary
        else:
            bg = QColor(0, 0, 0, 0)
            fg_hex = t.on_surface_variant

        if self._variant != "standard":
            if self.isEnabled() and (self._hovered or self._pressed):
                bg = mix_colors(bg.name(), fg_hex, 0.14 if self._pressed else 0.08)
            painter.setBrush(bg)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(rect)
        elif self.isEnabled() and (self._hovered or self._pressed):
            tint = QColor(fg_hex)
            tint.setAlpha(32 if self._pressed else 20)
            painter.setBrush(tint)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(rect)

        if not self.icon().isNull():
            painter.setOpacity(1.0 if self.isEnabled() else 0.38)
            sz = self.iconSize()
            x = int((self.width() - sz.width()) / 2)
            y = int((self.height() - sz.height()) / 2)
            self.icon().paint(painter, x, y, sz.width(), sz.height())

        painter.end()


class M3Switch(QAbstractButton):
    """Animated Material 3 toggle switch with expanding thumb and optional check mark."""

    def __init__(self, checked: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setCheckable(True)
        self.setChecked(checked)
        self._tokens: M3Tokens = resolve_tokens("light", "indigo")
        self._pos = 1.0 if checked else 0.0
        self.setFixedSize(52, 32)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        self._anim = QPropertyAnimation(self, b"thumbPos", self)
        self._anim.setDuration(170)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.toggled.connect(self._animate_toggle)

    def _get_thumb_pos(self) -> float:
        return self._pos

    def _set_thumb_pos(self, val: float) -> None:
        self._pos = val
        self.update()

    thumbPos = Property(float, _get_thumb_pos, _set_thumb_pos)

    def set_tokens(self, tokens: M3Tokens) -> None:
        """Apply updated Material 3 color tokens."""
        self._tokens = tokens
        self.update()

    def _animate_toggle(self, checked: bool) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._pos)
        self._anim.setEndValue(1.0 if checked else 0.0)
        self._anim.start()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        t = self._tokens

        track_rect = QRectF(1.0, 1.0, self.width() - 2.0, self.height() - 2.0)
        track_radius = track_rect.height() / 2.0

        track_color = mix_colors(t.surface_container_highest, t.primary, self._pos)
        border_color = mix_colors(t.outline, t.primary, self._pos)

        painter.setBrush(track_color)
        painter.setPen(QPen(border_color, 1.8))
        painter.drawRoundedRect(track_rect, track_radius, track_radius)

        thumb_d = 16.0 + 8.0 * self._pos
        min_cx = 16.0
        max_cx = self.width() - 16.0
        cx = min_cx + (max_cx - min_cx) * self._pos
        cy = self.height() / 2.0

        thumb_color = mix_colors(t.outline, t.on_primary, self._pos)
        painter.setBrush(thumb_color)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QPointF(cx, cy), thumb_d / 2.0, thumb_d / 2.0)

        if self._pos > 0.65:
            check_pen = QPen(QColor(t.primary), 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
            painter.setPen(check_pen)
            painter.drawLine(QPointF(cx - 4.2, cy + 0.2), QPointF(cx - 1.2, cy + 3.2))
            painter.drawLine(QPointF(cx - 1.2, cy + 3.2), QPointF(cx + 4.4, cy - 3.0))

        painter.end()


class M3SegmentedControl(QWidget):
    """Material 3 pill segmented button group (e.g. System / Light / Dark)."""

    selectionChanged = Signal(str)

    def __init__(
        self,
        options: list[tuple[str, str]],
        selected: str,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._options = options
        self._selected = selected
        self._tokens: M3Tokens = resolve_tokens("light", "indigo")
        self._buttons: dict[str, QPushButton] = {}

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        for key, label in options:
            btn = QPushButton(label, self)
            btn.setCheckable(True)
            btn.setChecked(key == selected)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setFixedHeight(32)
            btn.clicked.connect(lambda _checked=False, k=key: self.set_selected(k, emit=True))
            self._buttons[key] = btn
            layout.addWidget(btn)

        self._apply_styles()

    def set_selected(self, key: str, emit: bool = False) -> None:
        """Select a segment by key."""
        if key not in self._buttons:
            return
        changed = self._selected != key
        self._selected = key
        for k, btn in self._buttons.items():
            btn.setChecked(k == key)
        self._apply_styles()
        if emit and changed:
            self.selectionChanged.emit(key)

    def set_tokens(self, tokens: M3Tokens) -> None:
        """Apply updated Material 3 color tokens."""
        self._tokens = tokens
        self._apply_styles()

    def _apply_styles(self) -> None:
        t = self._tokens
        count = len(self._options)
        for idx, (key, _label) in enumerate(self._options):
            btn = self._buttons[key]
            left_r = "16px" if idx == 0 else "0px"
            right_r = "16px" if idx == count - 1 else "0px"
            is_sel = key == self._selected
            bg = t.secondary_container if is_sel else t.surface_container_low
            fg = t.on_secondary_container if is_sel else t.on_surface_variant
            border_left = "1px" if idx == 0 else "0px"
            btn.setStyleSheet(
                f"""
                QPushButton {{
                    background-color: {bg};
                    color: {fg};
                    border: 1px solid {t.outline};
                    border-left-width: {border_left};
                    border-top-left-radius: {left_r};
                    border-bottom-left-radius: {left_r};
                    border-top-right-radius: {right_r};
                    border-bottom-right-radius: {right_r};
                    padding: 0 12px;
                    font-size: 12px;
                    font-weight: {'600' if is_sel else '500'};
                }}
                QPushButton:hover {{
                    background-color: {mix_colors(bg, fg, 0.08).name()};
                }}
                """
            )


class M3Snackbar(QFrame):
    """Floating Material 3 inverse-surface toast bar with optional action buttons."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._tokens = resolve_tokens("light", "indigo")
        self._actions: list[QPushButton] = []

        self.setVisible(False)
        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(18, 10, 14, 10)
        self._layout.setSpacing(10)

        self._label = QLabel("", self)
        self._label.setWordWrap(False)
        self._layout.addWidget(self._label, 1)

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.hide)

        self._apply_tokens()

    def set_tokens(self, tokens: M3Tokens) -> None:
        """Apply updated Material 3 color tokens."""
        self._tokens = tokens
        self._apply_tokens()

    def _apply_tokens(self) -> None:
        t = self._tokens
        self.setStyleSheet(
            f"""
            QFrame {{
                background-color: {t.inverse_surface};
                color: {t.inverse_on_surface};
                border-radius: 14px;
            }}
            QLabel {{
                color: {t.inverse_on_surface};
                font-size: 13px;
                font-weight: 500;
                background: transparent;
            }}
            QPushButton {{
                background: transparent;
                color: {t.inverse_primary};
                border: none;
                padding: 4px 10px;
                border-radius: 8px;
                font-size: 12px;
                font-weight: 600;
            }}
            QPushButton:hover {{
                background-color: rgba(255, 255, 255, 0.10);
            }}
            """
        )

    def show_message(
        self,
        text: str,
        actions: list[tuple[str, Callable[[], None]]] | None = None,
        duration_ms: int = 6500,
    ) -> None:
        """Display the snackbar above the bottom edge of its parent widget."""
        for btn in self._actions:
            self._layout.removeWidget(btn)
            btn.deleteLater()
        self._actions.clear()

        self._label.setText(text)
        for title, cb in actions or []:
            btn = QPushButton(title, self)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(cb)
            self._layout.addWidget(btn)
            self._actions.append(btn)

        self.adjustSize()
        self._reposition()
        self.setVisible(True)
        self.raise_()
        self._timer.start(duration_ms)

    def _reposition(self) -> None:
        parent = self.parentWidget()
        if parent is None:
            return
        max_w = max(280, parent.width() - 48)
        w = min(max_w, max(340, self.sizeHint().width()))
        h = max(48, self.sizeHint().height())
        x = max(16, (parent.width() - w) // 2)
        y = max(16, parent.height() - h - 20)
        self.setGeometry(x, y, w, h)
