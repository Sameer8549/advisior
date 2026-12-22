# Third-Party Dependency Licenses (`docs/THIRD_PARTY_LICENSES.md`)

Generated directly from installed metadata on `2026-12-22` (no dependencies modified):
- **Python runtime (`backend/requirements.prod.txt`):** `importlib.metadata` BFS across direct and transitive runtime dependencies (`48` installed packages on Python 3.11; `2` Python `<3.11`-only markers `async-timeout` and `exceptiongroup` are not installed on Python 3.11).
- **Frontend production (`frontend/package.json`):** `pnpm licenses list --prod --json` (`35` packages).

## Summary Counts by License

### Python Runtime Dependencies (48 installed)
| License | Count | Compatible with MIT Distribution? |
| :--- | ---: | :--- |
| `MIT` / `MIT License` / `MIT-0` / `MIT-CMU` | 15 | Yes (permissive) |
| `BSD-3-Clause` / `BSD License` | 14 | Yes (permissive) |
| `Apache-2.0` / `Apache Software License` | 9 | Yes (permissive; retain NOTICE where applicable) |
| `MPL-2.0` / `Mozilla Public License 2.0 (MPL 2.0)` | 3 | Yes (weak file-level copyleft; keep unmodified MPL files under MPL-2.0) |
| `PSF-2.0` / `Python Software Foundation License` | 2 | Yes (permissive) |
| `Apache-2.0 AND MIT` | 1 | Yes (permissive) |
| `Apache-2.0 OR BSD-3-Clause` | 1 | Yes (permissive) |
| `BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0` | 1 | Yes (permissive) |
| **Python `<3.11`-only markers not installed** (`async-timeout`, `exceptiongroup`) | 2 | Not installed on Python 3.11 |

### Frontend Production Dependencies (35 packages)
| License | Count | Compatible with MIT Distribution? |
| :--- | ---: | :--- |
| `MIT` | 16 | Yes (permissive) |
| `ISC` | 8 | Yes (permissive) |
| `OFL-1.1` (Anek self-hosted fonts) | 5 | Yes (font license; keep OFL notice, do not sell fonts standalone) |
| `BSD-3-Clause` | 3 | Yes (permissive) |
| `BSD-2-Clause` | 2 | Yes (permissive) |
| `(MIT OR Apache-2.0)` | 1 | Yes (permissive) |

## Flagged License Review (GPL / AGPL / LGPL / Unknown / Non-Commercial)

