
# Permission is hereby granted, free of charge, to a person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.

# Author: Pol Rubí
# License: MIT

# Title: Sentinel-2 L2A Time Series Download
# Description: This script uses the Sentinel Hub API with Python to download a time series of images
#              for a predefined area of interest and date range.

# --- How to use this script ---
# 1. Get a Sentinel Hub Account: If you don't have one, sign up at https://www.sentinel-hub.com/
# 2. Set up an OAuth Client: In your Sentinel Hub Dashboard, go to "User Settings" -> "OAuth clients" and create a new client.
#    You will get a Client ID and a Client Secret.
# 3. Get an Access Token: You need a temporary access token to run this script. You can get one by following the instructions here:
#    https://docs.sentinel-hub.com/api/latest/api/overview/authentication/
#    A simple way is to use the token from https://insights.planet.com/analyze/requests-builder/, but it may expire
# 4. Add your Token below: Copy the "access_token" from the command's output and paste it into the ACCESS_TOKEN variable below.
# 5. Define your Parameters: Adjust the bbox, crs, and image_dates variables in the "User-defined parameters" section.
# 6. Run the script.

import requests
import json
import math
import yaml
from pyproj import Transformer
import os
from tqdm import tqdm

with open("config.yaml", "r") as f:
    config = yaml.safe_load(f)

ACCESS_TOKEN = config["access_token"]
bbox = config["bbox"]
crs = config["crs"]
max_cloud_coverage = config["max_cloud_coverage"]
image_dates = config["image_dates"]
target_resolution = config["target_resolution"]

output_dir = config.get("output_dir", "output")
max_retries = config.get("max_retries", 3)
output_filename_template = config.get("output_filename_template", "sentinel2_{date}.tif")
image_range = config.get("image_range", {"start": "", "end": ""})

MAX_DIMENSION = 2500
MAX_AREA_10M = MAX_DIMENSION * target_resolution

# --- Script configuration ---

# Sentinel Hub Process API endpoint.
url = "https://services.sentinel-hub.com/api/v1/process"

# Request headers.
headers = {
  "Content-Type": "application/json",
  "Authorization": f"Bearer {ACCESS_TOKEN}"
}

# Evalscript to select and return Sentinel-2 bands. More info: https://docs.sentinel-hub.com/api/latest/evalscript/
# Natural "true" color visualization using bands B04 (Red), B03 (Green), and B02 (Blue). Bands can be adjusted as needed.
# The output format is set to 32-bit float.
# Allow using an external evalscript file specified in config.yaml (evalscript_path).
# If not provided or file cannot be read, fall back to the default inline evalscript below.
evalscript = None
evalscript_path = config.get("evalscript_path")
if evalscript_path:
        try:
                with open(evalscript_path, "r", encoding="utf-8") as ef:
                        evalscript = ef.read()
        except Exception as e:
                print(f"Warning: could not read evalscript '{evalscript_path}': {e}. Using built-in evalscript.")

if not evalscript:
        evalscript = """
        //VERSION=3
        function setup(){
            return{
                input: ["B02", "B03", "B04", "dataMask"],
                output: {bands: 4}
            }
        }

        function evaluatePixel(sample){
            // Set gain for visualisation
            let gain = 2.5;
            // Return RGB
            return [sample.B04 * gain, sample.B03 * gain, sample.B02 * gain, sample.dataMask];
        }
        """

