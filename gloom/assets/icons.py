"""Small, locally drawn line icons for Gloom's UI (no external assets).

Icons are painted with QPainter from simple vector primitives so the browser
does not depend on system icon themes or network resources. Every icon is
returned as a QIcon containing 1x and 2x pixmaps.
"""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap

from gloom.assets.brand import gloom_brand_image

_GLOOM_PIXMAP_CACHE: dict[tuple[int, int], Any] = {}


def _draw(name: str, painter: QPainter) -> None:
    """Draw a 24x24 logical-unit icon with the current pen."""
    if name == "back":
        painter.drawPolyline([QPointF(15, 5), QPointF(8, 12), QPointF(15, 19)])
    elif name == "forward":
        painter.drawPolyline([QPointF(9, 5), QPointF(16, 12), QPointF(9, 19)])
    elif name == "plus":
        painter.drawLine(QPointF(12, 4), QPointF(12, 20))
        painter.drawLine(QPointF(4, 12), QPointF(20, 12))
    elif name == "reload":
        painter.drawArc(QRectF(5, 5, 14, 14), 55 * 16, 280 * 16)
        painter.drawLine(QPointF(13.5, 4.5), QPointF(18.5, 5.5))
        painter.drawLine(QPointF(18.5, 5.5), QPointF(17.5, 10.5))
    elif name == "home":
        painter.drawPolyline([QPointF(3, 11), QPointF(12, 3.5), QPointF(21, 11)])
        painter.drawPolyline(
            [QPointF(5.5, 10), QPointF(5.5, 20), QPointF(18.5, 20), QPointF(18.5, 10)]
        )
        painter.drawRect(QRectF(10, 14, 4, 6))
    elif name == "bookmark":
        path = QPainterPath()
        path.moveTo(6, 4)
        path.lineTo(18, 4)
        path.lineTo(18, 20)
        path.lineTo(12, 15.5)
        path.lineTo(6, 20)
        path.closeSubpath()
        painter.drawPath(path)
    elif name == "bookmarks":
        for y in (7, 12, 17):
            painter.drawLine(QPointF(8, y), QPointF(20, y))
            painter.drawPoint(QPointF(4, y))
    elif name == "settings":
        painter.save()
        painter.translate(12, 12)
        for i in range(8):
            painter.save()
            painter.rotate(i * 45)
            painter.drawLine(QPointF(0, -6.5), QPointF(0, -10))
            painter.restore()
        painter.restore()
        painter.drawEllipse(QPointF(12, 12), 6.0, 6.0)
        painter.drawEllipse(QPointF(12, 12), 2.2, 2.2)
    elif name == "close":
        painter.drawLine(QPointF(6, 6), QPointF(18, 18))
        painter.drawLine(QPointF(18, 6), QPointF(6, 18))
    elif name == "stop":
        painter.drawRect(QRectF(7, 7, 10, 10))
    elif name == "document":
        painter.drawPolyline(
            [QPointF(6, 3.5), QPointF(14, 3.5), QPointF(18.5, 8), QPointF(18.5, 20.5), QPointF(6, 20.5), QPointF(6, 3.5)]
        )
        painter.drawLine(QPointF(14, 3.5), QPointF(14, 8))
        painter.drawLine(QPointF(14, 8), QPointF(18.5, 8))
        painter.drawLine(QPointF(9, 12.5), QPointF(15.5, 12.5))
        painter.drawLine(QPointF(9, 16), QPointF(15.5, 16))
    elif name == "search":
        painter.drawEllipse(QPointF(10.5, 10.5), 6.0, 6.0)
        painter.drawLine(QPointF(15, 15), QPointF(20, 20))
    elif name == "palette":
        painter.drawEllipse(QPointF(12, 12), 8.5, 8.5)
        painter.drawPoint(QPointF(8.5, 10))
        painter.drawPoint(QPointF(12, 7.5))
        painter.drawPoint(QPointF(15.5, 10))
        painter.drawPoint(QPointF(13.5, 15))
    elif name == "globe":
        painter.drawEllipse(QPointF(12, 12), 8.5, 8.5)
        painter.drawEllipse(QPointF(12, 12), 4.0, 8.5)
        painter.drawLine(QPointF(3.5, 12), QPointF(20.5, 12))
    elif name == "history":
        painter.drawEllipse(QPointF(12, 12), 8.5, 8.5)
        painter.drawLine(QPointF(12, 7), QPointF(12, 12))
        painter.drawLine(QPointF(12, 12), QPointF(15.5, 14))
    elif name == "download":
        painter.drawLine(QPointF(12, 3.5), QPointF(12, 14.5))
        painter.drawPolyline([QPointF(7.5, 10.5), QPointF(12, 15), QPointF(16.5, 10.5)])
        painter.drawPolyline(
            [QPointF(4.5, 15), QPointF(4.5, 19.5), QPointF(19.5, 19.5), QPointF(19.5, 15)]
        )
    elif name == "gamepad":
        painter.drawRoundedRect(QRectF(3.5, 7.5, 17, 9.5), 4.0, 4.0)
        painter.drawLine(QPointF(8, 10.5), QPointF(8, 14))
        painter.drawLine(QPointF(6.2, 12.2), QPointF(9.8, 12.2))
        painter.drawPoint(QPointF(15.5, 11.5))
        painter.drawPoint(QPointF(17.2, 13.2))
    elif name == "bolt":
        painter.drawPolyline(
            [
                QPointF(13.5, 3.5),
                QPointF(6.5, 13),
                QPointF(11.5, 13),
                QPointF(10.5, 20.5),
                QPointF(17.5, 11),
                QPointF(12.5, 11),
            ]
        )
    elif name == "window":
        painter.drawRoundedRect(QRectF(4, 5, 16, 14), 2.5, 2.5)
        painter.drawLine(QPointF(4.5, 9.5), QPointF(19.5, 9.5))
        painter.drawLine(QPointF(7, 7.3), QPointF(7.2, 7.3))
        painter.drawPoint(QPointF(10, 7.3))
    elif name == "briefcase":
        painter.drawRoundedRect(QRectF(3.5, 8, 17, 11), 2.5, 2.5)
        painter.drawPolyline(
            [QPointF(8.5, 8), QPointF(8.5, 5.5), QPointF(15.5, 5.5), QPointF(15.5, 8)]
        )
        painter.drawLine(QPointF(3.5, 13), QPointF(20.5, 13))
    elif name == "pin":
        painter.drawLine(QPointF(9, 4), QPointF(15, 4))
        painter.drawLine(QPointF(10, 4), QPointF(10, 12))
        painter.drawLine(QPointF(14, 4), QPointF(14, 12))
        painter.drawLine(QPointF(7, 12), QPointF(17, 12))
        painter.drawLine(QPointF(12, 12), QPointF(12, 20.5))
    elif name == "puzzle":
        path = QPainterPath()
        path.addRoundedRect(QRectF(4, 6, 16, 14), 2.5, 2.5)
        path.addEllipse(QPointF(12, 6), 2.6, 2.6)
        path.addEllipse(QPointF(20, 12), 2.4, 2.4)
        path.addEllipse(QPointF(8, 20), 0.1, 0.1)
        painter.drawRoundedRect(QRectF(4.5, 8.5, 15, 11.5), 2.5, 2.5)
        painter.drawEllipse(QPointF(12, 8.5), 2.4, 2.4)
        painter.drawEllipse(QPointF(19.5, 14), 2.2, 2.2)
    elif name == "shield":
        path = QPainterPath()
        path.moveTo(12, 3)
        path.lineTo(19, 6)
        path.lineTo(19, 12)
        path.cubicTo(19, 16.5, 15.8, 19.5, 12, 21)
        path.cubicTo(8.2, 19.5, 5, 16.5, 5, 12)
        path.lineTo(5, 6)
        path.closeSubpath()
        painter.drawPath(path)
    # "lightning" style brand mark is drawn as a filled path by caller if needed.


