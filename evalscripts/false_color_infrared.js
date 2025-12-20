//VERSION=3
// False Color (Infrared) Visualization
// Uses bands B08 (NIR), B04 (Red), and B03 (Green)
// Output: RGB image with false color infrared + dataMask

function setup() {
  return {
    input: ["B03", "B04", "B08", "dataMask"],
    output: { bands: 4 }
  };
}

function evaluatePixel(sample) {
  // Gain to adjust brightness
  let gain = 2.5;

  // RGB = [NIR, Red, Green]
  let rgb = [sample.B08, sample.B04, sample.B03].map(b => gain * b);
  return [...rgb, sample.dataMask];
}
