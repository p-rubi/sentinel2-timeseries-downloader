# Extension of download_sentinel2.py to support mosaic downloading with 3x3 grid tiling
# Uses same config.yaml structure with added image_range support
# Automatically splits a large bbox into 9 tiles (3x3 grid), downloads all tiles per date, and merges them into a single image. This is useful to exceed default sentinalhub api's max bbox limits.
# Supports image_range for automatic date selection. To avoid overwhelming number of images, limits to max 4 images per month and 1 per week. Yet, supervised date selected is recommended.

import requests
import json
import math
import yaml
from pyproj import Transformer
import os
from tqdm import tqdm
import rasterio
from rasterio.merge import merge
import numpy as np

with open("config.yaml", "r") as f:
    config = yaml.safe_load(f)

ACCESS_TOKEN = config["access_token"]
bbox = config["bbox"]
crs = config["crs"]
max_cloud_coverage = config["max_cloud_coverage"]
target_resolution = config["target_resolution"]
output_dir = config.get("output_dir", "output")
max_retries = config.get("max_retries", 3)
output_filename_template = config.get("output_filename_template", "merged_{date}.tif")
image_range = config.get("image_range", {"start": "", "end": ""})
output_format = config.get("output_format", "tiff")  # "tiff" or "jpeg"

MAX_DIMENSION = 2500
TILE_SIZE = MAX_DIMENSION * target_resolution

# Load evalscript from config if provided (keeps behaviour consistent with config.yaml.example)
evalscript = None
evalscript_path = config.get("evalscript_path")
if evalscript_path:
        try:
                with open(evalscript_path, "r", encoding="utf-8") as ef:
                        evalscript = ef.read()
        except Exception as e:
                print(f"Warning: could not read evalscript '{evalscript_path}': {e}. Using built-in evalscript.")

if not evalscript:
        # default inline evalscript used previously
        evalscript = '''
        //VERSION=3
        function setup(){
            return{
                input: ["B02", "B03", "B04", "dataMask"],
                output: {bands: 4}
            }
        }
        function evaluatePixel(sample){
            let gain = 2.5;
            return [sample.B04 * gain, sample.B03 * gain, sample.B02 * gain, sample.dataMask];
        }
        '''

# --- Helper: Generate 3x3 grid bboxes ---
def generate_grid_bboxes(center_bbox, tile_size):
    minx, miny, maxx, maxy = center_bbox
    bboxes = []
    # Calculate grid positions
    for row in range(3):
        for col in range(3):
            x0 = minx + (col - 1) * tile_size
            y0 = miny + (row - 1) * tile_size
            x1 = x0 + tile_size
            y1 = y0 + tile_size
            bboxes.append([x0, y0, x1, y1])
    return bboxes

# --- Helper: Download one tile ---
def create_payload(date, bbox, target_resolution):
    bbox_width_meters = bbox[2] - bbox[0]
    bbox_height_meters = bbox[3] - bbox[1]
    width = int(bbox_width_meters / target_resolution)
    height = int(bbox_height_meters / target_resolution)
    width = max(1, min(width, MAX_DIMENSION))
    height = max(1, min(height, MAX_DIMENSION))
    return {
        "input": {
            "bounds": {
                "bbox": bbox,
                "properties": {"crs": crs}
            },
            "data": [
                {
                    "dataFilter": {
                        "timeRange": {
                            "from": f"{date}T00:00:00Z",
                            "to": f"{date}T23:59:59Z"
                        },
                        "maxCloudCoverage": max_cloud_coverage
                    },
                    "type": "sentinel-2-l2a"
                }
            ]
        },
        "output": {
            "width": width,
            "height": height,
            "responses": [
                {
                    "identifier": "default",
                    "format": {"type": "image/tiff"}
                }
            ]
        },
        "evalscript": evalscript
    }

def download_tile(date, bbox, tile_idx, temp_dir):
    payload = create_payload(date, bbox, target_resolution)
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {ACCESS_TOKEN}"
    }
    url = "https://services.sentinel-hub.com/api/v1/process"
    filename = os.path.join(temp_dir, f"tile_{tile_idx}_{date}.tif")
    for attempt in range(1, max_retries + 1):
        try:
            response = requests.post(url, headers=headers, data=json.dumps(payload), timeout=120)
            if response.status_code == 200:
                with open(filename, "wb") as f:
                    f.write(response.content)
                return filename
            else:
                print(f"Attempt {attempt}: Failed to download tile {tile_idx} for {date} (HTTP {response.status_code})")
        except Exception as e:
            print(f"Attempt {attempt}: Error downloading tile {tile_idx} for {date}: {e}")
    return None

