from datetime import datetime
import time
import requests

from checks import Check, create_result


class WebsiteCheck(Check):
    def __init__(self, url, timeout=5, slow_ms=1500, user_agent="PySentinel/4.0"):
        super().__init__(f"Website: {url}")
        self.url = url
        self.timeout = timeout
        self.slow_ms = slow_ms
        self.user_agent = user_agent

    def run(self):
        ts = datetime.now().astimezone().isoformat(timespec="seconds")
        code = None
        ms = None
        bad = False
        t0 = time.perf_counter()

        try:
            resp = requests.get(
                self.url,
                timeout=self.timeout,
                headers={"User-Agent": self.user_agent},
                allow_redirects=False,
            )
            ms = round((time.perf_counter() - t0) * 1000, 1)
            code = resp.status_code
            msg = f"HTTP {code} in {ms} ms"

            if 200 <= code < 300:
                if ms > self.slow_ms:
                    st = "WARN"
                    msg += f" (slower than {self.slow_ms:g} ms)"
                else:
                    st = "OK"
            elif 300 <= code < 400:
                st = "WARN"
                msg += " (redirect, not followed)"
            else:
                st = "FAIL"
        # Timeout before ConnectionError since ConnectTimeout inherits from it
        except requests.exceptions.Timeout:
            st = "FAIL"
            bad = True
            msg = f"Request timed out after {self.timeout:g} seconds."
        except requests.exceptions.ConnectionError:
            st = "FAIL"
            bad = True
            msg = "Could not establish a connection."
        except (requests.exceptions.RequestException, ValueError) as exc:
            # ValueError catches some malformed hostnames
            st = "FAIL"
            bad = True
            msg = f"HTTP request failed: {exc}"

        # print("web check:", self.url, st, code, ms)
        out = create_result(self.name, st, msg, operational_error=bad)
        out["timestamp"] = ts
        out["url"] = self.url
        out["status_code"] = code
        out["response_ms"] = ms
        return out
