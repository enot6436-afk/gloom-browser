"""Local, dependency-free previews of bundled browser themes.

The preview is a tiny painted browser window (tab strip, toolbar, sidebar and
start-page wallpaper) built from the same palette/accent colors the real theme
uses. It lets settings and the setup wizard show a meaningful visual preview
instead of only a theme name.
"""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QRadialGradient,
)

from gloom.settings.themes import ThemePreset, get_theme_preset


def _color(value: Any, fallback: str) -> QColor:
    color = QColor(str(value)) if value is not None else QColor()
    if not color.isValid():
        color = QColor(fallback)
    return color


def _with_alpha(color: QColor, alpha: int) -> QColor:
    result = QColor(color)
    result.setAlpha(max(0, min(255, int(alpha))))
    return result


def _theme_colors(theme_id: Any, presets: dict[str, ThemePreset] | None = None) -> dict[str, str]:
    try:
        preset = get_theme_preset(theme_id, presets)
    except Exception:
        preset = None
    palette = dict(preset.palette) if preset is not None else {}
    tokens = dict(preset.accent_colors) if preset is not None else {}
    return {
        "bg": palette.get("window", "#0a0a0f"),
        "surface": palette.get("base", "#101017"),
        "card": palette.get("button", "#15151f"),
        "text": palette.get("window_text", "#f2f2f7"),
        "muted": tokens.get("link", "#8c8ca3"),
        "border": tokens.get("dim", "#252534"),
        "accent": tokens.get("accent", palette.get("highlight", "#ff2d55")),
        "accent2": tokens.get("accent2", "#ff7a3d"),
    }


