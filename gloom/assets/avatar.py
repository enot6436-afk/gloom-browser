"""Gloom's animated mascot — a dark hooded wraith in a smoky sigil badge.

The mascot is drawn entirely with QPainter vector primitives so every frame is
crisp at any size and Gloom never depends on external image assets or the
network. Its design follows the name: a shadowed hooded figure with slanted
glowing eyes, tattered cloak wisps, a dim eclipse rim and drifting embers —
no cute faces, one coherent dark aesthetic. Accent colours come from the active
theme, so the wraith recolours with custom accents and built-in presets.
"""

from __future__ import annotations

import math
from typing import Any

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QConicalGradient,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPalette,
    QPen,
    QPixmap,
    QRadialGradient,
)

DEFAULT_ACCENT = "#ff2d55"
DEFAULT_ACCENT2 = "#ff7a3d"
AVATAR_QUIP_COUNT = 6

_TAU = math.pi * 2.0


def _clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    try:
        value = float(value)
    except Exception:
        return low
    if value != value:  # NaN
        return low
    return max(low, min(high, value))


def _color(value: Any, fallback: str) -> QColor:
    color = value if isinstance(value, QColor) else QColor(str(value))
    if not color.isValid():
        color = QColor(fallback)
    return color


def _with_alpha(color: QColor, alpha: int) -> QColor:
    result = QColor(color)
    result.setAlpha(max(0, min(255, int(alpha))))
    return result


def _mix(first: QColor, second: QColor, amount: float) -> QColor:
    amount = _clamp(amount)
    return QColor(
        int(first.red() + (second.red() - first.red()) * amount),
        int(first.green() + (second.green() - first.green()) * amount),
        int(first.blue() + (second.blue() - first.blue()) * amount),
        int(first.alpha() + (second.alpha() - first.alpha()) * amount),
    )


def _draw_ember(painter: QPainter, cx: float, cy: float, radius: float, color: QColor) -> None:
    """Paint a small four-pointed ember/spark (dark, sharp, not cartoonish)."""
    if radius <= 0.05 or color.alpha() <= 0:
        return
    path = QPainterPath()
    r = radius
    path.moveTo(cx, cy - r)
    path.lineTo(cx + r * 0.28, cy - r * 0.28)
    path.lineTo(cx + r, cy)
    path.lineTo(cx + r * 0.28, cy + r * 0.28)
    path.lineTo(cx, cy + r)
    path.lineTo(cx - r * 0.28, cy + r * 0.28)
    path.lineTo(cx - r, cy)
    path.lineTo(cx - r * 0.28, cy - r * 0.28)
    path.closeSubpath()
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(color)
    painter.drawPath(path)


def _cloak_path() -> QPainterPath:
    """Hooded, jagged-cloak silhouette in 100x100 coordinates."""
    path = QPainterPath()
    # Pointed hood crown, sloping over the shoulders.
    path.moveTo(50.0, 17.5)
    path.cubicTo(42.0, 21.0, 34.6, 27.6, 31.0, 38.0)
    path.cubicTo(27.2, 47.0, 25.0, 56.0, 23.4, 65.8)
    # Left tattered edge.
    path.lineTo(28.2, 62.4)
    path.lineTo(27.0, 73.8)
    path.lineTo(33.6, 69.2)
    path.lineTo(34.4, 80.4)
    path.lineTo(41.0, 74.2)
    path.lineTo(43.2, 83.2)
    path.lineTo(50.0, 76.8)
    # Right tattered edge.
    path.lineTo(56.8, 83.2)
    path.lineTo(59.0, 74.2)
    path.lineTo(65.6, 80.4)
    path.lineTo(66.4, 69.2)
    path.lineTo(73.0, 73.8)
    path.lineTo(71.8, 62.4)
    path.lineTo(76.6, 65.8)
    path.cubicTo(75.0, 56.0, 72.8, 47.0, 69.0, 38.0)
    path.cubicTo(65.4, 27.6, 58.0, 21.0, 50.0, 17.5)
    path.closeSubpath()
    return path


