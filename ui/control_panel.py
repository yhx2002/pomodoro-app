"""
Apple 风格控制按钮面板

三个圆形图标按钮：开始/暂停、重置
带弹性缩放动画（通过 QVariantAnimation 模拟）
"""
from PySide6.QtCore import (
    Qt, QPropertyAnimation, QEasingCurve, Property, QVariantAnimation,
)
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QPushButton,
)


class CircleButton(QPushButton):
    """圆形图标按钮，带弹性缩放动画"""

    def __init__(self, text: str, parent=None):
        super().__init__(text, parent)
        self._scale = 1.0
        self._hovered = False
        self._pressed = False
        self._dark = False
        self._base_size = 64

        self.setFixedSize(self._base_size, self._base_size)
        self.setCursor(Qt.PointingHandCursor)

        # 使用 QVariantAnimation 驱动缩放动画
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(250)
        self._anim.setEasingCurve(QEasingCurve.OutBack)
        self._anim.valueChanged.connect(self._on_scale_changed)
        self._anim.finished.connect(self._on_anim_finished)

        self._apply_style()

    def _on_scale_changed(self, value: float):
        self._scale = value
        sz = int(self._base_size * value)
        self.setFixedSize(sz, sz)
        # 更新圆角以保持圆形
        radius = sz // 2
        self._update_style(radius)

    def _on_anim_finished(self):
        self._apply_style()

    def enterEvent(self, event):
        self._hovered = True
        self._animate_scale(1.06)
        self._apply_style()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self._pressed = False
        self._animate_scale(1.0)
        self._apply_style()
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._pressed = True
            self._animate_scale(0.90)
            self._apply_style()
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        self._pressed = False
        self._animate_scale(1.0)
        self._apply_style()
        super().mouseReleaseEvent(event)

    def _animate_scale(self, target: float):
        self._anim.stop()
        self._anim.setStartValue(self._scale)
        self._anim.setEndValue(target)
        self._anim.start()

    def set_dark(self, dark: bool):
        self._dark = dark
        self._apply_style()

    def _apply_style(self):
        sz = int(self._base_size * self._scale)
        radius = sz // 2
        self._update_style(radius)

    def _update_style(self, radius: int):
        """动态计算按钮样式"""
        if self._pressed:
            bg = "rgba(0, 0, 0, 0.10)" if not self._dark else "rgba(255, 255, 255, 0.10)"
            border = "rgba(0, 0, 0, 0.10)" if not self._dark else "rgba(255, 255, 255, 0.10)"
            fg = "#1d1d1f" if not self._dark else "#f5f5f7"
        elif self._hovered:
            bg = "rgba(0, 0, 0, 0.05)" if not self._dark else "rgba(255, 255, 255, 0.07)"
            border = "rgba(0, 0, 0, 0.08)" if not self._dark else "rgba(255, 255, 255, 0.10)"
            fg = "#1d1d1f" if not self._dark else "#f5f5f7"
        else:
            bg = "rgba(255, 255, 255, 0.35)" if not self._dark else "rgba(255, 255, 255, 0.05)"
            border = "rgba(0, 0, 0, 0.05)" if not self._dark else "rgba(255, 255, 255, 0.05)"
            fg = "#1d1d1f" if not self._dark else "#f5f5f7"

        self.setStyleSheet(f"""
            CircleButton {{
                background-color: {bg};
                border: 1.5px solid {border};
                border-radius: {radius}px;
                color: {fg};
                font-size: 18px;
            }}
        """)


class ControlPanel(QWidget):
    """控制按钮行"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._dark = False
        self._running = False
        self._paused = False

        layout = QHBoxLayout(self)
        layout.setAlignment(Qt.AlignCenter)
        layout.setSpacing(18)

        self.start_btn = CircleButton("▶")
        self.pause_btn = CircleButton("⏸")
        self.reset_btn = CircleButton("↺")

        layout.addWidget(self.start_btn)
        layout.addWidget(self.pause_btn)
        layout.addWidget(self.reset_btn)

        self._update_button_states()

    def set_running(self, running: bool):
        self._running = running
        self._paused = False
        self._update_button_states()

    def set_paused(self, paused: bool):
        self._paused = paused
        self._update_button_states()

    def set_idle(self):
        self._running = False
        self._paused = False
        self._update_button_states()

    def set_dark(self, dark: bool):
        self._dark = dark
        for btn in [self.start_btn, self.pause_btn, self.reset_btn]:
            btn.set_dark(dark)

    def _update_button_states(self):
        if self._paused:
            self.start_btn.setText("▶")
            self.start_btn.setEnabled(True)
            self.pause_btn.setEnabled(False)
            self.reset_btn.setEnabled(True)
        elif self._running:
            self.start_btn.setText("▶")
            self.start_btn.setEnabled(False)
            self.pause_btn.setEnabled(True)
            self.reset_btn.setEnabled(True)
        else:
            self.start_btn.setText("▶")
            self.start_btn.setEnabled(True)
            self.pause_btn.setEnabled(False)
            self.reset_btn.setEnabled(True)
