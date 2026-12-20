"""Official Gloom brand mark with local, theme-aware animation.

The chosen Gloom icon is a bundled transparent PNG (dark metallic G, moon,
orbit ring and star, cut to a rounded tile). This module loads it once and
paints subtle live motion on top with QPainter only: an accent halo, gentle
float/breath, a twinkling star, a soft sheen sweep, hover/click reactions and
a loading orbit. No network, no extra assets.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QIcon,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QRadialGradient,
)

DEFAULT_ACCENT = "#ff2d55"
DEFAULT_ACCENT2 = "#ff7a3d"

_BRAND_ICON_PATH = Path(__file__).with_name("gloom_icon.png")
_IMAGE_CACHE: dict[str, Any] = {}
_SCALED_CACHE: dict[int, Any] = {}

# Position of the four-point star in the source artwork (normalized 0..1).
_STAR_X = 0.875
_STAR_Y = 0.531


def _clamp(value: Any, low: float = 0.0, high: float = 1.0) -> float:
    try:
        number = float(value)
    except Exception:
        return low
    if number != number:  # NaN
        return low
    return max(low, min(high, number))


def _color(value: Any, fallback: str) -> QColor:
    color = value if isinstance(value, QColor) else QColor(str(value))
    if not color.isValid():
        color = QColor(fallback)
    return color


def _with_alpha(color: QColor, alpha: int) -> QColor:
    result = QColor(color)
    result.setAlpha(max(0, min(255, int(alpha))))
    return result


def brand_icon_path() -> Path:
    """Filesystem path of the bundled transparent Gloom brand icon."""
    return _BRAND_ICON_PATH


def gloom_brand_image() -> Any:
    """Load and cache the transparent Gloom brand PNG as a QImage (or None)."""
    if "image" in _IMAGE_CACHE:
        return _IMAGE_CACHE["image"]
    image = QImage()
    try:
        if _BRAND_ICON_PATH.exists():
            image = QImage(str(_BRAND_ICON_PATH))
            if not image.isNull():
                image = image.convertToFormat(QImage.Format.Format_ARGB32)
    except Exception:
        image = QImage()
    _IMAGE_CACHE["image"] = image if not image.isNull() else None
    return _IMAGE_CACHE["image"]


def _scaled_brand_image(pixel_edge: int) -> Any:
    """Return a smooth cached copy of the brand image for a pixel edge."""
    try:
        edge = max(32, min(1024, int(pixel_edge)))
        # Cache by 16px-ish buckets to avoid unbounded growth while keeping
        # small icons crisp on HiDPI screens.
        bucket = max(32, int(math.ceil(edge / 32.0)) * 32)
        if bucket in _SCALED_CACHE:
            return _SCALED_CACHE[bucket]
        source = gloom_brand_image()
        if source is None:
            return None
        if bucket >= source.width():
            scaled = source
        else:
            scaled = source.scaled(
                bucket,
                bucket,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        _SCALED_CACHE[bucket] = scaled
        return scaled
    except Exception:
        return None


def _draw_sparkle(
    painter: QPainter, cx: float, cy: float, radius: float, color: QColor
) -> None:
    """Paint a sharp four-point star sparkle at (cx, cy)."""
    if radius <= 0.01 or color.alpha() <= 0:
        return
    path = QPainterPath()
    r = radius
    path.moveTo(cx, cy - r)
    path.lineTo(cx + r * 0.24, cy - r * 0.24)
    path.lineTo(cx + r, cy)
    path.lineTo(cx + r * 0.24, cy + r * 0.24)
    path.lineTo(cx, cy + r)
    path.lineTo(cx - r * 0.24, cy + r * 0.24)
    path.lineTo(cx - r, cy)
    path.lineTo(cx - r * 0.24, cy - r * 0.24)
    path.closeSubpath()
    painter.save()
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(color)
    painter.drawPath(path)
    painter.restore()


def paint_brand_icon(
    painter: QPainter,
    rect: Any,
    accent: Any = DEFAULT_ACCENT,
    accent2: Any = DEFAULT_ACCENT2,
    *,
    phase: float = 0.0,
    hover: float = 0.0,
    boost: float = 0.0,
    loading: bool = False,
    look_x: float = 0.0,
    look_y: float = 0.0,
    dpr: float = 1.0,
    image: Any = None,
) -> None:
    """Paint one animated frame of the official Gloom brand mark.

    ``rect`` is in painter coordinates. All effects are local vector/raster
    work using the active theme accent colors; the bundled PNG stays the hero.
    """
    if painter is None:
        return
    try:
        area = QRectF(rect)
        side = min(area.width(), area.height())
        if side <= 1.0:
            return
        source = image if image is not None else gloom_brand_image()
        if source is None or source.isNull():
            return
        try:
            dpr = max(0.5, float(dpr))
        except Exception:
            dpr = 1.0
        accent_c = _color(accent, DEFAULT_ACCENT)
        accent2_c = _color(accent2, DEFAULT_ACCENT2)
        phase = float(phase) % 1.0
        hover = _clamp(hover)
        boost = _clamp(boost)
        loading = bool(loading)
        look_x = _clamp(look_x, -1.0, 1.0)
        look_y = _clamp(look_y, -1.0, 1.0)

        cx = area.center().x()
        cy = area.center().y()
        unit = side / 40.0
        tau = math.pi * 2.0
        wave = math.sin(phase * tau)
        pulse = 0.5 + 0.5 * wave
        fast_twinkle = 0.5 + 0.5 * math.sin(phase * tau * 2.0 + 0.7)

        # --- Soft accent halo behind the badge (breathing / hover / click) ---
        halo_strength = _clamp(
            0.30 + 0.14 * pulse + 0.26 * hover + 0.34 * boost
            + (0.20 * pulse if loading else 0.0),
            0.0,
            1.2,
        )
        halo_radius = side * (
            0.56 + 0.025 * pulse + 0.04 * hover + 0.05 * boost
            + (0.025 * pulse if loading else 0.0)
        )
        halo_cx = cx + look_x * 0.6 * unit
        halo_cy = cy + look_y * 0.4 * unit
        halo = QRadialGradient(QPointF(halo_cx, halo_cy), halo_radius)
        halo.setColorAt(0.0, _with_alpha(accent_c, int(86 * halo_strength)))
        halo.setColorAt(0.5, _with_alpha(accent2_c, int(34 * halo_strength)))
        halo.setColorAt(1.0, _with_alpha(accent2_c, 0))
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(halo)
        painter.drawEllipse(QPointF(halo_cx, halo_cy), halo_radius, halo_radius)

        # --- Loading spinner / hover arc around the badge ---
        if loading or hover > 0.06 or boost > 0.04:
            ring_radius = side * 0.462
            ring_rect = QRectF(
                cx - ring_radius,
                cy + look_y * 0.3 * unit - ring_radius,
                ring_radius * 2.0,
                ring_radius * 2.0,
            )
            painter.setBrush(Qt.BrushStyle.NoBrush)
            if loading:
                pen_width = max(1.2, side * 0.034)
                spin = -phase * 360.0 * 2.2
                first_pen = QPen(_with_alpha(accent_c, 220), pen_width)
                first_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
                painter.setPen(first_pen)
                painter.drawArc(ring_rect, int(spin * 16), int(100 * 16))
                second_pen = QPen(_with_alpha(accent2_c, 170), pen_width)
                second_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
                painter.setPen(second_pen)
                painter.drawArc(
                    ring_rect, int((spin + 180.0) * 16), int(70 * 16)
                )
            else:
                ring_alpha = _clamp(hover * 80.0 + boost * 130.0, 0.0, 200.0)
                if ring_alpha > 4.0:
                    painter.setPen(
                        QPen(
                            _with_alpha(accent_c, int(ring_alpha)),
                            max(0.9, side * 0.026),
                        )
                    )
                    painter.drawArc(
                        ring_rect,
                        int((-phase * 360.0) * 16),
                        int(112 * 16),
                    )
        painter.restore()

        # --- Main badge transform: gentle float, hover tilt, click bounce ---
        icon_side = side * 0.82 * (1.0 + 0.012 * wave)
        icon_side *= 1.0 + 0.055 * hover + 0.095 * boost
        bob = wave * 0.42 * unit
        offset_x = look_x * 0.85 * unit
        offset_y = bob + look_y * 0.65 * unit
        damped_wiggle = math.sin((1.0 - boost) * math.pi * 3.0)
        rotation = look_x * 2.0 + wave * 0.7 + boost * 3.2 * damped_wiggle

        painter.save()
        painter.translate(cx + offset_x, cy + offset_y)
        painter.rotate(rotation)
        target = QRectF(
            -icon_side / 2.0, -icon_side / 2.0, icon_side, icon_side
        )
        scaled = _scaled_brand_image(int(round(icon_side * dpr * 1.25)))
        image_to_draw = scaled if scaled is not None else source
        painter.drawImage(target, image_to_draw)

        # Clip the overlays to the rounded badge silhouette so nothing leaks
        # outside the transparent corners.
        clip = QPainterPath()
        clip.addRoundedRect(target, icon_side * 0.195, icon_side * 0.195)
        painter.setClipPath(clip)

        # --- Twinkling star overlay (accent-tinted glow on the artwork's star) ---
        star_x = -icon_side / 2.0 + icon_side * _STAR_X
        star_y = -icon_side / 2.0 + icon_side * _STAR_Y
        twinkle = _clamp(
            0.26 + 0.74 * fast_twinkle + 0.32 * hover + 0.45 * boost,
            0.0,
            1.4,
        )
        spark_radius = icon_side * (0.055 + 0.018 * fast_twinkle)
        star_glow = QRadialGradient(QPointF(star_x, star_y), spark_radius * 2.4)
        star_glow.setColorAt(0.0, _with_alpha(QColor("#ffffff"), int(205 * twinkle)))
        star_glow.setColorAt(0.32, _with_alpha(accent_c, int(120 * twinkle)))
        star_glow.setColorAt(1.0, _with_alpha(accent_c, 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(star_glow)
        painter.drawEllipse(
            QPointF(star_x, star_y), spark_radius * 2.4, spark_radius * 2.4
        )
        sparkle_color = QColor("#ffffff")
        sparkle_color.setAlpha(int(190 * _clamp(twinkle, 0.0, 1.0)))
        _draw_sparkle(
            painter, star_x, star_y, spark_radius * 1.55, sparkle_color
        )

        # --- Subtle diagonal sheen sweep across the badge ---
        band = (phase * 1.25) % 1.0
        band_center = -icon_side * 0.85 + band * icon_side * 1.7
        sheen = QLinearGradient(
            QPointF(band_center - icon_side * 0.24, -icon_side * 0.55),
            QPointF(band_center + icon_side * 0.24, icon_side * 0.55),
        )
        sheen.setColorAt(0.0, _with_alpha(QColor("#ffffff"), 0))
        sheen.setColorAt(0.5, _with_alpha(QColor("#ffffff"), 26))
        sheen.setColorAt(1.0, _with_alpha(QColor("#ffffff"), 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(sheen)
        painter.drawRect(target)
        painter.restore()

        # --- Click burst: expanding accent ring ---
        if boost > 0.03:
            radius = side * (0.35 + 0.13 * (1.0 - boost))
            burst_rect = QRectF(
                cx - radius, cy + offset_y * 0.5 - radius, radius * 2.0, radius * 2.0
            )
            painter.save()
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(
                QPen(
                    _with_alpha(accent_c, int(195 * boost)),
                    max(1.0, side * 0.032),
                )
            )
            painter.drawEllipse(burst_rect)
            painter.restore()
    except Exception:
        pass


def make_brand_pixmap(
    size: int,
    accent: Any = DEFAULT_ACCENT,
    accent2: Any = DEFAULT_ACCENT2,
    *,
    phase: float = 0.0,
    hover: float = 0.0,
    boost: float = 0.0,
    loading: bool = False,
    look_x: float = 0.0,
    look_y: float = 0.0,
    scale: int = 1,
) -> Any:
    """Render one animated Gloom brand frame into a transparent QPixmap."""
    try:
        logical = max(8, int(size))
        scale = scale if isinstance(scale, int) and scale >= 1 else 1
        physical = logical * scale
        pixmap = QPixmap(physical, physical)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        try:
            paint_brand_icon(
                painter,
                QRectF(0.0, 0.0, float(physical), float(physical)),
                accent,
                accent2,
                phase=phase,
                hover=hover,
                boost=boost,
                loading=loading,
                look_x=look_x,
                look_y=look_y,
                dpr=1.0,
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
        return QPixmap()


def make_brand_icon_frames(
    accent: Any = DEFAULT_ACCENT,
    accent2: Any = DEFAULT_ACCENT2,
    *,
    loading: bool = False,
    frame_count: int = 8,
) -> list[Any]:
    """Build a loop of multi-size QIcons for the animated app/window icon."""
    try:
        count = max(2, min(24, int(frame_count)))
        sizes = (16, 24, 32, 48, 64, 128)
        frames: list[Any] = []
        for index in range(count):
            phase = index / float(count)
            icon = QIcon()
            for size in sizes:
                pixmap = make_brand_pixmap(
                    size,
                    accent,
                    accent2,
                    phase=phase,
                    loading=loading,
                    scale=1,
                )
                if not pixmap.isNull():
                    icon.addPixmap(pixmap)
            if not icon.isNull():
                frames.append(icon)
        return frames
    except Exception:
        return []


__all__ = [
    "DEFAULT_ACCENT",
    "DEFAULT_ACCENT2",
    "brand_icon_path",
    "gloom_brand_image",
    "make_brand_icon_frames",
    "make_brand_pixmap",
    "paint_brand_icon",
]
