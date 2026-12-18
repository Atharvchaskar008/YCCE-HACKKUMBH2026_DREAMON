"""Use the current checkout even when a dashboard already owns port 8765."""
from http.server import ThreadingHTTPServer
from threading import Thread

import pytest


@pytest.fixture(scope="module")
def http_server(tmp_path_factory):
    import server as app

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(app, "RUNS_DIR", tmp_path_factory.mktemp("runs"))
        patch.setattr(app, "STORE", app.RunStore())
        with ThreadingHTTPServer((app.HOST, 0), app.Handler) as http:
            thread = Thread(target=http.serve_forever, daemon=True)
            thread.start()
            try:
                yield f"http://{app.HOST}:{http.server_port}"
            finally:
                http.shutdown()
                thread.join(timeout=10)
