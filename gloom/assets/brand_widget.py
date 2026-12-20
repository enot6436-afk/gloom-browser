"""Interactive, animated official Gloom brand icon widget."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import QEvent, QPointF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPalette, QPixmap
from PySide6.QtWidgets import QSizePolicy, QWidget

from gloom.assets.brand import (
    DEFAULT_ACCENT,
    DEFAULT_ACCENT2,
    make_brand_pixmap,
    paint_brand_icon,
)


class BrandIconWidget(QWidget):
    """The official Gloom G-icon: alive, hover-aware, clickable, theme-aware.

    It breathes/floats with a soft accent halo, twinkles its star, sweeps a
    subtle sheen, tilts toward the cursor, bounces with an expanding ring when
    clicked (emitting ``clicked``), and shows a rotating loading orbit while a
    page is fetching. Rendering is local QPainter work over the bundled
    transparent PNG; no network or telemetry is involved.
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
        try:
            self._size = max(12, int(size))
        except Exception:
            self._size = 40
        self._accent = DEFAULT_ACCENT
        self._accent2 = DEFAULT_ACCENT2
        self._clock = 0.0
        self._phase = 0.0
        self._hover = 0.0
        self._hover_target = 0.0
        self._boost = 0.0
        self._look_x = 0.0
        self._look_y = 0.0
        self._look_target_x = 0.0
        self._look_target_y = 0.0
        self._click_count = 0

        self.setFixedSize(self._size, self._size)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setMouseTracking(True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        if self._interactive:
            self.setCursor(Qt.CursorShape.PointingHandCursor)
            self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            self.setAccessibleDescription("Gloom")
        else:
            self.setCursor(Qt.CursorShape.ArrowCursor)
            self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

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

    @property
    def hover(self) -> float:
        return self._hover

    def set_accent_colors(self, accent: Any, accent2: Any) -> None:
        """Set the theme accent colors used by the halo and ring effects."""
        first = _valid_color(accent, DEFAULT_ACCENT)
        second = _valid_color(accent2, DEFAULT_ACCENT2)
        changed = (first, second) != (self._accent, self._accent2)
        self._accent = first
        self._accent2 = second
        if changed:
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
        """Trigger a click bounce / expanding ring reaction."""
        self._boost = 1.0
        self._click_count += 1
        if emit:
            try:
                self.clicked.emit(self._click_count)
            except Exception:
                pass
        self.update()

    def click(self) -> None:
        """Programmatic click (mirrors QAbstractButton.click())."""
        self.poke(emit=True)

    def icon(self) -> QIcon:
        """Static multi-size brand QIcon (compatibility with icon buttons)."""
        try:
            from gloom.assets.icons import make_gloom_icon

            return make_gloom_icon()
        except Exception:
            return QIcon()

    def advance(self, dt: float) -> None:
        """Advance animation by ``dt`` seconds (also used by tests)."""
        try:
            dt = max(0.0, min(0.25, float(dt)))
        except Exception:
            return
        self._clock += dt
        self._phase = (self._clock * 0.42) % 1.0
        self._hover += (self._hover_target - self._hover) * min(1.0, dt * 10.0)
        self._look_x += (self._look_target_x - self._look_x) * min(1.0, dt * 12.0)
        self._look_y += (self._look_target_y - self._look_y) * min(1.0, dt * 12.0)
        if self._boost > 0.0:
            self._boost = max(0.0, self._boost - dt * 1.75)
        self.update()

    def pixmap(self) -> QPixmap:
        """Render the current animated frame as a QPixmap (for snapshots)."""
        try:
            ratio = self.devicePixelRatioF()
        except Exception:
            ratio = 1.0
        scale = 2 if ratio > 1.5 else 1
        return make_brand_pixmap(
            max(8, self._size),
            self._accent,
            self._accent2,
            phase=self._phase,
            hover=self._hover,
            boost=self._boost,
            loading=self._loading,
            look_x=self._look_x,
            look_y=self._look_y,
            scale=scale,
        )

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
            try:
                ratio = self.devicePixelRatioF()
            except Exception:
                ratio = 1.0
            paint_brand_icon(
                painter,
                self.rect(),
                self._accent,
                self._accent2,
                phase=self._phase,
                hover=self._hover,
                boost=self._boost,
                loading=self._loading,
                look_x=self._look_x,
                look_y=self._look_y,
                dpr=ratio,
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


def _valid_color(value: Any, fallback: str) -> str:
    try:
        parsed = QColor(str(value))
        if parsed.isValid():
            return parsed.name()
    except Exception:
        pass
    return fallback


__all__ = ["BrandIconWidget"]
