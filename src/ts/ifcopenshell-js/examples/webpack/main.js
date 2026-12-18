// This file was generated with the assistance of an AI coding tool.

import { init, File } from 'ifcopenshell/core';
import * as core from '@ifcopenshell/wasm/core';
import ifc4 from '@ifcopenshell/wasm/plugins/schema/ifc4';

// The bundle contains the core wasm and the plugins imported above, nothing else.
const runtime = await init({ wasmAssets: { ...core, manifest: { schema: { ifc4 } } } });
await runtime.loadPlugin('schema', 'ifc4');

const model = new File('IFC4');
const wall = model.create('IfcWall', { Name: 'Bundled wall' });
document.body.textContent = `${wall.isA()} #${wall.id()}: ${wall.Name}`;
