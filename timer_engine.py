"""
计时引擎 — 纯逻辑层，不依赖 tkinter

状态机:
  IDLE → WORKING → SHORT_BREAK → WORKING → ... (每4个番茄变 LONG_BREAK)
  任意计时状态 → PAUSED → 恢复原状态

回调:
  on_tick(remaining_seconds) — 每秒调用
  on_state_change(state, mode) — 状态切换时调用
  on_finish() — 计时正常结束时调用
"""

import time

# 状态常量
IDLE = "idle"
WORKING = "working"
SHORT_BREAK = "short_break"
LONG_BREAK = "long_break"
PAUSED = "paused"

MODE_LABELS = {
    WORKING: "专注中...",
    SHORT_BREAK: "短休息",
    LONG_BREAK: "长休息",
    IDLE: "准备就绪",
    PAUSED: "已暂停",
}


class PomodoroEngine:
    """番茄钟计时引擎"""

    def __init__(self, settings=None):
        """
        settings: dict with keys work_duration, short_break, long_break, long_break_interval
        """
        s = settings or {}
        self.work_duration = s.get("work_duration", 25) * 60
        self.short_break_duration = s.get("short_break", 5) * 60
        self.long_break_duration = s.get("long_break", 15) * 60
        self.long_break_interval = s.get("long_break_interval", 4)

        # 运行时状态
        self.state = IDLE
        self.mode = IDLE         # 暂停前/当前的真实模式
        self.remaining = 0       # 剩余秒数
        self.total_seconds = 0   # 当前时段总秒数
        self.pomodoro_count = 0  # 已完成的番茄数（本轮）
        self._start_timestamp = None  # 计时开始的实际时间戳（用于跨进程恢复）

        # 回调
        self.on_tick = None          # callable(remaining_seconds)
        self.on_state_change = None  # callable(state, mode)
        self.on_finish = None        # callable()

    # ── 属性 ──────────────────────────────────────

    @property
    def is_running(self):
        return self.state in (WORKING, SHORT_BREAK, LONG_BREAK)

    @property
    def mode_label(self):
        return MODE_LABELS.get(self.mode, "未知")

    # ── 操作 ──────────────────────────────────────

    def start(self):
        """开始一个番茄（从 IDLE 进入 WORKING）"""
        if self.state not in (IDLE, PAUSED):
            return
        if self.state == IDLE:
            self.mode = WORKING
            self.remaining = self.work_duration
            self.total_seconds = self.work_duration
        self._resume_from_pause()
        self._notify_state()

    def pause(self):
        """暂停当前计时"""
        if self.state not in (WORKING, SHORT_BREAK, LONG_BREAK):
            return
        self.mode = self.state  # 记住暂停前的模式
        self.state = PAUSED
        self._notify_state()

    def resume(self):
        """从暂停恢复"""
        if self.state != PAUSED:
            return
        self._resume_from_pause()
        self._notify_state()

    def _resume_from_pause(self):
        self.state = self.mode
        self._start_timestamp = time.time()

    def reset(self):
        """重置到 IDLE 状态"""
        self.state = IDLE
        self.mode = IDLE
        self.remaining = 0
        self.total_seconds = 0
        self._start_timestamp = None
        self._notify_state()
        if self.on_tick:
            self.on_tick(0)

    def skip(self):
        """跳过当前时段，直接进入下一阶段"""
        if self.state in (WORKING, SHORT_BREAK, LONG_BREAK):
            self.remaining = 0
            self._finish_current()

    # ── 核心 tick ─────────────────────────────────

    def tick(self):
        """由外部定时器调用（每秒一次），返回剩余秒数"""
        if self.state not in (WORKING, SHORT_BREAK, LONG_BREAK):
            return self.remaining

        self.remaining -= 1
        if self.on_tick:
            self.on_tick(self.remaining)

        if self.remaining <= 0:
            self._finish_current()

        return self.remaining

    def _finish_current(self):
        """当前时段结束，进入下一阶段"""
        finished_mode = self.state

        if self.state == WORKING:
            self.pomodoro_count += 1
            # 每 N 个番茄进入长休息
            if self.pomodoro_count % self.long_break_interval == 0:
                self.state = LONG_BREAK
                self.mode = LONG_BREAK
                self.total_seconds = self.long_break_duration
                self.remaining = self.long_break_duration
            else:
                self.state = SHORT_BREAK
                self.mode = SHORT_BREAK
                self.total_seconds = self.short_break_duration
                self.remaining = self.short_break_duration
        else:
            # 休息结束，进入下一个工作时间
            self.state = WORKING
            self.mode = WORKING
            self.total_seconds = self.work_duration
            self.remaining = self.work_duration

        self._start_timestamp = time.time()
        self._notify_state()

        if self.on_finish:
            self.on_finish()

    # ── 状态查询 ──────────────────────────────────

    def get_state(self):
        return {
            "state": self.state,
            "mode": self.mode,
            "remaining_seconds": self.remaining,
            "total_seconds": self.total_seconds,
            "pomodoro_count": self.pomodoro_count,
            "mode_label": self.mode_label,
            "is_running": self.is_running,
        }

    # ── 内部 ──────────────────────────────────────

    def _notify_state(self):
        if self.on_state_change:
            self.on_state_change(self.state, self.mode)
