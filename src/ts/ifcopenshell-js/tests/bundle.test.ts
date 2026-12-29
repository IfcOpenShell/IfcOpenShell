// This file was generated with the assistance of an AI coding tool.

import { fileURLToPath } from 'node:url';
import { expect, it } from 'vitest';
import { build, type Rollup } from 'vite';
import { describeOrSkip } from './_helper';

async function bundledWasm(entry: string): Promise<string[]> {
  const result = await build({
    configFile: false,
    logLevel: 'silent',
    root: fileURLToPath(new URL('..', import.meta.url)),
    build: {
      write: false,
      rollupOptions: { input: fileURLToPath(new URL(`./bundle/${entry}`, import.meta.url)) },
    },
  }) as Rollup.RollupOutput;
  return result.output
    .filter((file) => file.fileName.endsWith('.wasm'))
    .map((file) => file.name ?? file.fileName)
    .sort();
}

describeOrSkip('bundled apps', () => {
  it('ship only the plugins that the ifcopenshell/core entry imports', async () => {
    expect(await bundledWasm('core.js')).toEqual([
      'ifcopenshell_parse_schema_ifc4.wasm',
      'ifcopenshell_wasm.wasm',
    ]);
  });

  it('ship no other plugin when they use ifcopenshell/api and ifcopenshell/util', async () => {
    expect(await bundledWasm('api.js')).toEqual([
      'ifcopenshell_parse_schema_ifc4.wasm',
      'ifcopenshell_wasm.wasm',
    ]);
  });

  it('ship every packaged plugin with the zero-config ifcopenshell entry', async () => {
    expect((await bundledWasm('default.js')).length).toBeGreaterThan(20);
  });
});