def validate_bbox_and_report(bbox, target_resolution):
    """
    Validates the bounding box dimensions and provides detailed information to the user.
    Returns True if bbox is valid for exact target resolution, False otherwise.
    """
    bbox_width_meters = bbox[2] - bbox[0]
    bbox_height_meters = bbox[3] - bbox[1]
    
    # Calculate required pixels
    width_pixels = bbox_width_meters / target_resolution
    height_pixels = bbox_height_meters / target_resolution
    
    print("=" * 60)
    print("BOUNDING BOX ANALYSIS")
    print("=" * 60)
    print(f"Bounding box: {bbox}")
    print(f"Width: {bbox_width_meters:,.0f} meters ({bbox_width_meters/1000:.1f} km)")
    print(f"Height: {bbox_height_meters:,.0f} meters ({bbox_height_meters/1000:.1f} km)")
    print(f"Area: {(bbox_width_meters * bbox_height_meters)/1000000:.1f} km²")
    print()
    print(f"At {target_resolution}m resolution:")
    print(f"Required width: {width_pixels:,.0f} pixels")
    print(f"Required height: {height_pixels:,.0f} pixels")
    print(f"API maximum dimension: {MAX_DIMENSION:,} pixels")
    print()
    
    # Check if dimensions exceed limits
    width_exceeds = width_pixels > MAX_DIMENSION
    height_exceeds = height_pixels > MAX_DIMENSION
    
    if width_exceeds or height_exceeds:
        print("⚠️  WARNING: BBOX EXCEEDS API LIMITS!")
        print("=" * 40)
        
        if width_exceeds:
            actual_x_resolution = bbox_width_meters / MAX_DIMENSION
            print(f"❌ Width exceeds limit by {width_pixels - MAX_DIMENSION:,.0f} pixels")
            print(f"   → Actual X resolution will be: {actual_x_resolution:.3f}m")
        
        if height_exceeds:
            actual_y_resolution = bbox_height_meters / MAX_DIMENSION
            print(f"❌ Height exceeds limit by {height_pixels - MAX_DIMENSION:,.0f} pixels")
            print(f"   → Actual Y resolution will be: {actual_y_resolution:.3f}m")
        
        print()
        print("SUGGESTED SOLUTIONS:")
        print("1. Reduce bounding box to maximum allowable size:")
        max_width = min(bbox_width_meters, MAX_AREA_10M)
        max_height = min(bbox_height_meters, MAX_AREA_10M)
        suggested_bbox = [
            bbox[0],
            bbox[1], 
            bbox[0] + max_width,
            bbox[1] + max_height
        ]
        print(f"   Suggested bbox: {suggested_bbox}")
        print(f"   (Max size: {MAX_AREA_10M/1000:.0f}km x {MAX_AREA_10M/1000:.0f}km)")
        
        if width_exceeds or height_exceeds:
            min_resolution = max(bbox_width_meters/MAX_DIMENSION, bbox_height_meters/MAX_DIMENSION)
            print(f"2. Or increase target resolution to: {math.ceil(min_resolution)}m")
            print(f"3. Or split area into multiple tiles")
        
        print("=" * 40)
        return False
    else:
        print("✅ BBOX IS VALID!")
        print(f"✅ Will produce exact {target_resolution}m pixel resolution")
        print("=" * 40)
        return True

def create_payload(date, bbox, target_resolution):
    """
    Generates the request payload for a specific date.
    Calculates width and height based on the bounding box dimensions and target resolution,
    capping the dimensions at MAX_DIMENSION.
    """
    bbox_width_meters = bbox[2] - bbox[0]
    bbox_height_meters = bbox[3] - bbox[1]

    # Calculate the required width and height in pixels
    width = int(bbox_width_meters / target_resolution)
    height = int(bbox_height_meters / target_resolution)

    # Ensure width and height are at least 1 and do not exceed MAX_DIMENSION
    width = max(1, min(width, MAX_DIMENSION))
    height = max(1, min(height, MAX_DIMENSION))

    return {
        "input": {
            "bounds": {
                "bbox": bbox,
                "properties": {
                    "crs": crs
                }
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
                    "format": {
                        "type": "image/tiff"
                    }
                }
            ]
        },
        "evalscript": evalscript
    }

# --- Main execution loop ---

