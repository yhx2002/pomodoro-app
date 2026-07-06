"""
Apple 风格桌面番茄钟 — 主入口

特性：
  - 无边框毛玻璃窗口
  - 深色 / 浅色模式
  - 环形进度条 + 倒计时
  - 丝滑弹性动画
  - 窗口置顶 + 系统托盘
"""
import sys
import os

from PySide6.QtCore import (
    Qt, QTimer, QPoint, QSize, Signal, QPropertyAnimation,
    QEasingCurve, Property,
)
from PySide6.QtGui import (
    QFont, QColor, QPalette, QAction, QIcon, QPainter, QBrush,
    QMouseEvent, QEnterEvent,
)
from PySide6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QSystemTrayIcon, QMenu, QGraphicsDropShadowEffect,
    QSizePolicy,
)

from timer_engine import PomodoroEngine, IDLE, WORKING, SHORT_BREAK, LONG_BREAK, PAUSED
from ui.timer_display import TimerDisplay
from ui.control_panel import ControlPanel
from utils.blur_effect import apply_blur, apply_dark_mode

# ── 颜色常量 ──────────────────────────────────────

# Apple 风格色板
APPLE_BG_LIGHT = "rgba(255, 255, 255, 0.55)"
APPLE_BG_DARK = "rgba(28, 28, 30, 0.65)"
APPLE_BORDER_LIGHT = "rgba(255, 255, 255, 0.6)"
APPLE_BORDER_DARK = "rgba(255, 255, 255, 0.08)"
APPLE_TEXT_LIGHT = "#1d1d1f"
APPLE_TEXT_DARK = "#f5f5f7"
APPLE_SUBTEXT_LIGHT = "#86868b"
APPLE_SUBTEXT_DARK = "#98989d"


class TitleBar(QWidget):
    """自定义标题栏 — 仅关闭按钮 + 拖拽"""

    close_clicked = Signal()
    dark_toggled = Signal(bool)
    always_on_top_toggled = Signal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._dark = False
        self._always_on_top = False
        self._dragging = False
        self._drag_pos = QPoint()

        self.setFixedHeight(38)
        self.setCursor(Qt.ArrowCursor)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 0, 8, 0)

        # 左侧：应用名
        title = QLabel("🍅 番茄钟")
        title.setStyleSheet("font-size: 12px; font-weight: 600; color: #86868b;")
        layout.addWidget(title)

        layout.addStretch()

        # 置顶按钮
        self.pin_btn = QPushButton("📌")
        self.pin_btn.setFixedSize(28, 28)
        self.pin_btn.setCursor(Qt.PointingHandCursor)
        self.pin_btn.setCheckable(True)
        self.pin_btn.setToolTip("窗口置顶")
        self._make_titlebar_btn(self.pin_btn)
        self.pin_btn.clicked.connect(self._toggle_always_on_top)
        layout.addWidget(self.pin_btn)

        # 深色模式按钮
        self.dark_btn = QPushButton("🌙")
        self.dark_btn.setFixedSize(28, 28)
        self.dark_btn.setCursor(Qt.PointingHandCursor)
        self.dark_btn.setToolTip("深色/浅色模式")
        self._make_titlebar_btn(self.dark_btn)
        self.dark_btn.clicked.connect(self._toggle_dark)
        layout.addWidget(self.dark_btn)

        # 关闭按钮
        close_btn = QPushButton("✕")
        close_btn.setFixedSize(28, 28)
        close_btn.setCursor(Qt.PointingHandCursor)
        self._make_titlebar_btn(close_btn)
        close_btn.clicked.connect(self.close_clicked.emit)
        layout.addWidget(close_btn)

    def _make_titlebar_btn(self, btn: QPushButton):
        btn.setFlat(True)
        btn.setStyleSheet("""
            QPushButton {
                font-size: 13px;
                color: #86868b;
                background: transparent;
                border: none;
                border-radius: 6px;
            }
            QPushButton:hover {
                background: rgba(0, 0, 0, 0.06);
                color: #1d1d1f;
            }
        """)

    def _toggle_dark(self):
        self._dark = not self._dark
        self.dark_btn.setText("☀️" if self._dark else "🌙")
        self.dark_toggled.emit(self._dark)

    def _toggle_always_on_top(self):
        self._always_on_top = not self._always_on_top
        self.pin_btn.setChecked(self._always_on_top)
        self.always_on_top_toggled.emit(self._always_on_top)

    def set_dark(self, dark: bool):
        self._dark = dark
        self.dark_btn.setText("☀️" if dark else "🌙")

    # ── 窗口拖拽 ──

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton:
            self._dragging = True
            self._drag_pos = event.globalPosition().toPoint()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent):
        if self._dragging and self.window():
            delta = event.globalPosition().toPoint() - self._drag_pos
            self.window().move(self.window().pos() + delta)
            self._drag_pos = event.globalPosition().toPoint()
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent):
        self._dragging = False
        super().mouseReleaseEvent(event)


