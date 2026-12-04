// This file was generated with the assistance of an AI coding tool.
// Worker module of iterateParallel: its own WASM instance converts every n-th product.
import { init } from '../init.js';
import { open } from '../file.js';
import type { File } from '../file.js';
import { Iterator } from './iterator.js';
import type { IteratorFilter } from './iterator.js';
import { Settings } from './settings.js';
import type { SettingInput } from './settings.js';
import type { ParallelMaterial, ParallelShape } from './parallel.js';

/** @internal */
export interface ParallelRequest {
  type: 'start';
  bytes: Uint8Array;
  index: number;
  count: number;
  geometryLibrary: string;
  settings: [string, SettingInput][];
  include?: IteratorFilter;
  exclude?: IteratorFilter;
}

/** @internal */
export type ParallelResponse =
  | { type: 'shapes'; shapes: ParallelShape[] }
  | { type: 'done' }
  | { type: 'error'; message: string };

// Shapes go to the main thread in batches: one message per shape costs more than the copy.
const BATCH_SHAPES = 64;
const BATCH_MS = 50;

interface Port {
  postMessage(message: ParallelResponse, transfer?: Transferable[]): void;
  onMessage(listener: (message: ParallelRequest) => void): void;
}

const port = await workerPort();
port.onMessage((request) => {
  run(request).catch((error: unknown) => {
    port.postMessage({ type: 'error', message: error instanceof Error ? error.message : String(error) });
  });
});

async function run(request: ParallelRequest): Promise<void> {
  const runtime = await init();
  const schema = schemaPlugin(request.bytes);
  await runtime.loadPlugin('schema', schema);
  await runtime.loadPlugin('mapping', schema);
  await loadKernels(runtime.loadPlugin, request.geometryLibrary);

  using file = open(request.bytes, 'model.ifc');
  const ids = productSlice(file, request);
  if (ids.length) {
    const settings = new Settings();
    for (const [name, value] of request.settings) settings.set(name, value);
    using iterator = new Iterator(settings, file, { geometryLibrary: request.geometryLibrary, include: ids });
    if (iterator.initialize()) {
      let batch: ParallelShape[] = [];
      let transfer: ArrayBuffer[] = [];
      let flushed = performance.now();
      do {
        const shape = readShape(iterator);
        if (shape) {
          batch.push(shape);
          transfer.push(shape.transformation.buffer as ArrayBuffer, shape.vertices.buffer as ArrayBuffer,
            shape.faces.buffer as ArrayBuffer, shape.normals.buffer as ArrayBuffer, shape.materialIds.buffer as ArrayBuffer);
        }
        if (batch.length >= BATCH_SHAPES || (batch.length && performance.now() - flushed >= BATCH_MS)) {
          port.postMessage({ type: 'shapes', shapes: batch }, transfer);
          batch = [];
          transfer = [];
          flushed = performance.now();
        }
      } while (iterator.next());
      if (batch.length) port.postMessage({ type: 'shapes', shapes: batch }, transfer);
    }
  }
  port.postMessage({ type: 'done' });
}

// The products a single Iterator with the same filter would convert, in id order; this
// worker takes every count-th one, so each worker gets a mix of element types.
function productSlice(file: File, request: ParallelRequest): number[] {
  const { include, exclude, index, count } = request;
  let ids: number[];
  if (include?.length && typeof include[0] === 'number') {
    ids = [...(include as number[])].sort((a, b) => a - b);
  } else {
    const excludedIds = new Set(exclude?.length && typeof exclude[0] === 'number' ? exclude as number[] : []);
    const types = (filter?: IteratorFilter) => (filter?.length && typeof filter[0] === 'string' ? filter as string[] : []);
    const includeTypes = types(include);
    const excludeTypes = types(exclude);
    ids = [];
    for (const product of file.byType('IfcProduct')) {
      if (!product.get('Representation')) continue;
      if (includeTypes.length && !includeTypes.some((type) => product.isA(type))) continue;
      if (excludeTypes.some((type) => product.isA(type))) continue;
      const id = product.id();
      if (!excludedIds.has(id)) ids.push(id);
    }
    ids.sort((a, b) => a - b);
  }
  return ids.filter((_, position) => position % count === index);
}

function readShape(iterator: Iterator): ParallelShape | null {
  const element = iterator.get();
  if (!element) return null;
  const triangulation = element.asTriangulationElement();
  const geometry = triangulation?.geometry();
  try {
    if (!geometry) return null;
    const materials: ParallelMaterial[] = geometry.materials().map((style) => {
      const diffuse = style.diffuse();
      const material = { name: style.name(), diffuse: diffuse.getData(), transparency: style.hasTransparency() ? style.transparency() : 0 };
      diffuse.destroy();
      style.destroy();
      return material;
    });
    return {
      id: element.id(),
      guid: element.guid(),
      name: element.name(),
      type: element.type(),
      context: element.context(),
      parentId: element.parentId(),
      transformation: element.transformationBuffer(),
      vertices: geometry.vertsBuffer(),
      faces: geometry.facesBuffer(),
      normals: geometry.normalsBuffer(),
      materialIds: geometry.materialIdsBuffer(),
      materials,
    };
  } finally {
    geometry?.destroy();
    triangulation?.destroy();
    element.destroy();
  }
}

function schemaPlugin(bytes: Uint8Array): string {
  const header = new TextDecoder().decode(bytes.subarray(0, 65536));
  const identifier = /FILE_SCHEMA\s*\(\s*\(\s*'([^']+)'/i.exec(header)?.[1]?.toLowerCase() ?? 'ifc4';
  if (identifier.startsWith('ifc4x3')) return 'ifc4x3_add2';
  return identifier;
}

// 'hybrid-cgal-simple-opencascade' needs the 'cgal-simple' and 'opencascade' plugins. Kernel
// ids contain '-' too, so take the longest run of parts the plugin manifest knows.
async function loadKernels(loadPlugin: (kind: 'kernel', id: string) => Promise<void>, geometryLibrary: string): Promise<void> {
  const name = geometryLibrary.toLowerCase();
  if (!name.startsWith('hybrid-')) return loadPlugin('kernel', name);
  const parts = name.slice('hybrid-'.length).split('-');
  while (parts.length) {
    let loaded = 0;
    for (let length = parts.length; length > 0 && !loaded; length--) {
      try {
        await loadPlugin('kernel', parts.slice(0, length).join('-'));
        loaded = length;
      } catch (error) {
        if (length === 1) throw error;
      }
    }
    parts.splice(0, loaded);
  }
}

async function workerPort(): Promise<Port> {
  const process = (globalThis as { process?: { getBuiltinModule?(name: string): unknown } }).process;
  const threads = process?.getBuiltinModule?.('node:worker_threads') as
    | { parentPort: { postMessage(message: unknown, transfer?: readonly unknown[]): void; on(event: 'message', listener: (value: unknown) => void): void } | null }
    | undefined;
  if (threads?.parentPort) {
    const parent = threads.parentPort;
    return {
      postMessage: (message, transfer) => parent.postMessage(message, transfer),
      onMessage: (listener) => parent.on('message', (value) => listener(value as ParallelRequest)),
    };
  }
  const scope = globalThis as unknown as {
    postMessage(message: unknown, transfer: Transferable[]): void;
    addEventListener(type: 'message', listener: (event: { data: unknown }) => void): void;
  };
  return {
    postMessage: (message, transfer) => scope.postMessage(message, transfer ?? []),
    onMessage: (listener) => scope.addEventListener('message', (event) => listener(event.data as ParallelRequest)),
  };
}