# --- Helper: Query available dates from image_range ---
def convert_bbox_to_epsg4326(bbox, crs):
    if crs.endswith("4326"):
        return bbox
    epsg_code = crs.split("/")[-1]
    transformer = Transformer.from_crs(f"EPSG:{epsg_code}", "EPSG:4326", always_xy=True)
    minx, miny = transformer.transform(bbox[0], bbox[1])
    maxx, maxy = transformer.transform(bbox[2], bbox[3])
    return [minx, miny, maxx, maxy]

def get_available_images_from_range(image_range, bbox, crs, max_cloud_coverage, access_token):
    if not image_range or not image_range.get("start") or not image_range.get("end"):
        return []
    catalog_url = "https://services.sentinel-hub.com/api/v1/catalog/1.0.0/search"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {access_token}"
    }
    bbox_4326 = convert_bbox_to_epsg4326(bbox, crs)
    payload = {
        "bbox": bbox_4326,
        "datetime": f"{image_range['start']}T00:00:00Z/{image_range['end']}T23:59:59Z",
        "collections": ["sentinel-2-l2a"],
        "limit": 100,
        "filter": f"eo:cloud_cover < {max_cloud_coverage}"
    }
    images = []
    next_url = catalog_url
    next_payload = payload
    while next_url:
        response = requests.post(next_url, headers=headers, data=json.dumps(next_payload), timeout=60)
        if response.status_code != 200:
            print(f"Catalog API error: {response.status_code} {response.text}")
            break
        results = response.json()
        for feat in results.get("features", []):
            props = feat["properties"]
            dt = props.get("datetime", "")
            images.append(dt[:10])
        next_url = None
        for link in results.get("links", []):
            if link.get("rel") == "next":
                next_url = link.get("href")
                next_payload = None
                break
    return sorted(list(set(images)))

# --- Main logic ---
def main():
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)
    temp_dir = os.path.join(output_dir, "_tiles")
    if not os.path.exists(temp_dir):
        os.makedirs(temp_dir)
    # Dates to download
    import datetime
    def filter_dates(dates):
        # Convert to datetime objects
        date_objs = [datetime.datetime.strptime(d, "%Y-%m-%d") for d in dates]
        # Sort by date
        date_objs.sort()
        filtered = []
        months = {}
        for d in date_objs:
            year_month = (d.year, d.month)
            week = d.isocalendar()[1]
            # Only 1 per week
            if any(f.isocalendar()[1] == week and f.year == d.year for f in filtered):
                continue
            # Only 4 per month
            months.setdefault(year_month, 0)
            if months[year_month] >= 4:
                continue
            filtered.append(d)
            months[year_month] += 1
        return [d.strftime("%Y-%m-%d") for d in filtered]

    if image_range and image_range.get("start") and image_range.get("end"):
        dates = get_available_images_from_range(image_range, bbox, crs, max_cloud_coverage, ACCESS_TOKEN)
        print(f"Found {len(dates)} available dates in range.")
        dates = filter_dates(dates)
        print(f"Filtered to {len(dates)} dates (max 4/month, 1/week).")
    else:
        dates = config.get("image_dates", [])
    # Generate 3x3 grid bboxes
    bboxes = generate_grid_bboxes(bbox, TILE_SIZE)
    print(f"Tiles to download: {len(bboxes)}")
    for date in dates:
        out_file = os.path.join(output_dir, output_filename_template.format(date=date))
        if os.path.exists(out_file):
            print(f"Skipping {date}: merged image already exists ({out_file})")
            continue
        print(f"Processing date: {date}")
        tile_files = []
        for idx, tile_bbox in enumerate(bboxes):
            print(f"  Downloading tile {idx+1}/{len(bboxes)}: {tile_bbox}")
            tile_file = download_tile(date, tile_bbox, idx, temp_dir)
            if tile_file:
                tile_files.append(tile_file)
        if not tile_files:
            print(f"No tiles downloaded for {date}")
            continue
        # Merge tiles
        srcs = [rasterio.open(f) for f in tile_files]
        mosaic, out_trans = merge(srcs)
        out_meta = srcs[0].meta.copy()
        out_meta.update({
            "driver": "GTiff" if output_format == "tiff" else "JPEG",
            "height": mosaic.shape[1],
            "width": mosaic.shape[2],
            "transform": out_trans
        })
        with rasterio.open(out_file, "w", **out_meta) as dest:
            dest.write(mosaic)
        print(f"Merged image saved: {out_file}")
        # Close all rasterio file handles before cleanup
        for src in srcs:
            src.close()
        for f in tile_files:
            os.remove(f)

if __name__ == "__main__":
    main()
