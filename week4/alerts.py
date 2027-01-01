import logging
import sys
from pathlib import Path


class AlertManager:
    # Alert after several failures in a row and report recovery.

    def __init__(self, log_path, threshold=2):
        self.threshold = threshold
        self.counts = {}
        self.alerted = set()

        p = Path(log_path).resolve()
        p.parent.mkdir(parents=True, exist_ok=True)
        self.logger = logging.getLogger(f"pysentinel.alerts.{p}")
        self.logger.setLevel(logging.INFO)
        self.logger.propagate = False
        self.close()  # never keep old handlers, or lines get duplicated

        fmt = logging.Formatter("%(asctime)s | %(message)s", "%Y-%m-%d %H:%M:%S")
        fh = logging.FileHandler(p, encoding="utf-8")
        sh = logging.StreamHandler(sys.stdout)
        # print("alert log:", p)
        for h in (fh, sh):
            h.setFormatter(fmt)
            self.logger.addHandler(h)

    def update(self, results):
        events = []
        seen = set()

        for res in results:
            name = res["name"]
            seen.add(name)

            if res["status"] == "FAIL":
                cnt = self.counts.get(name, 0) + 1
                self.counts[name] = cnt
                if cnt >= self.threshold and name not in self.alerted:
                    self.alerted.add(name)
                    events.append(("ALERT", name))
                    self.logger.info(
                        "ALERT | %s | Failed %d consecutive times", name, cnt
                    )
            else:
                # WARN means the check is reachable, so it also ends a failure streak
                if name in self.alerted:
                    self.alerted.remove(name)
                    events.append(("RECOVERED", name))
                    self.logger.info("RECOVERED | %s | Service operational again", name)
                self.counts[name] = 0

        # forget checks that were removed from the config
        stale = []
        for name in self.counts:
            if name not in seen:
                stale.append(name)
        for name in stale:
            del self.counts[name]
            self.alerted.discard(name)

        return events

    def close(self):
        handlers = list(self.logger.handlers)
        for h in handlers:
            self.logger.removeHandler(h)
            h.close()
