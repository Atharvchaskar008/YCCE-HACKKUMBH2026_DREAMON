"""Rebuild the offline sample from the official archive. Requires Pillow only here."""
import csv
import hashlib
import sys
import zipfile
from decimal import Decimal
from pathlib import Path

from PIL import Image


DATA = Path(__file__).resolve().parents[2] / "real_data" / "habitat"
SHA256 = "00513224583665ec0f2f955a4ec252730c4deb2004cce9e793492a3f26df4dcf"


def extract(path):
    if hashlib.sha256(path.read_bytes()).hexdigest() != SHA256:
        raise ValueError("Expected the verified wc2.1_10m_bio.zip archive")
    with (DATA / "central_india_tiger_climate_elev.csv").open(newline="") as src:
        rows = list(csv.DictReader(src))
    with zipfile.ZipFile(path) as archive:
        for band, field in [(1, "bio1_c"), (12, "bio12_mm")]:
            with archive.open(f"wc2.1_10m_bio_{band}.tif") as stream, Image.open(stream) as im:
                if im.size != (2160, 1080) or im.tag_v2[33922][3:5] != (-180, 90):
                    raise ValueError("Unexpected global grid")
                for row in rows:
                    # Containing pixel, east/south at exact boundaries.
                    x = int((Decimal(row["lon"]) + 180) * 6)
                    y = int((90 - Decimal(row["lat"])) * 6)
                    value = im.getpixel((x, y))
                    if not (-90 <= value <= 60 if band == 1 else 0 <= value <= 20000):
                        raise ValueError(f"Missing or invalid BIO{band} at {x}, {y}")
                    row[field] = round(value, 5)
    with (DATA / "worldclim_bio_central_india.csv").open("w", newline="") as out:
        writer = csv.DictWriter(out, ["row", "col", "lat", "lon", "bio1_c", "bio12_mm"],
                                extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    extract(Path(sys.argv[1]))
