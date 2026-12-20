"""Crisp Material-inspired vector icons painted dynamically for any M3 color token."""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap


def make_icon(name: str, color_hex: str, size: int = 20) -> QIcon:
    """Render a crisp 2x-oversampled QIcon for the given icon name and hex color."""
    scale = 2
    px = size * scale
    pm = QPixmap(px, px)
    pm.fill(Qt.GlobalColor.transparent)
    pm.setDevicePixelRatio(scale)

    painter = QPainter(pm)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    color = QColor(color_hex)
    pen = QPen(color, 1.85, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)

    s = float(size)
    m = s * 0.2

    if name == "add":
        c = s / 2.0
        painter.drawLine(QPointF(c, m), QPointF(c, s - m))
        painter.drawLine(QPointF(m, c), QPointF(s - m, c))
    elif name == "undo":
        painter.drawArc(QRectF(s * 0.24, s * 0.34, s * 0.56, s * 0.44), 0 * 16, 150 * 16)
        painter.drawLine(QPointF(s * 0.24, s * 0.46), QPointF(s * 0.24, s * 0.24))
        painter.drawLine(QPointF(s * 0.24, s * 0.46), QPointF(s * 0.44, s * 0.46))
    elif name == "redo":
        painter.drawArc(QRectF(s * 0.20, s * 0.34, s * 0.56, s * 0.44), 30 * 16, 150 * 16)
        painter.drawLine(QPointF(s * 0.76, s * 0.46), QPointF(s * 0.76, s * 0.24))
        painter.drawLine(QPointF(s * 0.76, s * 0.46), QPointF(s * 0.56, s * 0.46))
    elif name == "rotate_left":
        painter.drawArc(QRectF(s * 0.24, s * 0.24, s * 0.52, s * 0.52), 140 * 16, -245 * 16)
        painter.drawLine(QPointF(s * 0.26, s * 0.38), QPointF(s * 0.26, s * 0.18))
        painter.drawLine(QPointF(s * 0.26, s * 0.38), QPointF(s * 0.44, s * 0.38))
    elif name == "rotate_right":
        painter.drawArc(QRectF(s * 0.24, s * 0.24, s * 0.52, s * 0.52), 40 * 16, 245 * 16)
        painter.drawLine(QPointF(s * 0.74, s * 0.38), QPointF(s * 0.74, s * 0.18))
        painter.drawLine(QPointF(s * 0.74, s * 0.38), QPointF(s * 0.56, s * 0.38))
    elif name == "delete":
        painter.drawLine(QPointF(s * 0.24, s * 0.28), QPointF(s * 0.76, s * 0.28))
        painter.drawLine(QPointF(s * 0.40, s * 0.28), QPointF(s * 0.43, s * 0.19))
        painter.drawLine(QPointF(s * 0.43, s * 0.19), QPointF(s * 0.57, s * 0.19))
        painter.drawLine(QPointF(s * 0.57, s * 0.19), QPointF(s * 0.60, s * 0.28))
        painter.drawRoundedRect(QRectF(s * 0.30, s * 0.28, s * 0.40, s * 0.54), 2.5, 2.5)
        painter.drawLine(QPointF(s * 0.43, s * 0.41), QPointF(s * 0.43, s * 0.69))
        painter.drawLine(QPointF(s * 0.57, s * 0.41), QPointF(s * 0.57, s * 0.69))
    elif name == "preview":
        painter.drawEllipse(QRectF(s * 0.20, s * 0.20, s * 0.44, s * 0.44))
        painter.drawLine(QPointF(s * 0.58, s * 0.58), QPointF(s * 0.80, s * 0.80))
    elif name == "up":
        painter.drawLine(QPointF(s * 0.26, s * 0.62), QPointF(s * 0.50, s * 0.36))
        painter.drawLine(QPointF(s * 0.50, s * 0.36), QPointF(s * 0.74, s * 0.62))
    elif name == "down":
        painter.drawLine(QPointF(s * 0.26, s * 0.38), QPointF(s * 0.50, s * 0.64))
        painter.drawLine(QPointF(s * 0.50, s * 0.64), QPointF(s * 0.74, s * 0.38))
    elif name == "left":
        painter.drawLine(QPointF(s * 0.62, s * 0.24), QPointF(s * 0.36, s * 0.50))
        painter.drawLine(QPointF(s * 0.36, s * 0.50), QPointF(s * 0.62, s * 0.76))
    elif name == "right":
        painter.drawLine(QPointF(s * 0.38, s * 0.24), QPointF(s * 0.64, s * 0.50))
        painter.drawLine(QPointF(s * 0.64, s * 0.50), QPointF(s * 0.38, s * 0.76))
    elif name == "close":
        painter.drawLine(QPointF(s * 0.28, s * 0.28), QPointF(s * 0.72, s * 0.72))
        painter.drawLine(QPointF(s * 0.72, s * 0.28), QPointF(s * 0.28, s * 0.72))
    elif name == "shield":
        path = QPainterPath()
        path.moveTo(s * 0.50, s * 0.16)
        path.lineTo(s * 0.80, s * 0.27)
        path.lineTo(s * 0.80, s * 0.51)
        path.quadTo(s * 0.80, s * 0.74, s * 0.50, s * 0.86)
        path.quadTo(s * 0.20, s * 0.74, s * 0.20, s * 0.51)
        path.lineTo(s * 0.20, s * 0.27)
        path.closeSubpath()
        painter.drawPath(path)
        painter.drawLine(QPointF(s * 0.38, s * 0.51), QPointF(s * 0.47, s * 0.60))
        painter.drawLine(QPointF(s * 0.47, s * 0.60), QPointF(s * 0.64, s * 0.41))
    elif name == "lock":
        painter.drawRoundedRect(QRectF(s * 0.26, s * 0.46, s * 0.48, s * 0.36), 3.0, 3.0)
        painter.drawArc(QRectF(s * 0.34, s * 0.20, s * 0.32, s * 0.38), 0, 180 * 16)
        painter.drawLine(QPointF(s * 0.34, s * 0.39), QPointF(s * 0.34, s * 0.46))
        painter.drawLine(QPointF(s * 0.66, s * 0.39), QPointF(s * 0.66, s * 0.46))
    elif name == "palette":
        painter.drawArc(QRectF(s * 0.18, s * 0.18, s * 0.64, s * 0.64), 0, 360 * 16)
        painter.setBrush(color)
        for angle_deg in (40, 120, 200, 290):
            rad = math.radians(angle_deg)
            cx = s * 0.50 + math.cos(rad) * s * 0.17
            cy = s * 0.50 + math.sin(rad) * s * 0.17
            painter.drawEllipse(QPointF(cx, cy), s * 0.055, s * 0.055)
    elif name == "eye":
        path = QPainterPath()
        path.moveTo(s * 0.16, s * 0.50)
        path.quadTo(s * 0.50, s * 0.22, s * 0.84, s * 0.50)
        path.quadTo(s * 0.50, s * 0.78, s * 0.16, s * 0.50)
        painter.drawPath(path)
        painter.drawEllipse(QPointF(s * 0.50, s * 0.50), s * 0.10, s * 0.10)
    elif name == "clear":
        painter.drawRoundedRect(QRectF(s * 0.22, s * 0.24, s * 0.56, s * 0.56), 4.0, 4.0)
        painter.drawLine(QPointF(s * 0.37, s * 0.39), QPointF(s * 0.63, s * 0.65))
        painter.drawLine(QPointF(s * 0.63, s * 0.39), QPointF(s * 0.37, s * 0.65))
    elif name == "merge":
        painter.drawRoundedRect(QRectF(s * 0.20, s * 0.22, s * 0.36, s * 0.44), 3.0, 3.0)
        painter.drawRoundedRect(QRectF(s * 0.44, s * 0.34, s * 0.36, s * 0.44), 3.0, 3.0)

    painter.end()
    return QIcon(pm)
