"""One in-flight synthetic workpiece, with exactly-once simulated routing."""

import math

from inspection_ros.cell_logic import CellLogic


class CycleLogic:
    WAITING, RELEASED, REVIEW_BUFFER, REJECT_BUFFER, SAFETY_HOLD = range(5)

    def __init__(self, timeout):
        self.timeout = CellLogic(timeout).timeout
        self.cycle_id = None
        self.key = None
        self.last_stamp = 0
        self.started = None
        self.state = self.WAITING
        self.reason = "idle"
        self.counts = [0, 0, 0, 0]

    def begin(self, cycle_id, key, wall):
        stamp, frame = key
        if self.pending:
            raise RuntimeError("a workpiece is already in flight")
        if not cycle_id or not frame or stamp <= self.last_stamp or not math.isfinite(wall):
            raise ValueError("arrival must have a new, positive acquisition stamp")
        self.cycle_id, self.key, self.last_stamp = cycle_id, key, stamp
        self.started = wall
        self.state, self.reason = self.WAITING, "awaiting_decision"

    @property
    def pending(self):
        return self.cycle_id is not None and self.state == self.WAITING

    def _finish(self, state, reason):
        self.state, self.reason = state, reason
        self.counts[state - 1] += 1
        return True

    def expire(self, now, wall):
        if not self.pending:
            return False
        stamp, _ = self.key
        if (not math.isfinite(wall) or wall < self.started
                or wall - self.started >= self.timeout
                or now < stamp or (now - stamp) * 1e-9 >= self.timeout):
            return self._finish(self.SAFETY_HOLD, "timeout_or_clock")
        return False

    def decide(self, key, code, length, width, now, wall):
        # Check the deadline even if the timer has not yet run.
        if self.expire(now, wall):
            return True
        if not self.pending or key != self.key:
            return False
        # Reuse the existing decision validity contract.
        check = CellLogic(self.timeout)
        check.update(code, length, width, key[0], now, wall, key)
        if check.state == 0:
            return self._finish(self.SAFETY_HOLD, "invalid_decision")
        return self._finish(check.state, ("", "accept", "review", "reject")[check.state])
