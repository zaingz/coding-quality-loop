"""A small server with a controllable clock and two delivery callbacks."""
import heapq

UNDO_MS = 10_000
PUSH_MS = 10_000


class Outbox:
    def __init__(self, clock, chat, push):
        self.now = clock
        self.receivers = {"chat": chat, "push": push}
        self.deadlines = {}
        self.cancelled = set()
        self.receipts = set()
        self.jobs = []

    def accept(self, key, eligible=True):
        if key in self.deadlines:
            return
        self.deadlines[key] = self.now + (UNDO_MS if eligible else 0)
        for channel, delay in (("chat", UNDO_MS), ("push", PUSH_MS)):
            due = self.now + (delay if eligible else 0)
            for attempt in (due, due + 500):  # at-least-once queue
                heapq.heappush(self.jobs, (attempt, channel, key))

    def cancel(self, key):
        if self.now < self.deadlines[key]:
            self.cancelled.add(key)
            return True
        return False

    def pending(self):
        return {k: end - self.now for k, end in self.deadlines.items()
                if self.now < end and k not in self.cancelled}

    def advance(self, now):
        if now < self.now:
            raise ValueError("time cannot move backwards")
        while self.jobs and self.jobs[0][0] <= now:
            at, channel, key = heapq.heappop(self.jobs)
            if key in self.cancelled:
                continue
            if (key, channel) not in self.receipts:
                self.receivers[channel](key, at)
                self.receipts.add((key, channel))
        self.now = now
