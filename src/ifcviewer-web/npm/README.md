# ifcviewer

<!-- This file was generated with the assistance of an AI coding tool. -->

WebGPU IFC viewer for the browser. It is the WebAssembly build of the IfcViewer
core from [IfcOpenShell](https://github.com/IfcOpenShell/IfcOpenShell)
(`src/ifcviewer-web`). It shows `.ifcview` files.

```sh
npm install ifcviewer
```

## Usage

`IfcViewerWeb.js` requests `IfcViewerWeb.wasm` from the same URL directory, so
serve `dist/` as static files and do not bundle `IfcViewerWeb.js`. Load
`ifcviewer.js` after it.

```html
<canvas id="viewer-canvas"></canvas>
<script src="./node_modules/ifcviewer/dist/IfcViewerWeb.js"></script>
<script src="./node_modules/ifcviewer/dist/ifcviewer.js"></script>
<script type="module">
  const viewer = await IfcViewer.create({ canvas: document.querySelector('#viewer-canvas') });
  await viewer.ready;
  await viewer.addUrl('/model.ifcview');
</script>
```

The canvas element must have `id="viewer-canvas"`. The browser must support
WebGPU. The comment at the top of `dist/ifcviewer.js` describes the full API.

jsDelivr serves the same files:

```html
<script src="https://cdn.jsdelivr.net/npm/ifcviewer@0.9.0/dist/IfcViewerWeb.js"></script>
<script src="https://cdn.jsdelivr.net/npm/ifcviewer@0.9.0/dist/ifcviewer.js"></script>
```

## .ifcview format version

`dist/build.json` records the IfcOpenShell commit and `ifcviewFormatVersion`.
The viewer refuses a `.ifcview` file that was made with a different format
version.

## License

LGPL-3.0-or-later. `COPYING` and `COPYING.LESSER` from IfcOpenShell are in the
package.