def validate_inputs():
    """
    Checks that all required configuration values are present and valid.
    Returns True if all inputs are valid, False otherwise.
    """
    errors = []

    if not ACCESS_TOKEN or not isinstance(ACCESS_TOKEN, str):
        errors.append("Missing or invalid ACCESS_TOKEN in config.yaml.")

    if not isinstance(bbox, list) or len(bbox) != 4:
        errors.append("bbox must be a list of four numbers [minx, miny, maxx, maxy].")

    if not crs or not isinstance(crs, str):
        errors.append("Missing or invalid CRS in config.yaml.")

    if not isinstance(max_cloud_coverage, (int, float)) or not (0 <= max_cloud_coverage <= 100):
        errors.append("max_cloud_coverage must be a number between 0 and 100.")

    if not isinstance(image_dates, list) or not all(isinstance(d, str) for d in image_dates):
        errors.append("image_dates must be a list of date strings (YYYY-MM-DD).")

    if not isinstance(target_resolution, (int, float)) or target_resolution <= 0:
        errors.append("target_resolution must be a positive number.")

    if not isinstance(output_dir, str):
        errors.append("output_dir must be a string.")

    if not isinstance(max_retries, int) or max_retries < 1:
        errors.append("max_retries must be a positive integer.")

    if errors:
        print("INPUT VALIDATION ERRORS:")
        for err in errors:
            print(f"- {err}")
        return False
    return True

# Validate all inputs first
if not validate_inputs():
    print("Please fix the errors above and run the script again.")
    exit()

# Validate bounding box before proceeding
bbox_is_valid = validate_bbox_and_report(bbox, target_resolution)

# Ask user if they want to continue if bbox exceeds limits
if not bbox_is_valid:
    print()
    user_input = input("Do you want to continue anyway? (y/N): ").lower().strip()
    if user_input not in ['y', 'yes']:
        print("Script cancelled. Please adjust your bounding box or resolution.")
        exit()
    print()

def get_available_dates_from_range(image_range, bbox, crs, max_cloud_coverage, access_token):
    """
    Queries Sentinel Hub Catalog API for available dates in the given range and bbox.
    Returns a sorted list of date strings (YYYY-MM-DD).
    """
    if not image_range or not image_range.get("start") or not image_range.get("end"):
        return []
    catalog_url = "https://services.sentinel-hub.com/api/v1/catalog/search"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {access_token}"
    }
    payload = {
        "bbox": bbox,
        "datetime": f"{image_range['start']}T00:00:00Z/{image_range['end']}T23:59:59Z",
        "collections": ["sentinel-2-l2a"],
        "limit": 100,
        "filter": {
            "op": "<",
            "args": [
                {"property": "eo:cloud_cover"},
                max_cloud_coverage + 0.01
            ]
        }
    }
    dates = set()
    try:
        response = requests.post(catalog_url, headers=headers, data=json.dumps(payload), timeout=60)
        if response.status_code == 200:
            results = response.json()
            for feat in results.get("features", []):
                dt = feat["properties"].get("datetime", "")
                if dt:
                    dates.add(dt[:10])
        else:
            print(f"Catalog API error: {response.status_code} {response.text}")
    except Exception as e:
        print(f"Error querying available dates: {e}")
    return sorted(list(dates))
    
def convert_bbox_to_epsg4326(bbox, crs):
    # If already EPSG:4326, return as is
    if crs.endswith("4326"):
        return bbox
    epsg_code = crs.split("/")[-1]
    transformer = Transformer.from_crs(f"EPSG:{epsg_code}", "EPSG:4326", always_xy=True)
    minx, miny = transformer.transform(bbox[0], bbox[1])
    maxx, maxy = transformer.transform(bbox[2], bbox[3])
    return [minx, miny, maxx, maxy]

def get_available_images_from_range(image_range, bbox, crs, max_cloud_coverage, access_token):
    """
    Queries Sentinel Hub Catalog API for available images in the given range and bbox.
    Returns a list of dicts with date and metadata.
    """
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
            cloud = props.get("eo:cloud_cover", None)
            snow = props.get("s2:snow_ice_percentage", None)
            sun_azimuth = props.get("s2:sun_azimuth", None)
            sun_elevation = props.get("s2:sun_elevation", None)
            images.append({
                "date": dt[:10] if dt else None,
                "cloud_cover": cloud,
                "snow_ice_percentage": snow,
                "sun_azimuth": sun_azimuth,
                "sun_elevation": sun_elevation
            })
        # Handle pagination
        next_url = None
        for link in results.get("links", []):
            if link.get("rel") == "next":
                next_url = link.get("href")
                next_payload = None
                break
    return images

