import random
import time
import threading


class AdaptiveThrottle:
    def __init__(self, base_delay: float = 0.3, max_delay: float = 30.0):
        self.base_delay = base_delay
        self.max_delay = max_delay
        self.current_delay = base_delay
        self.consecutive_throttles = 0
        self._lock = threading.Lock()

    def wait(self):
        delay = self.current_delay * random.uniform(0.8, 1.2)
        time.sleep(delay)

    def report_throttle(self):
        with self._lock:
            self.consecutive_throttles += 1
            self.current_delay = min(
                self.base_delay * (2 ** self.consecutive_throttles),
                self.max_delay,
            )

    def report_success(self):
        with self._lock:
            self.consecutive_throttles = max(0, self.consecutive_throttles - 1)
            if self.consecutive_throttles == 0:
                self.current_delay = self.base_delay
