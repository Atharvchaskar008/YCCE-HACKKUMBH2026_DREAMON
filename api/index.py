"""Vercel serverless entry point.

DREAMON is built to run as one local process (`python server.py`), and that
remains the real laboratory: every module, every simulation, no time limit.
This file exists only so a reviewer can open the dashboard from a link without
first cloning the repository.

Two differences on the hosted copy, both forced by the platform and both stated
on the page itself:

* Bundled demo analyses survive cold starts. New runs in /tmp are temporary.
* A serverless function is cut off after a fixed number of seconds. The lighter
  modules finish comfortably; the century-long population simulation and the
  coupled four-stage pipeline do not, and will time out. They are the reason the
  local server is the one to demonstrate.

The handler itself is the identical class the local server uses - the hosted
copy runs the same code, not a cut-down version of it.
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# The run store must live somewhere writable before server.py is imported.
os.environ.setdefault("DREAMON_RUNS_DIR", "/tmp/dreamon-runs")

from server import Handler as _LocalHandler, STORE  # noqa: E402

STORE.load_demo(ROOT / "data" / "dashboard-demo.json.gz")

# Vercel routes every request through this one function, so by the time the
# handler runs, the path has been rewritten to /api/index/<original>. The local
# server never sees that prefix, so it is stripped here instead of teaching
# every route about the hosting arrangement.
_PREFIX = "/api/index"


class handler(_LocalHandler):  # noqa: N801 - Vercel requires this exact name
    @property
    def path(self):
        raw = self._raw_path
        if raw == _PREFIX:
            return "/"
        if raw.startswith(_PREFIX + "/"):
            rest = raw[len(_PREFIX):]
            return rest if rest.startswith("/") else "/" + rest
        if raw.startswith(_PREFIX + "?"):
            return "/" + raw[len(_PREFIX):]
        return raw

    @path.setter
    def path(self, value):
        self._raw_path = value