def check_existing_files(image_dates, output_dir, output_filename_template):
    """
    Returns a list of dates for which the output file does not exist in the output directory.
    Uses output_filename_template from config.yaml.
    """
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)
    dates_to_download = []
    for date in image_dates:
        filename = output_filename_template.format(date=date)
        filepath = os.path.join(output_dir, filename)
        if not os.path.isfile(filepath):
            dates_to_download.append(date)
    return dates_to_download

# Determine which dates to use
selected_dates = []
if image_range and image_range.get("start") and image_range.get("end"):
    print(f"Querying available images from {image_range['start']} to {image_range['end']}...")
    available_images = get_available_images_from_range(image_range, bbox, crs, max_cloud_coverage, ACCESS_TOKEN)
    if not available_images:
        print("No available images found in the specified range.")
        exit()
    print(f"Found {len(available_images)} available images:")
    for img in available_images:
        print(f"{img['date']} | Cloud: {img['cloud_cover']}% | Snow/Ice: {img['snow_ice_percentage']}% | Sun Azimuth: {img['sun_azimuth']} | Sun Elevation: {img['sun_elevation']}")
    selected_dates = [img['date'] for img in available_images if img['date']]
else:
    print("Using manually specified image_dates.")
    selected_dates = image_dates

dates_to_download = check_existing_files(selected_dates, output_dir, output_filename_template)

if not dates_to_download:
    print("✅ All files already exist. Nothing to download.")
    exit()

# Download images with progress bar
print(f"📡 Starting download for {len(dates_to_download)} images...")
print(f"📁 Output directory: {output_dir}")
print()

successful_downloads = 0
failed_downloads = []

def download_with_retry(url, headers, payload, date, output_dir, max_retries, output_filename_template):
    """
    Attempts to download the image for the given date, retrying up to max_retries times.
    Returns True if successful, False otherwise.
    Uses output_filename_template from config.yaml.
    """
    filename = output_filename_template.format(date=date)
    filepath = os.path.join(output_dir, filename)
    for attempt in range(1, max_retries + 1):
        try:
            response = requests.post(url, headers=headers, data=json.dumps(payload), timeout=120)
            if response.status_code == 200:
                with open(filepath, "wb") as f:
                    f.write(response.content)
                return True
            else:
                print(f"Attempt {attempt}: Failed to download {date} (HTTP {response.status_code})")
        except Exception as e:
            print(f"Attempt {attempt}: Error downloading {date}: {e}")
    return False

# Use tqdm for progress tracking
with tqdm(total=len(dates_to_download), desc="Downloading", unit="image") as pbar:
    for date in dates_to_download:
        pbar.set_description(f"Downloading {date}")
        
        payload = create_payload(date, bbox, target_resolution)
        
        # Show actual dimensions that will be requested
        actual_width = payload["output"]["width"]
        actual_height = payload["output"]["height"]
        actual_x_res = (bbox[2] - bbox[0]) / actual_width
        actual_y_res = (bbox[3] - bbox[1]) / actual_height
        
        print(f"🛰️  {date}: {actual_width}x{actual_height} pixels "
              f"(X_res: {actual_x_res:.2f}m, Y_res: {actual_y_res:.2f}m)")
        
        success = download_with_retry(url, headers, payload, date, output_dir, max_retries, output_filename_template)
        if success:
            successful_downloads += 1
        else:
            failed_downloads.append(date)
        pbar.update(1)

print()
print("=" * 60)
print("DOWNLOAD SUMMARY")
print("=" * 60)
print(f"✅ Successful downloads: {successful_downloads}")
print(f"❌ Failed downloads: {len(failed_downloads)}")

if failed_downloads:
    print(f"Failed dates: {', '.join(failed_downloads)}")
    print("\nTip: Failed downloads often occur due to:")
    print("- Expired access token")
    print("- No satellite data available for the date/area")
    print("- Temporary API issues (try again later)")

print(f"📁 Files saved to: {os.path.abspath(output_dir)}")
print("Download process finished.")