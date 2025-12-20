# Sentinel-2 Available Dates Finder (Auto CRS Conversion)
# This script queries the Sentinel Hub Catalog API for available Sentinel-2 L2A images
# in a given bounding box and date range, with a maximum cloud coverage filter.
# It automatically converts the bbox to EPSG:4326 if needed.

import requests
import yaml
import json
from pyproj import Transformer

# Load config
with open("config.yaml", "r") as f:
    config = yaml.safe_load(f)

ACCESS_TOKEN = config["access_token"]
bbox = config["bbox"]
crs = config["crs"]
max_cloud_coverage = config["max_cloud_coverage"]
image_range = config.get("image_range", {"start": "", "end": ""})

if not image_range or not image_range.get("start") or not image_range.get("end"):
    print("Please set image_range.start and image_range.end in config.yaml.")
    exit(1)

def convert_bbox_to_epsg4326(bbox, crs):
    # If already EPSG:4326, return as is
    if crs.endswith("4326"):
        return bbox
    # Otherwise, convert using pyproj
    # bbox: [minx, miny, maxx, maxy]
    # Extract EPSG code from CRS string
    epsg_code = crs.split("/")[-1]
    transformer = Transformer.from_crs(f"EPSG:{epsg_code}", "EPSG:4326", always_xy=True)
    minx, miny = transformer.transform(bbox[0], bbox[1])
    maxx, maxy = transformer.transform(bbox[2], bbox[3])
    return [minx, miny, maxx, maxy]

catalog_url = "https://services.sentinel-hub.com/api/v1/catalog/1.0.0/search"
headers = {
    "Content-Type": "application/json",
    "Authorization": f"Bearer {ACCESS_TOKEN}"
}

bbox_4326 = convert_bbox_to_epsg4326(bbox, crs)
payload = {
    "bbox": bbox_4326,
    "datetime": f"{image_range['start']}T00:00:00Z/{image_range['end']}T23:59:59Z",
    "collections": ["sentinel-2-l2a"],
    "limit": 100,
    "filter": f"eo:cloud_cover < {max_cloud_coverage}"
}

def get_available_images():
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

if __name__ == "__main__":
    available_images = get_available_images()
    if available_images:
        print("Available images:")
        for img in available_images:
            print(f"{img['date']} | Cloud: {img['cloud_cover']}% | Snow/Ice: {img['snow_ice_percentage']}% | Sun Azimuth: {img['sun_azimuth']} | Sun Elevation: {img['sun_elevation']}")
    else:
        print("No available images found in the specified range.")
