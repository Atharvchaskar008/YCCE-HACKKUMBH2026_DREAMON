"""Start a temporary detector preview using the unmodified DREAMON handler."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory

import server


def main():
    with TemporaryDirectory(prefix="dreamon-preview-") as temporary:
        server.RUNS_DIR = Path(temporary)
        server.STORE = server.RunStore()
        server.FEATURES["critical_habitat"] = {
            "label": "Critical Habitat Detector",
            "blurb": "Wildlife Connectivity & Fragmentation Analysis",
        }
        server.DEFAULT_FEATURE = "critical_habitat"
        server.PORT = int(os.environ.get("DREAMON_PORT", "8766"))
        print(f"Detector: http://{server.HOST}:{server.PORT}/features/critical_habitat/preview.html")
        print("Temporary preview. Export results before stopping.")
        server.main()


if __name__ == "__main__":
    main()
