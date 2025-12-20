# Sentinel-2 Timeseries Downloader

Lightweight Python utilities for downloading Sentinel-2 L2A image time series through the Sentinel Hub Process and Catalog APIs. Includes single-bbox downloads, automatic date discovery, a mosaic mode for large areas, and ready-to-use evalscripts (RGB, NDVI, NDWI, false color).

## Features

- Single-bbox downloads with per-date or date-range selection
- Cloud filtering and retry logic
- Bbox validation with clear API-limit warnings
- Mosaic mode (3×3 tiling) for large areas
- Pluggable evalscripts (true color, NDVI, NDWI, false color)
- Progress bars and simple resume (skips existing outputs)

## Requirements

- Python 3.11+
- Sentinel Hub account with an OAuth access token
- Dependencies listed in requirements.txt (rasterio via conda is recommended)

## Quickstart

1) Clone and enter the project

```powershell
git clone https://github.com/YOUR_USERNAME/sentinel2-timeseries-downloader.git
cd sentinel2-timeseries-downloader
```

2) Install dependencies

```powershell
pip install -r requirements.txt
# If pip struggles with rasterio/GDAL, try:
conda install -c conda-forge rasterio pyproj numpy tqdm requests pyyaml
```

3) Create your config

```powershell
copy config.yaml.example config.yaml
# then edit config.yaml with your access token, bbox, crs, dates, etc.
```

4) Run from the repo root

```powershell
python src/find_available_dates.py       # list images in a date range
python src/download_sentinel2.py         # download dates (image_dates or image_range)
python src/download_sentinel2_mosaic.py  # tile + merge large areas
```

## Configuration (config.yaml)

- `access_token` (required): Sentinel Hub OAuth token. Refresh when expired.
- `bbox`: `[minx, miny, maxx, maxy]` in the CRS below.
- `crs`: URI format (e.g., `http://www.opengis.net/def/crs/EPSG/0/32630`).
- `max_cloud_coverage`: 0–100 filter.
- `target_resolution`: meters per pixel (e.g., 10).
- `image_dates`: explicit dates (YYYY-MM-DD). Used unless `image_range` is filled.
- `image_range`: `{ start, end }` to auto-discover dates; overrides `image_dates`.
- `output_dir`, `output_filename_template`, `max_retries` control output/retries.
- Mosaic-only: `output_format` (tiff or jpeg).
- `evalscript_path`: optional path to a custom evalscript (defaults to built-in true color).

The scripts read `config.yaml` from the current working directory. Run them from the repo root, or pass an absolute path if you copy the config elsewhere.

## Scripts

- [src/find_available_dates.py](src/find_available_dates.py): Lists available images and metadata for the configured date range and bbox.
- [src/download_sentinel2.py](src/download_sentinel2.py): Downloads one image per date using `image_dates` or `image_range`.
- [src/download_sentinel2_mosaic.py](src/download_sentinel2_mosaic.py): Splits a large bbox into a 3×3 grid, downloads tiles, and merges them.

## Evalscripts

Set `evalscript_path` in config to point to any file under [evalscripts](evalscripts). Included options: `true_color.js`, `false_color_infrared.js`, `ndvi.js`, `ndwi.js`.

Outputs:
- True/false-color scripts: 4-band outputs (RGB + dataMask)
- Index scripts (NDVI/NDWI): single-band FLOAT32 GeoTIFF

## Tips and limitations

- The Process API caps each side at 2500 px; the code warns and suggests fixes.
- Mosaic mode is ideal for larger AOIs; ensure `rasterio` and `numpy` are installed.
- If authentication fails, refresh the token and update `access_token`.
- Install via conda if GDAL/rasterio wheels fail on your platform.

## Project structure

- [src](src): Python scripts
- [evalscripts](evalscripts): ready-to-use evalscripts
- [output_examples](output_examples): sample outputs (safe to delete)
- [config.yaml.example](config.yaml.example): template; [config.yaml](config.yaml) is git-ignored
- [requirements.txt](requirements.txt): dependencies

## License

MIT — see [LICENSE](LICENSE).
