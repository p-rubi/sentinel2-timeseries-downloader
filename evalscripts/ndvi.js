//VERSION=3
// NDVI (Normalized Difference Vegetation Index) Calculation
// Uses bands B04 (Red) and B08 (NIR)
// NDVI = (NIR - Red) / (NIR + Red)
// NDVI values range from -1 to 1, where higher values indicate healthier vegetation
// Output: Single band representing NDVI values
// Source: https://custom-scripts.sentinel-hub.com/custom-scripts/sentinel-2/ndvi/

function setup() {
    return {
        input: ["B04", "B08"],
        output: {
            bands: 1,
            sampleType: "FLOAT32"
        }
    };
}

function evaluatePixel(samples) {
    return [index(samples.B08, samples.B04)]
}