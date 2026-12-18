# @ifcopenshell/ifcviewer

<!-- This file was generated with the assistance of an AI coding tool. -->

WebGPU IFC viewer for the browser. It is the WebAssembly build of the IfcViewer
core from [IfcOpenShell](https://github.com/IfcOpenShell/IfcOpenShell)
(`src/ifcviewer-web`). It shows `.ifcview` files.

```sh
npm install @ifcopenshell/ifcviewer
```

## Usage

`IfcViewerWeb.js` requests `IfcViewerWeb.wasm` from the same URL directory, so
serve `dist/` as static files and do not bundle `IfcViewerWeb.js`. Load
`ifcviewer.js` after it.

```html
<canvas id="viewer-canvas"></canvas>
<script src="./node_modules/@ifcopenshell/ifcviewer/dist/IfcViewerWeb.js"></script>
<script src="./node_modules/@ifcopenshell/ifcviewer/dist/ifcviewer.js"></script>
<script type="module">
  const viewer = await IfcViewer.create({ canvas: document.querySelector('#viewer-canvas') });
  await viewer.ready;
  // The viewer starts with a small built-in sample. replace: true removes it.
  await viewer.addUrl('/model.ifcview', { replace: true });
</script>
```

The canvas element must have `id="viewer-canvas"`. The browser must support
WebGPU. The comment at the top of `dist/ifcviewer.js` describes the full API.

jsDelivr serves the same files. Add `@<version>` after the package name to use
a fixed version:

```html
<script src="https://cdn.jsdelivr.net/npm/@ifcopenshell/ifcviewer/dist/IfcViewerWeb.js"></script>
<script src="https://cdn.jsdelivr.net/npm/@ifcopenshell/ifcviewer/dist/ifcviewer.js"></script>
```

## .ifcview format version

`dist/build.json` records the IfcOpenShell commit and `ifcviewFormatVersion`.
The viewer refuses a `.ifcview` file that was made with a different format
version.

## License

LGPL-3.0-or-later. `COPYING` and `COPYING.LESSER` from IfcOpenShell are in the
package.