- **GPL / AGPL / LGPL software dependencies:** **None found** (`0` Python, `0` frontend).
- **Non-commercial software dependencies:** **None found** (`0` Python, `0` frontend). *(Note: Open-Meteo's **API free tier** is non-commercial — see `docs/LICENSES.md` §1 — and is a runtime data service, not a bundled library.)*
- **Weak copyleft (`MPL-2.0` — 3 Python packages: `certifi`, `py-vapid`, `pywebpush`):** Does **not** conflict with distributing Advisior's code under MIT because MPL-2.0 is file-level copyleft. We do not modify these libraries; preserve their upstream MPL-2.0 notices.
- **Not installed on Python 3.11 (`async-timeout`, `exceptiongroup`):** Appear in BFS only via `<3.11` environment markers from `aiohttp`/`anyio`; neither is installed in `python:3.11-slim` or `backend/.venv`. No action needed.

---

## Python Runtime Packages (`backend/requirements.prod.txt`)

| Name | Version | License | Scope |
| :--- | :--- | :--- | :--- |
| `aiohappyeyeballs` | `2.7.1` | `Python Software Foundation License` | transitive |
| `aiohttp` | `3.14.5` | `Apache-2.0 AND MIT` | transitive |
| `aiosignal` | `1.4.0` | `Apache Software License` | transitive |
| `annotated-doc` | `0.0.7` | `MIT` | transitive |
| `annotated-types` | `0.8.0` | `MIT` | transitive |
| `anyio` | `4.16.0` | `MIT` | transitive |
| `attrs` | `26.1.0` | `MIT` | transitive |
| `certifi` | `2026.11.20` | `Mozilla Public License 2.0 (MPL 2.0)` | transitive |
| `cffi` | `2.1.1` | `MIT-0` | transitive |
| `charset-normalizer` | `3.5.3` | `MIT` | transitive |
| `click` | `8.5.1` | `BSD-3-Clause` | transitive |
| `cloudpickle` | `3.1.3` | `BSD-3-Clause` | transitive |
| `cryptography` | `51.0.1` | `Apache-2.0 OR BSD-3-Clause` | transitive |
| `fastapi` | `0.166.0` | `MIT` | direct |
| `frozenlist` | `1.8.0` | `Apache-2.0` | transitive |
| `h11` | `0.16.0` | `MIT License` | transitive |
| `http-ece` | `1.2.1` | `MIT License` | transitive |
| `httpcore` | `1.0.9` | `BSD-3-Clause` | transitive |
| `httpx` | `0.29.0` | `BSD-3-Clause` | direct |
| `idna` | `3.21` | `BSD-3-Clause` | transitive |
| `joblib` | `1.6.0` | `BSD-3-Clause` | direct |
| `multidict` | `7.2.1` | `Apache-2.0` | transitive |
| `narwhals` | `2.31.0` | `MIT` | transitive |
| `numpy` | `2.4.6` | `BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0` | direct |
| `opentelemetry-api` | `1.46.1` | `Apache-2.0` | transitive |
| `pandas` | `3.1.2` | `BSD-3-Clause` | direct |
| `pillow` | `13.0.0` | `MIT-CMU` | direct |
| `propcache` | `0.5.4` | `Apache-2.0` | transitive |
| `py-vapid` | `1.9.6` | `MPL-2.0` | transitive |
| `pycparser` | `3.12` | `BSD-3-Clause` | transitive |
| `pydantic` | `2.14.4` | `MIT` | direct |
| `pydantic-core` | `2.50.5` | `MIT` | transitive |
| `pydantic-settings` | `2.16.4` | `MIT` | direct |
| `python-dateutil` | `4.0.0` | `BSD-3-Clause` | transitive |
| `python-dotenv` | `1.2.4` | `BSD-3-Clause` | direct |
| `python-multipart` | `0.0.34` | `Apache-2.0` | direct |
| `pywebpush` | `2.5.0` | `MPL-2.0` | direct |
| `requests` | `2.34.2` | `Apache Software License` | transitive |
| `scikit-learn` | `1.9.1` | `BSD-3-Clause` | direct |
| `scipy` | `1.17.1` | `BSD License` | transitive |
| `starlette` | `1.10.0` | `BSD-3-Clause` | transitive |
| `threadpoolctl` | `3.8.0` | `BSD-3-Clause` | transitive |
| `typing-extensions` | `4.16.0` | `PSF-2.0` | transitive |
| `typing-inspection` | `0.4.5` | `MIT` | transitive |
| `tzdata` | `2026.6` | `Apache-2.0` | transitive |
| `urllib3` | `2.8.0` | `MIT` | transitive |
| `uvicorn` | `0.56.0` | `BSD-3-Clause` | direct |
| `yarl` | `1.25.1` | `Apache-2.0` | transitive |

## Frontend Production Packages (`frontend/package.json`)

| Name | Version | License |
| :--- | :--- | :--- |
| `@fontsource/anek-devanagari` | `5.3.1` | `OFL-1.1` |
| `@fontsource/anek-kannada` | `5.3.1` | `OFL-1.1` |
| `@fontsource/anek-latin` | `5.3.1` | `OFL-1.1` |
| `@fontsource/anek-tamil` | `5.3.1` | `OFL-1.1` |
| `@fontsource/anek-telugu` | `5.3.1` | `OFL-1.1` |
| `@mapbox/jsonlint-lines-primitives` | `2.0.3` | `MIT` |
| `@mapbox/point-geometry` | `1.1.0` | `ISC` |
| `@mapbox/tiny-sdf` | `2.3.0` | `BSD-2-Clause` |
| `@mapbox/unitbezier` | `1.0.0` | `BSD-2-Clause` |
| `@mapbox/vector-tile` | `3.0.0` | `BSD-3-Clause` |
| `@maplibre/geojson-vt` | `7.1.1` | `ISC` |
| `@maplibre/maplibre-gl-style-spec` | `27.6.0` | `ISC` |
| `@maplibre/mlt` | `1.6.1` | `(MIT OR Apache-2.0)` |
| `@maplibre/vt-pbf` | `4.3.5` | `MIT` |
| `@types/geojson` | `7946.0.16` | `MIT` |
| `@types/react` | `19.2.14` | `MIT` |
| `bidi-js` | `1.1.0` | `MIT` |
| `csstype` | `3.2.3` | `MIT` |
| `earcut` | `3.2.5` | `ISC` |
| `gl-matrix` | `3.4.4` | `MIT` |
| `json-stringify-pretty-compact` | `4.0.0` | `MIT` |
| `kdbush` | `4.1.0` | `ISC` |
| `maplibre-gl` | `6.23.0` | `BSD-3-Clause` |
| `minimist` | `1.2.8` | `MIT` |
| `murmurhash-js` | `1.0.0` | `MIT` |
| `pbf` | `5.2.1` | `BSD-3-Clause` |
| `potpack` | `2.1.0` | `ISC` |
| `protocol-buffers-schema` | `3.6.1` | `MIT` |
| `quickselect` | `3.0.0` | `ISC` |
| `react` | `19.2.4` | `MIT` |
| `react-dom` | `19.2.4` | `MIT` |
| `require-from-string` | `2.0.2` | `MIT` |
| `scheduler` | `0.27.0` | `MIT` |
| `tinyqueue` | `3.0.0` | `ISC` |
| `zustand` | `5.1.0` | `MIT` |
