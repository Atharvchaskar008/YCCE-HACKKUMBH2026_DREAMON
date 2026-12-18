"""Exercise the Vercel entry point with empty, isolated storage."""
from collections import Counter
from http.server import ThreadingHTTPServer
import json
import runpy
from threading import Thread
from urllib.request import urlopen

import server


def test_hosted_history_survives_cold_start(tmp_path, monkeypatch):
    monkeypatch.setattr(server, "RUNS_DIR", tmp_path)
    monkeypatch.setenv("DREAMON_RUNS_DIR", str(tmp_path))
    store = server.RunStore()
    monkeypatch.setattr(server, "STORE", store)
    entry = server.ROOT / "api" / "index.py"
    handler = runpy.run_path(str(entry))["handler"]
    with ThreadingHTTPServer((server.HOST, 0), handler) as http:
        thread = Thread(target=http.serve_forever, daemon=True)
        thread.start()

        def get(path):
            with urlopen(f"http://{server.HOST}:{http.server_port}/api/index/api/{path}",
                         timeout=10) as response:
                return json.load(response)

        try:
            runs = get("runs")["runs"]
            assert len({r["run_id"] for r in runs}) == 74
            assert Counter(r["feature"] for r in runs) == {
                "habitat": 69, "critical_habitat": 4, "pipeline": 1,
            }
            for summary in runs:
                rid = summary["run_id"]
                result = get("runs/" + rid)
                assert result["demo"] and result["metrics"]
                assert all(result[key] == value for key, value in summary.items())
                assert get("export/" + rid + ".json") == result
        finally:
            http.shutdown()
            thread.join(timeout=10)

    assert not list(tmp_path.iterdir())
    local = server.RunStore()
    assert local.list() == []
    local.save(dict(result, run_id="new-run", demo=False))
    cold = server.RunStore()
    monkeypatch.setattr(server, "STORE", cold)
    runpy.run_path(str(entry))
    cold.load_demo(server.ROOT / "data" / "dashboard-demo.json.gz")
    assert cold.list()[0]["run_id"] == "new-run"
    assert cold.list()[1:] == runs