def paint_theme_preview(
    painter: QPainter,
    rect: QRectF,
    theme_id: Any,
    presets: dict[str, ThemePreset] | None = None,
) -> None:
    """Paint a miniature browser window for *theme_id* into ``rect``."""
    colors = _theme_colors(theme_id, presets)
    bg = _color(colors["bg"], "#0a0a0f")
    surface = _color(colors["surface"], "#101017")
    card = _color(colors["card"], "#15151f")
    text = _color(colors["text"], "#f2f2f7")
    muted = _color(colors["muted"], "#8c8ca3")
    border = _color(colors["border"], "#252534")
    accent = _color(colors["accent"], "#ff2d55")
    accent2 = _color(colors["accent2"], "#ff7a3d")

    painter.save()
    try:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        radius = max(6.0, min(rect.width(), rect.height()) * 0.075)

        # Window body.
        body = QPainterPath()
        body.addRoundedRect(rect, radius, radius)
        painter.setClipPath(body)
        base = QLinearGradient(rect.topLeft(), rect.bottomRight())
        base.setColorAt(0.0, surface)
        base.setColorAt(0.45, bg)
        base.setColorAt(1.0, _with_alpha(card, 255))
        painter.fillRect(rect, base)

        # Sidebar rail.
        rail_w = rect.width() * 0.17
        rail = QRectF(rect.left(), rect.top(), rail_w, rect.height())
        painter.fillRect(rail, _with_alpha(card, 220))
        painter.setPen(QPen(_with_alpha(border, 220), 1))
        painter.drawLine(
            QPointF(rail.right(), rail.top() + 2),
            QPointF(rail.right(), rail.bottom() - 2),
        )
        dot_r = max(1.6, rail_w * 0.11)
        for i in range(3):
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(_with_alpha(accent if i == 0 else muted, 210 if i == 0 else 130))
            painter.drawEllipse(
                QPointF(rail.center().x(), rail.top() + rail.height() * (0.18 + i * 0.16)),
                dot_r,
                dot_r,
            )

        # Tab strip.
        tab_h = rect.height() * 0.16
        tabs = QRectF(rail.right() + 1, rect.top(), rect.width() - rail_w - 1, tab_h)
        painter.fillRect(tabs, _with_alpha(surface, 245))
        painter.setPen(QPen(_with_alpha(border, 190), 1))
        painter.drawLine(tabs.bottomLeft(), tabs.bottomRight())
        tab_w = min(tabs.width() * 0.42, rect.width() * 0.34)
        active = QRectF(tabs.left() + 2, tabs.top() + 2, tab_w, tab_h - 4)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(_with_alpha(card, 235))
        painter.drawRoundedRect(active, max(2.0, tab_h * 0.22), max(2.0, tab_h * 0.22))
        painter.setPen(QPen(accent, max(1.0, rect.height() * 0.012)))
        painter.drawLine(
            QPointF(active.left() + 3, active.top() + 1),
            QPointF(active.right() - 3, active.top() + 1),
        )
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(_with_alpha(text, 190))
        painter.drawRoundedRect(
            QRectF(active.left() + 4, active.center().y() - 1, active.width() * 0.52, 2),
            1,
            1,
        )
        painter.setBrush(_with_alpha(muted, 120))
        painter.drawRoundedRect(
            QRectF(active.right() + 4, active.center().y() - 1, tab_w * 0.35, 2),
            1,
            1,
        )

        # Toolbar.
        bar_top = tabs.bottom() + 1
        bar_h = rect.height() * 0.15
        bar = QRectF(tabs.left(), bar_top, tabs.width(), bar_h)
        painter.fillRect(bar, _with_alpha(surface, 230))
        painter.setPen(QPen(_with_alpha(border, 150), 1))
        painter.drawLine(bar.bottomLeft(), bar.bottomRight())
        for i in range(4):
            cx = bar.left() + bar.width() * (0.045 + i * 0.045)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(_with_alpha(text if i < 2 else muted, 160))
            painter.drawEllipse(QPointF(cx, bar.center().y()), dot_r * 0.72, dot_r * 0.72)
        address = QRectF(
            bar.left() + bar.width() * 0.28,
            bar.center().y() - bar_h * 0.24,
            bar.width() * 0.58,
            bar_h * 0.48,
        )
        painter.setPen(QPen(_with_alpha(border, 220), 1))
        painter.setBrush(_with_alpha(bg, 220))
        painter.drawRoundedRect(address, address.height() / 2, address.height() / 2)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(_with_alpha(muted, 150))
        painter.drawRoundedRect(
            QRectF(address.left() + 6, address.center().y() - 1, address.width() * 0.44, 2),
            1,
            1,
        )

        # Start-page wallpaper.
        content = QRectF(
            tabs.left(),
            bar.bottom() + 1,
            tabs.width(),
            rect.bottom() - bar.bottom() - 1,
        )
        painter.fillRect(content, bg)
        glow = QRadialGradient(
            QPointF(content.center().x(), content.top() + content.height() * 0.20),
            max(content.width(), content.height()) * 0.75,
        )
        glow.setColorAt(0.0, _with_alpha(accent, 110))
        glow.setColorAt(0.45, _with_alpha(accent2, 42))
        glow.setColorAt(1.0, _with_alpha(accent2, 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(glow)
        painter.drawRect(content)
        second = QRadialGradient(
            QPointF(content.right() - content.width() * 0.16, content.bottom()),
            content.width() * 0.55,
        )
        second.setColorAt(0.0, _with_alpha(accent2, 80))
        second.setColorAt(1.0, _with_alpha(accent2, 0))
        painter.setBrush(second)
        painter.drawRect(content)

        # Orbit rings + monogram in the wallpaper.
        ring = QRectF(
            content.center().x() - content.height() * 0.34,
            content.center().y() - content.height() * 0.34,
            content.height() * 0.68,
            content.height() * 0.68,
        )
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(_with_alpha(accent, 120), max(1.0, rect.height() * 0.008)))
        painter.drawEllipse(ring)
        painter.setPen(QPen(_with_alpha(accent2, 90), max(1.0, rect.height() * 0.006)))
        painter.drawEllipse(ring.adjusted(ring.width() * 0.12, ring.height() * 0.12, -ring.width() * 0.12, -ring.height() * 0.12))
        font = QFont("DejaVu Sans")
        font.setBold(True)
        font.setPixelSize(max(10, int(content.height() * 0.42)))
        painter.setFont(font)
        painter.setPen(_with_alpha(text, 210))
        painter.drawText(ring, Qt.AlignmentFlag.AlignCenter, "G")

        # Accent strip at the bottom.
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(_with_alpha(accent, 220))
        painter.drawRect(
            QRectF(rect.left(), rect.bottom() - max(1.5, rect.height() * 0.022), rect.width(), max(1.5, rect.height() * 0.022))
        )

        # Outer border.
        painter.setClipping(False)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(_with_alpha(border, 220), 1))
        painter.drawRoundedRect(rect.adjusted(0.5, 0.5, -0.5, -0.5), radius, radius)
    finally:
        painter.restore()


def theme_preview_pixmap(
    theme_id: Any,
    width: int = 240,
    height: int = 136,
    *,
    presets: dict[str, ThemePreset] | None = None,
    scale: int = 2,
) -> QPixmap:
    """Return a crisp preview pixmap for a theme (never raises)."""
    try:
        width = max(32, int(width))
        height = max(20, int(height))
        scale = scale if isinstance(scale, int) and scale >= 1 else 1
        pixmap = QPixmap(width * scale, height * scale)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        try:
            painter.scale(float(scale), float(scale))
            paint_theme_preview(painter, QRectF(0, 0, width, height), theme_id, presets)
        finally:
            painter.end()
        if scale > 1:
            pixmap.setDevicePixelRatio(float(scale))
        return pixmap
    except Exception:
        return QPixmap()


def theme_preview_icon(
    theme_id: Any,
    *,
    presets: dict[str, ThemePreset] | None = None,
) -> QIcon:
    """Small multi-size QIcon preview for combo boxes."""
    try:
        icon = QIcon()
        for width, height in ((44, 26), (88, 52)):
            pixmap = theme_preview_pixmap(theme_id, width, height, presets=presets, scale=1)
            if not pixmap.isNull():
                icon.addPixmap(pixmap)
        return icon
    except Exception:
        return QIcon()


__all__ = [
    "paint_theme_preview",
    "theme_preview_icon",
    "theme_preview_pixmap",
]