def _draw_eye(
    painter: QPainter,
    cx: float,
    cy: float,
    side: float,
    *,
    openness: float,
    glow: QColor,
    core: QColor,
    loading: bool,
    happy: bool,
    angle: float,
) -> None:
    """Paint one slanted, glowing wraith eye. ``side`` is -1 (left) or 1."""
    height = max(0.45, 5.6 * openness)
    slant = 2.1 * side

    # Outer glow pooled around the socket.
    halo = QRadialGradient(QPointF(cx, cy), 12.5)
    halo.setColorAt(0.0, _with_alpha(glow, 130))
    halo.setColorAt(0.45, _with_alpha(glow, 54))
    halo.setColorAt(1.0, _with_alpha(glow, 0))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(halo)
    painter.drawEllipse(QPointF(cx, cy), 12.5, 10.5)

    if happy:
        # Satisfied, narrowed crescent slit — still menacing, never cartoony.
        pen = QPen(_with_alpha(core, 245), 2.2)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        arc = QPainterPath()
        arc.moveTo(cx - 4.8, cy + 1.2)
        arc.quadTo(cx, cy - 3.2, cx + 4.8, cy + 1.2)
        painter.drawPath(arc)
        return

    if loading:
        # Sharp flicker while a page is loading.
        twitch = math.sin(angle * 3.0 + side) * 0.9
        cx += twitch
        height *= 1.0 + 0.15 * math.sin(angle * 5.0)
        if math.sin(angle * 7.0 + side * 1.7) > 0.86:
            height *= 0.38

    # Slanted almond/ember shape: inner corner dips, outer corner lifts.
    inner_x = cx - side * 4.9
    outer_x = cx + side * 5.1
    top_y = cy - height * 0.55
    bottom_y = cy + height * 0.55
    eye = QPainterPath()
    eye.moveTo(inner_x, cy + 1.5 - slant * 0.15)
    eye.quadTo(cx - side * 1.0, top_y - 1.5, outer_x, top_y - slant)
    eye.quadTo(cx + side * 1.2, bottom_y + 0.6, inner_x, cy + 1.5 - slant * 0.15)
    eye.closeSubpath()

    fill = QLinearGradient(cx, top_y, cx, bottom_y)
    fill.setColorAt(0.0, _mix(core, QColor("#ffffff"), 0.55))
    fill.setColorAt(0.55, core)
    fill.setColorAt(1.0, glow)
    painter.setPen(QPen(_with_alpha(glow, 190), 0.85))
    painter.setBrush(fill)
    painter.drawPath(eye)

    # Tiny dark slit pupil with a hot core spark.
    if height > 2.6:
        pupil = QPainterPath()
        pupil.addEllipse(QPointF(cx + side * 0.25, cy + 0.25), 0.95, max(1.1, height * 0.34))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#05060b"))
        painter.drawPath(pupil)
        painter.setBrush(_with_alpha(core, 235))
        painter.drawEllipse(QPointF(cx - side * 1.4, cy - height * 0.16), 0.55, 0.55)


