# Evalscripts

This folder contains Sentinel Hub evalscripts for different types of satellite imagery processing.

EvalScripts are small JavaScript functions used in Sentinel Hub to tell the service how to process and visualize satellite imagery. They define which bands to load and how to combine them into an output image or data layer.

## Available Evalscripts

### 1. true_color.js
**Natural color RGB imagery**
- Bands: B04 (Red), B03 (Green), B02 (Blue)
- Use for: Visual interpretation, presentations, general observation
- Output: 4-band RGB + mask

### 2. ndvi.js
**Normalized Difference Vegetation Index**
- Formula: (NIR - Red) / (NIR + Red)
- Bands: B08 (NIR), B04 (Red)
- Use for: Vegetation health, crop monitoring, biomass estimation
- Output: Single band, FLOAT32, range -1 to 1
- Values:
  - < 0: Water, snow, clouds
  - 0-0.2: Bare soil, rock
  - 0.2-0.5: Sparse vegetation
  - 0.5-0.8: Dense vegetation
  - > 0.8: Very dense vegetation

### 3. ndwi.js
**Normalized Difference Water Index**
- Formula: (Green - NIR) / (Green + NIR)
- Bands: B03 (Green), B08 (NIR)
- Use for: Water body detection, flood monitoring, wetland mapping
- Output: Single band, FLOAT32, range -1 to 1
- Values:
  - > 0.3: Water bodies
  - 0-0.3: Wetlands, moist soil
  - < 0: Vegetation, dry soil

### 4. false_color_infrared.js
**False Color Infrared (CIR)**
- Bands: B08 (NIR), B04 (Red), B03 (Green) → displayed as RGB
- Use for: Vegetation analysis, agricultural monitoring, forest health
- Output: 4-band false color + mask
- Appearance:
  - Red/Pink tones: Healthy vegetation
  - Blue: Water
  - White/Grey: Urban, bare soil

## How to Use

In your `config.yaml`, set the `evalscript_path` to the desired script:

```yaml
evalscript_path: "evalscripts/ndvi.js"
```

## Creating Custom Evalscripts

You can create your own evalscripts by:
1. Creating a new `.js` file in this folder
2. Following the Sentinel Hub evalscript V3 format
3. Referencing it in `config.yaml`

### Template:
```javascript
//VERSION=3
function setup() {
    return {
        input: ["B02", "B03", "B04"],  // Required bands
        output: {
            bands: 3,  // Number of output bands
            sampleType: "FLOAT32"  // or "AUTO"
        }
    };
}

function evaluatePixel(sample) {
    // Your processing logic here
    return [sample.B04, sample.B03, sample.B02];
}
```

## Resources

- [Sentinel Hub Evalscript Documentation](https://docs.sentinel-hub.com/api/latest/evalscript/)
- [Sentinel-2 Band Information](https://sentinels.copernicus.eu/web/sentinel/user-guides/sentinel-2-msi/resolutions/spatial)
- [Custom Script Repository](https://custom-scripts.sentinel-hub.com/)

## Band Reference

| Band | Name | Resolution | Wavelength | Use |
|------|------|------------|------------|-----|
| B01 | Coastal aerosol | 60m | 443 nm | Aerosol detection |
| B02 | Blue | 10m | 490 nm | True color composite |
| B03 | Green | 10m | 560 nm | True color composite |
| B04 | Red | 10m | 665 nm | True color composite, NDVI |
| B05 | Red Edge 1 | 20m | 705 nm | Vegetation analysis |
| B06 | Red Edge 2 | 20m | 740 nm | Vegetation analysis |
| B07 | Red Edge 3 | 20m | 783 nm | Vegetation analysis |
| B08 | NIR | 10m | 842 nm | Vegetation, water indices |
| B8A | Narrow NIR | 20m | 865 nm | Vegetation analysis |
| B09 | Water vapor | 60m | 945 nm | Atmospheric correction |
| B10 | SWIR - Cirrus | 60m | 1375 nm | Cloud detection |
| B11 | SWIR 1 | 20m | 1610 nm | Moisture, snow, ice |
| B12 | SWIR 2 | 20m | 2190 nm | Moisture, geology |