def make_pixmap(name: str, color: str = "#e8e8ef", size: int = 20, scale: int = 1) -> Any:
    """Paint one icon into a QPixmap (returns an empty QPixmap on failure)."""
    scale = scale if isinstance(scale, int) and scale >= 1 else 1
    try:
        px_size = int(size) * scale
        pixmap = QPixmap(px_size, px_size)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            painter.scale(px_size / 24.0, px_size / 24.0)
            pen = QPen(QColor(color))
            pen.setWidthF(2.0)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            _draw(name, painter)
        finally:
            painter.end()
        if scale > 1:
            try:
                pixmap.setDevicePixelRatio(float(scale))
            except Exception:
                pass
        return pixmap
    except Exception:
        return QPixmap()


def make_icon(name: str, color: str = "#e8e8ef", size: int = 20) -> Any:
    """Create a QIcon painted in *color* at 1x/2x sizes.

    Returns an empty QIcon if Qt painting fails for any reason so a missing
    icon can never break startup.
    """
    try:
        icon = QIcon()
        for scale in (1, 2):
            icon.addPixmap(make_pixmap(name, color, size, scale))
        return icon
    except Exception:
        return QIcon()


def _gloom_icon_source() -> Any:
    """Load and cache the bundled transparent Gloom brand PNG."""
    return gloom_brand_image()


