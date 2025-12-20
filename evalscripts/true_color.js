//VERSION=3
// True Color (Natural Color) Visualization
// Uses bands B04 (Red), B03 (Green), and B02 (Blue)
// Output: RGB image with natural colors

function setup(){
  return{
    input: ["B02", "B03", "B04", "dataMask"],
    output: {bands: 4}
  }
}

function evaluatePixel(sample){
  // Set gain for visualization
  // Adjust this value to make images brighter (higher) or darker (lower)
  let gain = 2.5;
  
  // Return RGB + dataMask
  return [
    sample.B04 * gain,  // Red
    sample.B03 * gain,  // Green
    sample.B02 * gain,  // Blue
    sample.dataMask     // Transparency mask
  ];
}