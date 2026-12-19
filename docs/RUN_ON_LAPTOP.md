# Running SoilGrids India Grid Extraction on Your Laptop

If this repository was checked out without a working GDAL/`rasterio` installation or without network access to ISRIC, regenerate the compressed India SoilGrids archive on your laptop with the steps below.

> **Why offline pre-sampling?** ISRIC's SoilGrids REST API (`https://rest.isric.org/`) is marked beta without an uptime guarantee and enforces a fair-use limit of 5 requests/minute, so the app never depends on it at runtime. Instead, all 144 layers (8 properties × 6 standard depths × `mean`/`Q0.05`/`Q0.95`) are pre-sampled once over India into a `< 20 MB` compressed NumPy archive (`backend/app/data/soil/soilgrids_india_v1.npz`).

## 1. Install Build-Only Geospatial Dependencies

The backend runtime (`backend/requirements.txt`) needs only `numpy`. To run the extraction script or live COG parity tests, install `backend/requirements-geo.txt` into `backend/.venv`:

### Windows (PowerShell)
```powershell
cd C:\dev\advisior\backend
.\.venv\Scripts\python.exe -m pip install -r requirements-geo.txt
```

*(PyPI ships prebuilt Windows `cp311-win_amd64` binary wheels for `rasterio==1.4.4` with bundled GDAL and `pyproj==3.7.2`, so no system OSGeo4W installer is needed.)*

### macOS / Linux
```bash
cd /path/to/advisior/backend
./.venv/bin/python -m pip install -r requirements-geo.txt
```

If binary wheels are unavailable for your OS/Python version, install GDAL first (`brew install gdal` on macOS or `sudo apt-get install gdal-bin libgdal-dev` on Debian/Ubuntu) and then install `rasterio` + `pyproj`.

## 2. Build the Compressed India Grid (`< 20 MB`)

Run from the repository root (`~45–90 s` over a standard broadband connection):

```powershell
cd C:\dev\advisior
.\backend\.venv\Scripts\python.exe scripts\build_soilgrids_india.py --step 0.10 --workers 6
```

This writes two versioned files:
- `backend/app/data/soil/soilgrids_india_v1.npz` (`0.10°` / `~11.1 km` resolution over `6.5°–37.5° N`, `68.0°–97.5° E`)
- `backend/app/data/soil/soilgrids_india_v1_meta.json` (grid axes, units, scaling divisors, resolution trade-off, SHA-256, and CC BY 4.0 / Poggio et al. 2021 citation)

### Resolution vs. File-Size Trade-off
- `--step 0.10` (`~11.1 km`, `311 × 296` cells): matches Open-Meteo ERA5-Land `0.1°` weather grids without overstating SoilGrids spatial precision; compresses to **~6–8 MB**.
- `--step 0.08` (`~8.9 km`, `388 × 369` cells): finer spatial grid while staying under ~14 MB if desired.

## 3. Verify Parity Against Direct SoilGrids COG Reads

Run the live verification suite once the `.npz` file is built:

```powershell
cd C:\dev\advisior\backend
.\.venv\Scripts\python.exe -m pytest tests\test_soil_estimate.py tests\test_live_soilgrids.py -v -m "live or not live"
```
