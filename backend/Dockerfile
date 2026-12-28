FROM python:3.12-slim AS geoip
# DB-IP City Lite is free under CC BY 4.0 and updated monthly. Download at
# image-build time (never commit the 120 MB MMDB to Git), trying the current
# month and then the previous month early in a month. See
# docs/LOGIN_GEO_BLOCKING.md for attribution/update/rollback instructions.
RUN python - <<'PY'
import gzip
import hashlib
import shutil
import urllib.request
from datetime import date
from pathlib import Path

out_dir = Path("/geoip")
out_dir.mkdir(parents=True, exist_ok=True)
today = date.today()
months = []
year, month = today.year, today.month
for _ in range(2):
    months.append((year, month))
    month -= 1
    if month == 0:
        year, month = year - 1, 12

last_error = None
for year, month in months:
    label = f"{year:04d}-{month:02d}"
    url = f"https://download.db-ip.com/free/dbip-city-lite-{label}.mmdb.gz"
    gz_path = out_dir / "dbip-city-lite.mmdb.gz"
    mmdb_path = out_dir / "dbip-city-lite.mmdb"
    try:
        print(f"Downloading DB-IP City Lite {label}")
        request = urllib.request.Request(url, headers={"User-Agent": "orbitDesk-geoip-build/1.0"})
        with urllib.request.urlopen(request, timeout=120) as response, gz_path.open("wb") as fh:
            shutil.copyfileobj(response, fh)
        if gz_path.stat().st_size < 10_000_000:
            raise RuntimeError(f"downloaded GeoIP archive too small: {gz_path.stat().st_size}")
        with gzip.open(gz_path, "rb") as src, mmdb_path.open("wb") as dst:
            shutil.copyfileobj(src, dst)
        gz_path.unlink()
        size = mmdb_path.stat().st_size
        if size < 50_000_000:
            raise RuntimeError(f"decompressed GeoIP database too small: {size}")
        digest = hashlib.sha256(mmdb_path.read_bytes()).hexdigest()
        (out_dir / "dbip-city-lite.version.txt").write_text(
            f"DB-IP City Lite {label}\nSource: {url}\nSHA256: {digest}\nSize: {size}\n"
        )
        (out_dir / "ATTRIBUTION.txt").write_text(
            "IP geolocation by DB-IP (https://db-ip.com), "
            "licensed under CC BY 4.0 "
            "(https://creativecommons.org/licenses/by/4.0/).\n"
        )
        print(f"Installed DB-IP City Lite {label}: {size} bytes sha256={digest}")
        break
    except Exception as exc:  # try previous month, then fail the build
        last_error = exc
        print(f"Could not install {label}: {type(exc).__name__}: {exc}")
        gz_path.unlink(missing_ok=True)
        mmdb_path.unlink(missing_ok=True)
else:
    raise SystemExit(f"GeoIP database download failed: {last_error}")
PY

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 LOGIN_GEO_MODE=ontario LOGIN_GEO_DB_PATH=/srv/geoip/dbip-city-lite.mmdb
WORKDIR /srv

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY --from=geoip /geoip ./geoip

# Source archives may carry restrictive modes; the unprivileged runtime user
# must be able to read the application and GeoIP database.
RUN chmod -R a+rX /srv/app /srv/geoip
# Run as an unprivileged user.
RUN useradd --system --no-create-home appuser
USER appuser

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
