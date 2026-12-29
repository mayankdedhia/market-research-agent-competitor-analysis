"""A process-local pool with one SQLite connection per worker."""

import logging
from threading import Event, Thread

from .service import Research

log = logging.getLogger(__name__)


class Workers:
    def __init__(self, directory, slots=3):
        self.research_class = Research
        self.directory = directory
        self.slots = slots
        self.stop = Event()
        self.wake = Event()
        self.threads = [
            Thread(target=self._loop, daemon=True, name=f"research-{i}")
            for i in range(slots)
        ]
        for thread in self.threads:
            thread.start()

    def _loop(self):
        while not self.stop.is_set():
            try:
                with self.research_class(self.directory, slots=self.slots) as desk:
                    while not self.stop.is_set():
                        self.wake.clear()
                        lease = desk.claim()
                        if lease:
                            desk.execute(lease)
                        else:
                            self.wake.wait(1)
            except Exception:
                log.exception("Research worker failed")
                self.stop.wait(1)

    def close(self):
        self.stop.set()
        self.wake.set()
        for thread in self.threads:
            thread.join(timeout=2)
