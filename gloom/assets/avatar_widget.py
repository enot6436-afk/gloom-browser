"""Interactive, animated avatar widget for Gloom."""

from __future__ import annotations

import math
from typing import Any

from PySide6.QtCore import QEvent, QPointF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPalette, QPixmap
from PySide6.QtWidgets import QSizePolicy, QWidget

from gloom.assets.avatar import (
    DEFAULT_ACCENT,
    DEFAULT_ACCENT2,
    make_avatar_pixmap,
    paint_avatar,
)


class AvatarWidget(QWidget):
    """The Gloom mascot: alive, hover-aware, clickable and theme-aware.

    It animates subtle idle motion (float, blink, sparkles), tracks the
    cursor with its eyes, reacts to clicks with a happy bounce, and can show
    a loading ring while the current page is fetching. ``pixmap()`` exposes a
    cached still frame for compatibility with icon-label APIs.
    """

    clicked = Signal(int)

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        size: int = 40,
        interactive: bool = True,
        loading: bool = False,
        object_name: str = "",
    ) -> None:
        super().__init__(parent)
        if object_name:
            self.setObjectName(object_name)
        self._interactive = bool(interactive)
        self._loading = bool(loading)
        self._size = max(12, int(size)) if isinstance(size, (int, float)) else 40
        self._accent = DEFAULT_ACCENT
        self._accent2 = DEFAULT_ACCENT2
        self._clock = 0.0
        self._phase = 0.0
        self._blink_clock = 0.0
        self._blink = 0.0
        self._hover = 0.0
        self._hover_target = 0.0
        self._boost = 0.0
        self._happy_left = 0.0
        self._look_x = 0.0
        self._look_y = 0.0
        self._look_target_x = 0.0
        self._look_target_y = 0.0
        self._click_count = 0
        self._pixmap_cache: QPixmap | None = None
        self._pixmap_sig: tuple[Any, ...] | None = None

        self.setFixedSize(self._size, self._size)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setMouseTracking(True)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        if self._interactive:
            self.setCursor(Qt.CursorShape.PointingHandCursor)
            self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            self.setAccessibleDescription("Gloom")
        else:
            self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        # Use a translucent background so rounded corners stay smooth.
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

        self._refresh_palette_colors()
        self._timer = QTimer(self)
        self._timer.setInterval(33)
        self._timer.timeout.connect(self._on_tick)

    # ---------------------------- Public API ----------------------------
    @property
    def accent(self) -> str:
        return self._accent

    @property
    def accent2(self) -> str:
        return self._accent2

    @property
    def loading(self) -> bool:
        return self._loading

    @property
    def click_count(self) -> int:
        return self._click_count

    @property
    def phase(self) -> float:
        return self._phase

    @property
    def boost(self) -> float:
        return self._boost

    def set_accent_colors(self, accent: Any, accent2: Any) -> None:
        """Explicitly set mascot badge colors (normally from the active theme)."""
        first = QColor(str(accent)) if accent is not None else QColor()
        second = QColor(str(accent2)) if accent2 is not None else QColor()
        if not first.isValid():
            first = QColor(DEFAULT_ACCENT)
        if not second.isValid():
            second = QColor(DEFAULT_ACCENT2)
        changed = (first.name(), second.name()) != (self._accent, self._accent2)
        self._accent = first.name()
        self._accent2 = second.name()
        if changed:
            self._invalidate_pixmap()
            self.update()

    def refresh_colors(self) -> None:
        """Re-read theme accent colors from the widget palette."""
        self._refresh_palette_colors()

    def set_loading(self, loading: bool) -> None:
        value = bool(loading)
        if value != self._loading:
            self._loading = value
            self.update()

    def poke(self, emit: bool = True) -> None:
        """Trigger a happy bounce / sparkle reaction."""
        self._boost = 1.0
        self._happy_left = 1.25
        self._click_count += 1
        if emit:
            try:
                self.clicked.emit(self._click_count)
            except Exception:
                pass
        self.update()

    def advance(self, dt: float) -> None:
        """Advance the animation by ``dt`` seconds (also used by tests)."""
        try:
            dt = max(0.0, min(0.25, float(dt)))
        except Exception:
            return
        self._clock += dt
        self._phase = (self._clock * 0.55) % 1.0

        # Deterministic blink: ~0.14s blink every 3.4s.
        self._blink_clock = (self._blink_clock + dt) % 3.4
        blink_pos = self._blink_clock / 0.14
        if 0.0 <= blink_pos < 1.0:
            self._blink = math.sin(blink_pos * math.pi)
        else:
            self._blink = 0.0

        self._hover += (self._hover_target - self._hover) * min(1.0, dt * 9.0)
        self._look_x += (self._look_target_x - self._look_x) * min(1.0, dt * 12.0)
        self._look_y += (self._look_target_y - self._look_y) * min(1.0, dt * 12.0)
        if self._boost > 0.0:
            self._boost = max(0.0, self._boost - dt * 1.8)
        if self._happy_left > 0.0:
            self._happy_left = max(0.0, self._happy_left - dt)
        self.update()

    def pixmap(self) -> QPixmap:
        """Return a cached still frame (kept for QLabel-style callers/tests)."""
        ratio = self.devicePixelRatioF() if self.devicePixelRatioF() > 0 else 1.0
        sig = (self._accent, self._accent2, self.width(), self.height(), ratio)
        if self._pixmap_cache is None or self._pixmap_sig != sig:
            pixel = max(8, int(round(max(1, self.width()) * ratio)))
            frame = make_avatar_pixmap(
                pixel,
                self._accent,
                self._accent2,
                phase=0.55,
                hover=0.35,
            )
            try:
                if ratio > 1.01:
                    frame.setDevicePixelRatio(ratio)
            except Exception:
                pass
            self._pixmap_cache = frame
            self._pixmap_sig = sig
        return self._pixmap_cache

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(self._size, self._size)

    # ---------------------------- Qt events ----------------------------
    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        if not self._timer.isActive():
            self._timer.start()

    def hideEvent(self, event) -> None:  # noqa: N802
        if self._timer.isActive():
            self._timer.stop()
        super().hideEvent(event)

    def enterEvent(self, event) -> None:  # noqa: N802
        self._hover_target = 1.0
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._hover_target = 0.0
        self._look_target_x = 0.0
        self._look_target_y = 0.0
        self.update()
        super().leaveEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._interactive:
            try:
                pos = event.position()
            except Exception:
                pos = QPointF(event.pos())
            half_w = max(1.0, self.width() / 2.0)
            half_h = max(1.0, self.height() / 2.0)
            self._look_target_x = max(-1.0, min(1.0, (pos.x() - half_w) / half_w))
            self._look_target_y = max(-1.0, min(1.0, (pos.y() - half_h) / half_h))
            self.update()
        super().mouseMoveEvent(event)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if self._interactive and event.button() == Qt.MouseButton.LeftButton:
            self.poke()
            event.accept()
            return
        super().mousePressEvent(event)

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if self._interactive and event.key() in (
            Qt.Key.Key_Space,
            Qt.Key.Key_Return,
            Qt.Key.Key_Enter,
        ):
            self.poke()
            event.accept()
            return
        super().keyPressEvent(event)

    def changeEvent(self, event) -> None:  # noqa: N802
        if event.type() in (QEvent.Type.PaletteChange, QEvent.Type.StyleChange):
            self._refresh_palette_colors()
        super().changeEvent(event)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            mood = "idle"
            if self._loading:
                mood = "loading"
            elif self._happy_left > 0.0 or self._boost > 0.25:
                mood = "happy"
            paint_avatar(
                painter,
                self.rect(),
                self._accent,
                self._accent2,
                phase=self._phase,
                blink=self._blink,
                look_x=self._look_x,
                look_y=self._look_y,
                mood=mood,
                hover=self._hover,
                boost=self._boost,
            )
        except Exception:
            pass
        finally:
            painter.end()

    # ---------------------------- Internals ----------------------------
    def _on_tick(self) -> None:
        self.advance(self._timer.interval() / 1000.0)

    def _refresh_palette_colors(self) -> None:
        palette = self.palette()
        accent = palette.color(QPalette.ColorRole.Highlight).name()
        accent2 = palette.color(QPalette.ColorRole.Link).name()
        self.set_accent_colors(accent, accent2)

    def _invalidate_pixmap(self) -> None:
        self._pixmap_cache = None
        self._pixmap_sig = None


__all__ = ["AvatarWidget"]
