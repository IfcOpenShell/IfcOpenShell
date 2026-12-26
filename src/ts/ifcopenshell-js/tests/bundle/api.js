// This file was generated with the assistance of an AI coding tool.

import { init, File } from 'ifcopenshell/core';
import * as core from '@ifcopenshell/wasm/core';
import ifc4 from '@ifcopenshell/wasm/plugins/schema/ifc4';
import { createEntity } from 'ifcopenshell/api/root';
import { getPset } from 'ifcopenshell/util/element';

const runtime = await init({ wasmAssets: { ...core, manifest: { schema: { ifc4 } } } });
await runtime.loadPlugin('schema', 'ifc4');
const wall = createEntity(new File('IFC4'), { ifcClass: 'IfcWall' });
console.log(getPset(wall, 'Pset_WallCommon'));
