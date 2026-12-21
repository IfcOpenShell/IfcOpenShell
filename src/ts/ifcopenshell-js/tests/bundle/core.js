// This file was generated with the assistance of an AI coding tool.

import { init } from 'ifcopenshell/core';
import * as core from '@ifcopenshell/wasm/core';
import ifc4 from '@ifcopenshell/wasm/plugins/schema/ifc4';

const runtime = await init({ wasmAssets: { ...core, manifest: { schema: { ifc4 } } } });
await runtime.loadPlugin('schema', 'ifc4');
