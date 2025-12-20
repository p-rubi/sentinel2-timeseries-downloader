//VERSION=3
// NDWI (Normalized Difference Water Index) Calculation
// Uses bands B03 (Green) and B08 (NIR)
// Correct NDWI formula: (Green - NIR) / (Green + NIR)
// NDWI values range from -1 to 1, where higher values indicate water presence
// Output: Single band representing NDWI values
// Source: https://custom-scripts.sentinel-hub.com/custom-scripts/sentinel-2/ndwi/

function setup() {
    return {
        input: ["B03", "B08"],
        output: {
            bands: 1,
            sampleType: "FLOAT32"
        }
    }
}

function evaluatePixel(samples) {
    // NDWI = (Green - NIR) / (Green + NIR)
    return [index(samples.B03, samples.B08)];
}