def make_gloom_pixmap(size: int = 64, scale: int = 1) -> Any:
    """Return the bundled Gloom brand icon as a smooth transparent QPixmap.

    ``size`` is the logical edge in pixels; ``scale`` builds HiDPI pixmaps with
    a matching devicePixelRatio. Returns a null QPixmap if the asset is absent
    so callers can fall back safely without ever blocking startup.
    """
    try:
        logical = max(8, int(size))
        scale = scale if isinstance(scale, int) and scale >= 1 else 1
        key = (logical, scale)
        if key in _GLOOM_PIXMAP_CACHE:
            return _GLOOM_PIXMAP_CACHE[key]
        source = _gloom_icon_source()
        if source is None:
            pixmap = QPixmap()
        else:
            physical = logical * scale
            scaled = source.scaled(
                physical,
                physical,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            pixmap = QPixmap.fromImage(scaled)
            if scale > 1 and not pixmap.isNull():
                pixmap.setDevicePixelRatio(float(scale))
        _GLOOM_PIXMAP_CACHE[key] = pixmap
        return pixmap
    except Exception:
        return QPixmap()


def make_gloom_icon() -> QIcon:
    """Multi-size QIcon of the official bundled Gloom brand mark."""
    try:
        icon = QIcon()
        for size in (16, 24, 32, 48, 64, 128, 256):
            pixmap = make_gloom_pixmap(size, 1)
            if not pixmap.isNull():
                icon.addPixmap(pixmap)
        return icon
    except Exception:
        return QIcon()


def make_logo_pixmap(size: int, accent: str = "", accent2: str = "") -> Any:
    """Draw the Gloom brand logo as a static pixmap (null-safe).

    ``accent``/``accent2`` are kept for signature compatibility; the chosen
    brand mark is a self-contained monochrome asset. If the PNG is missing we
    fall back to the locally painted wraith mascot.
    """
    try:
        pixmap = make_gloom_pixmap(size, 1)
        if not pixmap.isNull():
            return pixmap
        from gloom.assets.avatar import make_avatar_pixmap

        return make_avatar_pixmap(size, accent, accent2, phase=0.55, hover=0.25)
    except Exception:
        return QPixmap()


__all__ = [
    "make_icon",
    "make_pixmap",
    "make_logo_pixmap",
    "make_gloom_pixmap",
    "make_gloom_icon",
]