def paint_avatar(
    painter: QPainter,
    rect: QRectF,
    accent: Any = DEFAULT_ACCENT,
    accent2: Any = DEFAULT_ACCENT2,
    *,
    phase: float = 0.0,
    blink: float = 0.0,
    look_x: float = 0.0,
    look_y: float = 0.0,
    mood: str = "idle",
    hover: float = 0.0,
    boost: float = 0.0,
) -> None:
    """Paint the Gloom wraith emblem inside ``rect`` in normalized 100x100 space.

    ``phase`` is a 0..1 animation loop (slow shadow bob, pulsing rim, drifting
    embers), ``blink`` 0..1 closes the glowing eyes, ``look_x/look_y`` steer
    the gaze, and ``hover``/``boost`` intensify the rim glow and add a dark
    pulse when the mascot is clicked.
    """
    if painter is None or rect.width() <= 0.5 or rect.height() <= 0.5:
        return
    ac = _color(accent, DEFAULT_ACCENT)
    ac2 = _color(accent2, DEFAULT_ACCENT2)
    phase = float(phase) % 1.0
    blink = _clamp(blink)
    look_x = max(-1.0, min(1.0, float(look_x)))
    look_y = max(-1.0, min(1.0, float(look_y)))
    hover = _clamp(hover)
    boost = _clamp(boost)
    mood = str(mood or "idle")
    loading = mood == "loading"
    happy = mood == "happy" or boost > 0.3
    angle = phase * _TAU
    pulse = 0.5 + 0.5 * math.sin(angle)

    # Dark palette derived from the theme accent so recolouring stays visible.
    void = QColor("#030309")
    obsidian = _mix(QColor("#0b0d17"), ac, 0.07)
    smoke = _mix(QColor("#1a2032"), ac, 0.12)
    rim = _mix(ac, QColor("#05060d"), 0.18)
    rim2 = _mix(ac2, QColor("#05060d"), 0.22)

    painter.save()
    try:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        scale = min(rect.width(), rect.height()) / 100.0
        painter.translate(
            rect.x() + (rect.width() - 100.0 * scale) / 2.0,
            rect.y() + (rect.height() - 100.0 * scale) / 2.0,
        )
        painter.scale(scale, scale)

        # --- Outer eclipse haze (subdued, shifts with hover/boost) ---
        halo_alpha = int(24 + 36 * hover + 58 * boost + 12 * pulse + (12 if loading else 0))
        halo = QRadialGradient(QPointF(50, 52), 50.0)
        halo.setColorAt(0.0, _with_alpha(ac, halo_alpha))
        halo.setColorAt(0.62, _with_alpha(ac2, int(halo_alpha * 0.42)))
        halo.setColorAt(1.0, _with_alpha(ac, 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(halo)
        painter.drawEllipse(QPointF(50, 50), 49.0, 49.0)

        # --- Obsidian sigil badge ---
        badge_scale = 1.0 + 0.025 * hover + 0.045 * boost
        painter.save()
        painter.translate(50, 50)
        painter.scale(badge_scale, badge_scale)
        painter.translate(-50, -50)

        # Drop shadow under the medallion.
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(0, 0, 0, 96))
        painter.drawEllipse(QPointF(50, 52.2), 42.4, 42.4)

        # Dark base disc with a faint vignette rather than a candy gloss.
        disc = QLinearGradient(22, 12, 78, 90)
        disc.setColorAt(0.0, _mix(QColor("#141826"), ac, 0.10))
        disc.setColorAt(0.5, QColor("#090b13"))
        disc.setColorAt(1.0, void)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(disc)
        painter.drawEllipse(QPointF(50, 50), 42.0, 42.0)

        # Inner eclipse crescent in the upper-left, tinted by the accent.
        crescent = QPainterPath()
        crescent.addEllipse(QPointF(47.5, 48.5), 37.0, 37.0)
        cut = QPainterPath()
        cut.addEllipse(QPointF(54.0, 43.5), 34.0, 34.0)
        crescent = crescent.subtracted(cut)
        painter.setBrush(_with_alpha(ac, int(26 + 22 * hover + 30 * boost + 8 * pulse)))
        painter.drawPath(crescent)

        # Thin obsidian inner ring.
        painter.setPen(QPen(QColor(255, 255, 255, 18), 1.0))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(QPointF(50, 50), 38.4, 38.4)

        # Metallic/conic rim that slowly rotates with the animation phase.
        conic = QConicalGradient(QPointF(50, 50), (phase * 360.0) % 360.0)
        conic.setColorAt(0.0, _with_alpha(rim, 240))
        conic.setColorAt(0.28, _with_alpha(rim2, 190))
        conic.setColorAt(0.52, QColor("#0d101b"))
        conic.setColorAt(0.76, _with_alpha(rim, 155))
        conic.setColorAt(1.0, _with_alpha(rim, 240))
        painter.setPen(QPen(conic, 2.2))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(QPointF(50, 50), 41.0, 41.0)

        # Inner rim highlight (thin, cold, sharp).
        painter.setPen(QPen(_with_alpha(QColor("#cfd6ff"), 30), 0.8))
        painter.drawEllipse(QPointF(50, 50), 39.3, 39.3)
        painter.restore()

        # --- Loading ring: rotating broken arc in the accent colour ---
        if loading:
            ring_pen = QPen(_with_alpha(ac, 235), 2.4)
            ring_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(ring_pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            start = int((-phase * 360.0 + 30.0) * 16)
            painter.drawArc(QRectF(5.0, 5.0, 90.0, 90.0), start, int(92 * 16))
            start2 = int((phase * 360.0 + 190.0) * 16)
            painter.setPen(QPen(_with_alpha(ac2, 150), 1.6))
            painter.drawArc(QRectF(7.5, 7.5, 85.0, 85.0), start2, int(52 * 16))

        # --- Hooded wraith figure ---
        bob = math.sin(angle) * 1.5
        body_scale = 1.0 + 0.04 * hover + 0.06 * boost
        painter.save()
        painter.translate(50.0 + look_x * 1.2, 55.0 + bob - boost * 2.2)
        painter.scale(body_scale, body_scale)
        painter.translate(-50.0, -55.0)

        # Breathing shadow aura behind the figure.
        aura = QRadialGradient(QPointF(50, 54), 34.0)
        aura.setColorAt(0.0, _with_alpha(ac, int(40 + 28 * pulse + 55 * boost)))
        aura.setColorAt(0.6, _with_alpha(ac2, 14))
        aura.setColorAt(1.0, _with_alpha(ac, 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(aura)
        painter.drawEllipse(QPointF(50, 54), 34.0, 38.0)

        cloak = _cloak_path()
        cloak_grad = QLinearGradient(50, 17, 50, 84)
        cloak_grad.setColorAt(0.0, smoke)
        cloak_grad.setColorAt(0.42, obsidian)
        cloak_grad.setColorAt(1.0, void)
        painter.setPen(QPen(_with_alpha(QColor("#9aa4d6"), 42), 0.9))
        painter.setBrush(cloak_grad)
        painter.drawPath(cloak)

        # Accent rim light tracing the left hood edge.
        edge = QPainterPath()
        edge.moveTo(50.0, 17.5)
        edge.cubicTo(42.0, 21.0, 34.6, 27.6, 31.0, 38.0)
        edge.cubicTo(27.2, 47.0, 25.0, 56.0, 23.4, 65.8)
        edge_pen = QPen(_with_alpha(rim, int(120 + 60 * hover + 50 * boost)), 1.35)
        edge_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(edge_pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(edge)
        # Faint rim on the opposite shoulder for silhouette readability.
        edge2 = QPainterPath()
        edge2.moveTo(50.0, 17.5)
        edge2.cubicTo(58.0, 21.0, 65.4, 27.6, 69.0, 38.0)
        edge2.cubicTo(72.8, 47.0, 75.0, 56.0, 76.6, 65.8)
        painter.setPen(QPen(_with_alpha(rim2, 70), 1.0))
        painter.drawPath(edge2)

        # Deep hood void (the face is shadow, not a cartoon skin).
        hood = QPainterPath()
        hood.moveTo(50.0, 28.0)
        hood.cubicTo(40.6, 30.4, 35.8, 39.8, 36.2, 48.6)
        hood.cubicTo(36.6, 57.6, 42.6, 65.6, 50.0, 68.6)
        hood.cubicTo(57.4, 65.6, 63.4, 57.6, 63.8, 48.6)
        hood.cubicTo(64.2, 39.8, 59.4, 30.4, 50.0, 28.0)
        hood.closeSubpath()
        hood_grad = QRadialGradient(QPointF(50, 49), 22.0)
        hood_grad.setColorAt(0.0, QColor("#020308"))
        hood_grad.setColorAt(0.72, QColor("#04050b"))
        hood_grad.setColorAt(1.0, _mix(QColor("#0f1322"), ac, 0.16))
        painter.setPen(QPen(_with_alpha(rim, int(75 + 40 * pulse)), 0.9))
        painter.setBrush(hood_grad)
        painter.drawPath(hood)

        # --- Eyes: sharp, glowing, themed ---
        eye_open = max(0.08, 1.0 - blink * 0.94)
        glow_col = _mix(ac, QColor("#ffffff"), 0.10)
        core_col = _mix(ac, QColor("#ffffff"), 0.68)
        eye_y = 47.4 + max(-1.6, min(1.6, look_y * 1.5))
        eye_shift = max(-2.2, min(2.2, look_x * 2.2))
        for ex, side in ((41.9 + eye_shift, -1.0), (58.1 + eye_shift, 1.0)):
            _draw_eye(
                painter,
                ex,
                eye_y,
                side,
                openness=eye_open,
                glow=glow_col,
                core=core_col,
                loading=loading,
                happy=happy,
                angle=angle,
            )

        # Subtle brow shadow above the eyes to sharpen the scowl.
        painter.setPen(QPen(QColor(2, 3, 8, 220), 2.0))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        brow = QPainterPath()
        brow.moveTo(35.4, 41.8)
        brow.lineTo(46.6, 43.7)
        brow.moveTo(64.6, 41.8)
        brow.lineTo(53.4, 43.7)
        painter.drawPath(brow)

        # Cloak sigil: small glowing tear/diamond beneath the hood.
        sigil = QPainterPath()
        sigil.moveTo(50.0, 61.4)
        sigil.lineTo(53.0, 66.2)
        sigil.lineTo(50.0, 72.0)
        sigil.lineTo(47.0, 66.2)
        sigil.closeSubpath()
        painter.setPen(QPen(_with_alpha(rim, 150), 0.9))
        painter.setBrush(_with_alpha(ac, int(85 + 60 * pulse + 60 * boost)))
        painter.drawPath(sigil)

        # Drifting cloak wisps under the hem.
        wisp_alpha = int(80 + 30 * math.sin(angle + 0.8))
        painter.setPen(QPen(_with_alpha(ac, wisp_alpha), 1.1))
        for i, wx in enumerate((36.0, 43.5, 50.0, 56.5, 64.0)):
            drift = math.sin(angle + i * 1.25) * 1.7
            wisp = QPainterPath()
            wisp.moveTo(wx, 74.0 + (i % 2) * 2.0)
            wisp.quadTo(wx + drift, 80.0, wx + drift * 0.4, 86.0 + (i % 2) * 1.5)
            painter.drawPath(wisp)
        painter.restore()

        # --- Orbiting embers / ash motes ---
        ember_defs = (
            (80.0, 23.0, 2.6, 0.0),
            (19.5, 26.0, 2.0, 2.1),
            (84.5, 55.0, 1.8, 4.0),
            (14.0, 62.0, 1.5, 5.3),
        )
        for i, (ex, ey, er, offset) in enumerate(ember_defs):
            twinkle = 0.5 + 0.5 * math.sin(angle * 2.0 + offset)
            orbit_x = math.sin(angle + offset * 0.7) * 1.3
            orbit_y = math.cos(angle + offset * 0.7) * 1.3
            color = _mix(ac2, QColor("#ffffff"), 0.45) if i % 2 else _mix(ac, QColor("#ffffff"), 0.32)
            alpha = int((32 + 128 * twinkle) * (0.65 + 0.35 * hover) + 60 * boost)
            _draw_ember(
                painter,
                ex + orbit_x,
                ey + orbit_y - bob * 0.5,
                er * (0.7 + 0.42 * twinkle + 0.3 * boost),
                _with_alpha(color, min(255, alpha)),
            )

        # --- Click burst: dark pulse ring + sharp embers ---
        if boost > 0.08:
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(_with_alpha(ac, int(175 * boost)), 1.4 + 1.4 * boost))
            painter.drawEllipse(QPointF(50, 50), 43.0 + 4.5 * (1.0 - boost), 43.0 + 4.5 * (1.0 - boost))
            painter.setPen(Qt.PenStyle.NoPen)
            for i in range(8):
                theta = angle * 0.35 + i * (_TAU / 8.0)
                radius = 44.0 + 4.0 * (1.0 - boost)
                px = 50.0 + math.cos(theta) * radius
                py = 50.0 + math.sin(theta) * radius
                dot = _mix(ac, QColor("#ffffff"), 0.5) if i % 2 == 0 else _mix(ac2, QColor("#ffffff"), 0.35)
                _draw_ember(painter, px, py, 1.6 + 1.3 * boost, _with_alpha(dot, int(200 * boost)))
    finally:
        painter.restore()


def make_avatar_pixmap(
    size: int,
    accent: Any = DEFAULT_ACCENT,
    accent2: Any = DEFAULT_ACCENT2,
    *,
    phase: float = 0.0,
    blink: float = 0.0,
    look_x: float = 0.0,
    look_y: float = 0.0,
    mood: str = "idle",
    hover: float = 0.0,
    boost: float = 0.0,
    scale: int = 1,
) -> Any:
    """Render one mascot frame into a transparent QPixmap (or empty on error)."""
    try:
        logical = max(8, int(size))
        scale = scale if isinstance(scale, int) and scale >= 1 else 1
        pixel_size = logical * scale
        pixmap = QPixmap(pixel_size, pixel_size)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        try:
            paint_avatar(
                painter,
                QRectF(0.0, 0.0, float(pixel_size), float(pixel_size)),
                accent,
                accent2,
                phase=phase,
                blink=blink,
                look_x=look_x,
                look_y=look_y,
                mood=mood,
                hover=hover,
                boost=boost,
            )
        finally:
            painter.end()
        if scale > 1:
            try:
                pixmap.setDevicePixelRatio(float(scale))
            except Exception:
                pass
        return pixmap
    except Exception:
        try:
            return QPixmap()
        except Exception:
            return None


def make_avatar_icon(
    size: int,
    accent: Any = DEFAULT_ACCENT,
    accent2: Any = DEFAULT_ACCENT2,
    *,
    mood: str = "idle",
    phase: float = 0.35,
) -> QIcon:
    """Build a multi-resolution QIcon of the mascot."""
    try:
        icon = QIcon()
        for pixel_size in (16, 24, 32, 48, 64, 128):
            icon.addPixmap(
                make_avatar_pixmap(
                    pixel_size,
                    accent,
                    accent2,
                    phase=phase,
                    mood=mood,
                )
            )
        if icon.isNull():
            icon.addPixmap(make_avatar_pixmap(48, accent, accent2, phase=phase))
        return icon
    except Exception:
        return QIcon()


def avatar_colors_from_palette(palette: Any = None) -> tuple[str, str]:
    """Extract accent + secondary accent from a palette with safe fallbacks."""
    try:
        if palette is None:
            palette = QPalette()
        accent = _color(palette.color(QPalette.ColorRole.Highlight).name(), DEFAULT_ACCENT).name()
        accent2 = _color(palette.color(QPalette.ColorRole.Link).name(), DEFAULT_ACCENT2).name()
        return accent, accent2
    except Exception:
        return DEFAULT_ACCENT, DEFAULT_ACCENT2


__all__ = [
    "AVATAR_QUIP_COUNT",
    "DEFAULT_ACCENT",
    "DEFAULT_ACCENT2",
    "avatar_colors_from_palette",
    "make_avatar_icon",
    "make_avatar_pixmap",
    "paint_avatar",
]
