// This file was generated with the assistance of an AI coding tool.

// new URL('./x.wasm', import.meta.url) makes webpack emit each wasm file that
// the bundle imports; no loader is needed.
export default {
  mode: 'production',
  entry: './main.js',
  // In this checkout, ifcopenshell's tsconfig.json maps its imports to type
  // files. The published packages have no tsconfig.json.
  resolve: { tsconfig: false },
  // The wasm runtime is larger than webpack's default size hint.
  performance: { hints: false },
};
