"""Lightweight frame-time monitor: rolling averages, 95th percentile and worst case per segment."""
import time
from collections import deque


class PerfMonitor:
    def __init__(self, window=180):
        self.window = window
        self.seg = {}
        self._t0 = {}
        self.frame_times = deque(maxlen=window)
        self._last = None

    def begin(self, name):
        self._t0[name] = time.perf_counter()

    def end(self, name):
        t = time.perf_counter() - self._t0.pop(name, time.perf_counter())
        self.seg.setdefault(name, deque(maxlen=self.window)).append(t * 1000.0)

    def frame(self):
        """Call once per frame to record the full frame interval (includes GPU/vsync wait)."""
        now = time.perf_counter()
        if self._last is not None:
            self.frame_times.append((now - self._last) * 1000.0)
        self._last = now

    @staticmethod
    def stats(vals):
        if not vals:
            return 0.0, 0.0, 0.0
        v = sorted(vals)
        return sum(v) / len(v), v[int(len(v) * 0.95)], v[-1]

    def report_lines(self):
        avg, p95, mx = self.stats(self.frame_times)
        fps = 1000.0 / avg if avg else 0.0
        lines = ["%d FPS  frame %.1f ms  p95 %.1f  worst %.1f" % (fps, avg, p95, mx)]
        for name, vals in self.seg.items():
            a, p, m = self.stats(vals)
            lines.append("%-8s %5.2f ms  p95 %5.2f  max %5.1f" % (name, a, p, m))
        return lines
