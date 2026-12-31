"""website uptime check"""

import time
from datetime import datetime

import requests

from checks import Check, create_result


class WebsiteCheck(Check):
    def __init__(self, url, timeout=5, slow_ms=1500, user_agent="PySentinel/3.0"):
        super().__init__(f"Website: {url}")
        self.url = url
        self.timeout = timeout
        self.slow_ms = slow_ms
        self.user_agent = user_agent

    def run(self):
        now = datetime.now().astimezone().isoformat(timespec="seconds")
        code = None
        ms = None
        error = False
        start = time.perf_counter()

        try:
            res = requests.get(
                self.url,
                timeout=self.timeout,
                headers={"User-Agent": self.user_agent},
                allow_redirects=False,
            )
            ms = round((time.perf_counter() - start) * 1000, 1)
            code = res.status_code
            detail = f"HTTP {code} in {ms} ms"

            if 200 <= code < 300:
                if ms > self.slow_ms:
                    status = "WARN"
                    detail += f" (slower than {self.slow_ms:g} ms)"
                else:
                    status = "OK"
            elif 300 <= code < 400:
                status = "WARN"
                detail += " (redirect, not followed)"
            else:
                status = "FAIL"
        # Timeout goes first: ConnectTimeout is also a ConnectionError
        except requests.exceptions.Timeout:
            status, error = "FAIL", True
            detail = f"Request timed out after {self.timeout:g} seconds."
        except requests.exceptions.ConnectionError:
            status, error = "FAIL", True
            detail = "Could not establish a connection."
        except (requests.exceptions.RequestException, ValueError) as err:
            # ValueError covers some malformed host names
            status, error = "FAIL", True
            detail = f"HTTP request failed: {err}"

        out = create_result(self.name, status, detail, operational_error=error)
        out.update(timestamp=now, url=self.url, status_code=code, response_ms=ms)
        return out
