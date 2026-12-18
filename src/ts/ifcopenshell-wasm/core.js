// Explicit-asset entry for bundlers: the core runtime and no plugin URLs.
// Import plugin entries from ./plugins/<kind>/<id>.js.
import initModule from './wasm/ifcopenshell_wasm.mjs';
import { createIfcOpenShellModule } from './wasm/ifcopenshell_api.mjs';

export { createIfcOpenShellModule, initModule };
export { resolveUrls } from './urls.js';
export const wasmUrl = new URL('./wasm/ifcopenshell_wasm.wasm', import.meta.url).href;
export const pluginBaseUrl = import.meta.url;
export const pluginLoader = undefined;