class ContentCard(QWidget):
    """内容卡片 — 毛玻璃圆角容器"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._dark = False
        self.setObjectName("contentCard")
        self._apply_style()

    def set_dark(self, dark: bool):
        self._dark = dark
        self._apply_style()

    def _apply_style(self):
        if self._dark:
            self.setStyleSheet(f"""
                #contentCard {{
                    background-color: {APPLE_BG_DARK};
                    border: 1px solid {APPLE_BORDER_DARK};
                    border-radius: 24px;
                }}
            """)
        else:
            self.setStyleSheet(f"""
                #contentCard {{
                    background-color: {APPLE_BG_LIGHT};
                    border: 1px solid {APPLE_BORDER_LIGHT};
                    border-radius: 24px;
                }}
            """)


class PomodoroApp(QWidget):
    """Apple 风格番茄钟主窗口"""

    def __init__(self):
        super().__init__()

        self._dark = False
        self._always_on_top = False

        # ── 计时引擎 ──
        self.engine = PomodoroEngine()
        self.engine.on_tick = self._on_tick
        self.engine.on_state_change = self._on_state_change
        self.engine.on_finish = self._on_finish

        # ── 窗口设置 ──
        self._setup_window()

        # ── 构建 UI ──
        self._build_ui()

        # ── 系统托盘 ──
        self._setup_tray()

        # ── 计时循环 ──
        self._tick_timer = QTimer(self)
        self._tick_timer.timeout.connect(self._tick_loop)
        self._tick_timer.start(1000)

        # ── 初始状态 ──
        self._sync_ui()

        # ── 应用毛玻璃 ──
        self._apply_glass()

    # ── 窗口 ───────────────────────────────────────

    def _setup_window(self):
        """配置无边框透明窗口"""
        self.setWindowTitle("🍅 番茄钟")
        self.setFixedSize(340, 520)
        self.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating, False)

        # 窗口居中
        screen = QApplication.primaryScreen().availableGeometry()
        x = (screen.width() - self.width()) // 2
        y = (screen.height() - self.height()) // 2
        self.move(x, y)

    def _apply_glass(self):
        """应用毛玻璃模糊效果"""
        hwnd = int(self.winId())
        apply_blur(hwnd)
        apply_dark_mode(hwnd, self._dark)

    def _build_ui(self):
        """构建完整 UI 层级"""
        # 根布局
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # 标题栏
        self.title_bar = TitleBar()
        self.title_bar.close_clicked.connect(self._on_close)
        self.title_bar.dark_toggled.connect(self._toggle_dark_mode)
        self.title_bar.always_on_top_toggled.connect(self._toggle_always_on_top)
        root.addWidget(self.title_bar)

        # 内容卡片（毛玻璃容器）
        card = ContentCard()
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(24, 24, 24, 28)
        card_layout.setSpacing(8)

        # 计时显示
        self.timer_display = TimerDisplay()
        card_layout.addWidget(self.timer_display, alignment=Qt.AlignCenter)

        # 弹性间距
        card_layout.addSpacing(16)

        # 控制按钮
        self.control_panel = ControlPanel()
        self.control_panel.start_btn.clicked.connect(self._on_start)
        self.control_panel.pause_btn.clicked.connect(self._on_pause)
        self.control_panel.reset_btn.clicked.connect(self._on_reset)
        card_layout.addWidget(self.control_panel, alignment=Qt.AlignCenter)

        # 状态文字
        self.status_label = QLabel("准备就绪")
        self.status_label.setAlignment(Qt.AlignCenter)
        self.status_label.setObjectName("statusLabel")
        card_layout.addWidget(self.status_label)

        self._content_card = card
        root.addWidget(card)

    def _setup_tray(self):
        """创建系统托盘图标"""
        self._tray = QSystemTrayIcon(self)
        # 使用 emoji 作为图标（简单方案）
        icon_pixmap = self._create_tray_icon()
        self._tray.setIcon(QIcon(icon_pixmap))
        self._tray.setToolTip("🍅 番茄钟 — 准备就绪")

        # 右键菜单
        menu = QMenu()

        show_action = QAction("显示/隐藏", self)
        show_action.triggered.connect(self._toggle_visible)
        menu.addAction(show_action)

        menu.addSeparator()

        top_action = QAction("窗口置顶", self)
        top_action.setCheckable(True)
        top_action.triggered.connect(self._toggle_always_on_top)
        menu.addAction(top_action)

        menu.addSeparator()

        quit_action = QAction("退出", self)
        quit_action.triggered.connect(self._quit_app)
        menu.addAction(quit_action)

        self._tray.setContextMenu(menu)
        self._tray.activated.connect(self._on_tray_activated)
        self._tray.show()

    def _create_tray_icon(self):
        """生成简单的托盘图标（32x32 的番茄圆点）"""
        from PySide6.QtGui import QPixmap
        pix = QPixmap(32, 32)
        pix.fill(Qt.transparent)
        painter = QPainter(pix)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setBrush(QBrush(QColor("#FF6B6B")))
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(4, 4, 24, 24)
        painter.end()
        return pix

    # ── 按钮事件 ──────────────────────────────────

    def _on_start(self):
        if self.engine.state == PAUSED:
            self.engine.resume()
        else:
            self.engine.start()
        self._sync_ui()

    def _on_pause(self):
        self.engine.pause()
        self._sync_ui()

    def _on_reset(self):
        self.engine.reset()
        self._sync_ui()

    # ── 引擎回调 ──────────────────────────────────

    def _on_tick(self, remaining):
        self.timer_display.update_time(remaining, self.engine.total_seconds)

    def _on_state_change(self, state, mode):
        self._sync_ui()

    def _on_finish(self):
        """计时完成"""
        # 播放系统提示音
        self._play_sound()
        # 发送桌面通知
        self._show_notification()
        self._sync_ui()

    def _play_sound(self):
        """播放系统提示音"""
        try:
            import winsound
            winsound.MessageBeep(winsound.MB_ICONINFORMATION)
        except Exception:
            pass

    def _show_notification(self):
        """显示桌面通知"""
        try:
            self._tray.showMessage(
                "🍅 番茄钟",
                "专注时间结束，休息一下吧～",
                QSystemTrayIcon.Information,
                5000,
            )
        except Exception:
            pass

    # ── UI 同步 ────────────────────────────────────

    def _sync_ui(self):
        """将引擎状态同步到 UI"""
        state = self.engine.state
        remaining = self.engine.remaining
        total = self.engine.total_seconds

        self.timer_display.update_time(remaining, total)
        self.timer_display.set_mode(self.engine.mode_label, self.engine.pomodoro_count)
        self._update_status_label()

        # 按钮状态
        if state == IDLE:
            self.control_panel.set_idle()
        elif state == PAUSED:
            self.control_panel.set_paused(True)
        else:
            self.control_panel.set_running(True)

        # 托盘提示
        if state == IDLE:
            self._tray.setToolTip("🍅 番茄钟 — 准备就绪")
        elif state == PAUSED:
            self._tray.setToolTip("⏸ 已暂停")
        else:
            mins, secs = divmod(max(0, remaining), 60)
            self._tray.setToolTip(
                f"{self.engine.mode_label} — {mins:02d}:{secs:02d}"
            )

    def _update_status_label(self):
        state = self.engine.state
        if state == IDLE:
            text = "准备开始专注"
        elif state == PAUSED:
            text = "已暂停"
        elif state == WORKING:
            n = self.engine.pomodoro_count + 1
            text = f"第 {n} 个番茄 — 保持专注"
        elif state == SHORT_BREAK:
            text = "短休息 — 放松一下"
        elif state == LONG_BREAK:
            text = "长休息 — 好好放松"
        else:
            text = ""

        if self._dark:
            self.status_label.setStyleSheet(
                f"color: {APPLE_SUBTEXT_DARK}; font-size: 13px; font-weight: 400; padding-top: 8px;"
            )
        else:
            self.status_label.setStyleSheet(
                f"color: {APPLE_SUBTEXT_LIGHT}; font-size: 13px; font-weight: 400; padding-top: 8px;"
            )
        self.status_label.setText(text)

    # ── 深色模式 ──────────────────────────────────

    def _toggle_dark_mode(self, dark: bool):
        self._dark = dark
        self.timer_display.set_dark(dark)
        self.control_panel.set_dark(dark)
        self._content_card.set_dark(dark)
        self.title_bar.set_dark(dark)
        self._update_status_label()
        self._apply_blur_for_mode()
        apply_dark_mode(int(self.winId()), dark)

    def _apply_blur_for_mode(self):
        """重试毛玻璃效果"""
        hwnd = int(self.winId())
        apply_blur(hwnd)

    # ── 置顶 ──────────────────────────────────────

    def _toggle_always_on_top(self, on: bool = None):
        if on is None:
            on = not self._always_on_top
        self._always_on_top = on
        flags = self.windowFlags()
        if on:
            flags |= Qt.WindowStaysOnTopHint
        else:
            flags &= ~Qt.WindowStaysOnTopHint
        self.setWindowFlags(flags)
        self.show()  # 重新显示以使 flags 生效

    # ── 托盘 ──────────────────────────────────────

    def _on_tray_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self._toggle_visible()

    def _toggle_visible(self):
        if self.isVisible():
            self.hide()
        else:
            self.show()
            self.raise_()
            self.activateWindow()

    # ── 计时循环 ──────────────────────────────────

    def _tick_loop(self):
        if self.engine.is_running:
            self.engine.tick()
            self._sync_ui()

    # ── 关闭 ──────────────────────────────────────

    def _on_close(self):
        """关闭按钮 → 隐藏到托盘"""
        self.hide()

    def _quit_app(self):
        """真正的退出"""
        self._tick_timer.stop()
        self._tray.hide()
        QApplication.quit()

    # ── 窗口事件 ──────────────────────────────────

    def showEvent(self, event):
        super().showEvent(event)
        # 延迟应用毛玻璃（确保窗口句柄已创建）
        QTimer.singleShot(100, self._apply_glass)


# ── 全局样式 ──────────────────────────────────────

GLOBAL_STYLESHEET = """
* {
    font-family: -apple-system, "Segoe UI", "Microsoft YaHei", "PingFang SC", sans-serif;
}

QWidget {
    background: transparent;
}

QLabel {
    background: transparent;
}
"""


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("番茄钟")
    app.setQuitOnLastWindowClosed(False)  # 关闭窗口不退出，隐藏到托盘

    # 设置全局字体
    font = QFont()
    font.setFamilies([
        "-apple-system", "Segoe UI", "Microsoft YaHei",
        "PingFang SC", "SF Pro Text", "Inter", "sans-serif",
    ])
    font.setPixelSize(14)
    app.setFont(font)

    app.setStyleSheet(GLOBAL_STYLESHEET)

    # 高 DPI 自动支持（Qt6 默认启用）
    app.setApplicationDisplayName("番茄钟")

    window = PomodoroApp()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
