"""
环形进度条 + 倒计时显示

Apple 风格：细圆环描边 + 大号等宽数字 + 模式标签
"""
from PySide6.QtCore import Qt, QRectF, QTimer, QPropertyAnimation, QEasingCurve, Property, Signal
from PySide6.QtGui import QPainter, QFont, QColor, QPen, QFontDatabase
from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel, QGraphicsDropShadowEffect


class RingProgress(QWidget):
    """SVG 风格环形进度条"""

    valueChanged = Signal(float)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._value = 1.0  # 0.0 ~ 1.0
        self._anim_value = 1.0
        self._ring_width = 8
        self._size = 260

        self.setFixedSize(self._size, self._size)

        # 动画：平滑过渡进度变化
        self._anim = QPropertyAnimation(self, b"anim_value")
        self._anim.setDuration(400)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)

        # 阴影效果（让环形有浮起感）
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(20)
        shadow.setOffset(0, 2)
        shadow.setColor(QColor(0, 0, 0, 40))
        self.setGraphicsEffect(shadow)

    def get_anim_value(self):
        return self._anim_value

    def set_anim_value(self, v):
        self._anim_value = v
        self.update()

    anim_value = Property(float, get_anim_value, set_anim_value)

    def set_value(self, v: float, animated: bool = True):
        """设置进度 0.0~1.0"""
        self._value = max(0.0, min(1.0, v))
        if animated:
            self._anim.stop()
            self._anim.setStartValue(self._anim_value)
            self._anim.setEndValue(self._value)
            self._anim.start()
        else:
            self._anim_value = self._value
            self.update()
        self.valueChanged.emit(self._value)

    def value(self) -> float:
        return self._value

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)

        w, h = self.width(), self.height()
        cx, cy = w / 2, h / 2
        margin = self._ring_width + 4
        r = min(w, h) / 2 - margin

        # ── 背景圆环（浅灰） ──
        bg_pen = QPen()
        bg_pen.setWidth(self._ring_width)
        bg_pen.setColor(QColor(255, 255, 255, 50))
        bg_pen.setCapStyle(Qt.RoundCap)
        p.setPen(bg_pen)
        p.drawArc(QRectF(cx - r, cy - r, r * 2, r * 2), 90 * 16, -360 * 16)

        # ── 进度圆环 ──
        progress = self._anim_value
        if progress > 0:
            # 颜色：默认 #FF6B6B → 最后 20% 变 #FF3B30
            if progress <= 0.2:
                color = QColor(0xFF, 0x3B, 0x30)
            elif progress <= 0.5:
                # 渐变：红 → 橙
                t = (0.5 - progress) / 0.3
                color = QColor(
                    int(0xFF),
                    int(0x3B + t * 0x6B),
                    int(0x30 + t * 0x20),
                )
            else:
                color = QColor(0xFF, 0x6B, 0x6B)

            fg_pen = QPen()
            fg_pen.setWidth(self._ring_width)
            fg_pen.setColor(color)
            fg_pen.setCapStyle(Qt.RoundCap)
            p.setPen(fg_pen)

            # 从 12 点方向顺时针绘制
            span = int(-progress * 360 * 16)
            p.drawArc(QRectF(cx - r, cy - r, r * 2, r * 2), 90 * 16, span)

        p.end()


class TimerDisplay(QWidget):
    """计时显示区：环形进度 + 倒计时数字 + 模式标签"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._dark = False

        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignCenter)
        layout.setSpacing(12)

        # 环形进度
        self.ring = RingProgress()
        layout.addWidget(self.ring, alignment=Qt.AlignCenter)

        # 倒计时数字（大号，等宽）
        self.time_label = QLabel("25:00")
        self.time_label.setAlignment(Qt.AlignCenter)
        self._setup_font()
        layout.addWidget(self.time_label)

        # 模式标签
        self.mode_label = QLabel("准备就绪")
        self.mode_label.setAlignment(Qt.AlignCenter)
        self.mode_label.setObjectName("modeLabel")
        layout.addWidget(self.mode_label)

        # 番茄计数
        self.count_label = QLabel("")
        self.count_label.setAlignment(Qt.AlignCenter)
        self.count_label.setObjectName("countLabel")
        layout.addWidget(self.count_label)

        self._apply_style()

    def _setup_font(self):
        """设置倒计时数字字体"""
        # 优先系统等宽字体
        font = QFont()
        font.setFamilies(["SF Mono", "Cascadia Code", "Consolas", "monospace"])
        font.setPixelSize(72)
        font.setWeight(QFont.Light)
        font.setStyleHint(QFont.Monospace)
        self.time_label.setFont(font)

    def update_time(self, remaining_seconds: int, total_seconds: int = 0):
        """更新倒计时"""
        mins, secs = divmod(max(0, remaining_seconds), 60)
        self.time_label.setText(f"{mins:02d}:{secs:02d}")

        # 更新环形进度
        if total_seconds > 0:
            progress = max(0, remaining_seconds / total_seconds)
            self.ring.set_value(progress)

        # 最后 60 秒变红
        if 0 < remaining_seconds <= 60:
            self.time_label.setStyleSheet("color: #FF3B30;")
        else:
            self.time_label.setStyleSheet(
                "color: #1d1d1f;" if not self._dark else "color: #f5f5f7;"
            )

    def set_mode(self, mode_label: str, pomodoro_count: int = 0):
        """更新模式标签"""
        self.mode_label.setText(mode_label)
        if pomodoro_count > 0:
            self.count_label.setText(f"🍅 × {pomodoro_count}")
        else:
            self.count_label.setText("")

    def set_dark(self, dark: bool):
        """切换深色/浅色"""
        self._dark = dark
        self._apply_style()

    def _apply_style(self):
        if self._dark:
            self.time_label.setStyleSheet("color: #f5f5f7;")
            self.mode_label.setStyleSheet(
                "color: #98989d; font-size: 15px; font-weight: 400; letter-spacing: 1px;"
            )
            self.count_label.setStyleSheet(
                "color: #FF9F0A; font-size: 14px; font-weight: 500;"
            )
        else:
            self.time_label.setStyleSheet("color: #1d1d1f;")
            self.mode_label.setStyleSheet(
                "color: #86868b; font-size: 15px; font-weight: 400; letter-spacing: 1px;"
            )
            self.count_label.setStyleSheet(
                "color: #FF6B00; font-size: 14px; font-weight: 500;"
            )
