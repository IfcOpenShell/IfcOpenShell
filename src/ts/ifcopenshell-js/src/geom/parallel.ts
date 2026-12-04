// This file was generated with the assistance of an AI coding tool.
import { IfcOpenShellError, abortError } from '../init.js';
import type { IteratorFilter } from './iterator.js';
import type { SettingInput } from './settings.js';
import type { ParallelRequest, ParallelResponse } from './parallel-worker.js';

/** A surface style of a {@link ParallelShape}, as the native iterator reports it. */
export interface ParallelMaterial {
  name: string;
  /** Red, green and blue in 0 to 1. */
  diffuse: number[];
  transparency: number;
}

/** One element's triangulation, as `Iterator.get()` gives it, as plain data. */
export interface ParallelShape {
  id: number;
  guid: string;
  name: string;
  type: string;
  context: string;
  parentId: number;
  /** The element's placement: a 4 x 4 matrix, column-major. */
  transformation: Float64Array;
  vertices: Float64Array;
  faces: Int32Array;
  normals: Float64Array;
  /** Index into `materials` for each triangle. */
  materialIds: Int32Array;
  materials: ParallelMaterial[];
}

/** The messaging a worker needs: the subset Web Workers and Node worker_threads share. */
export interface ParallelWorker {
  postMessage(message: unknown, transfer?: Transferable[]): void;
  onMessage(listener: (message: unknown) => void): void;
  onError(listener: (error: unknown) => void): void;
  terminate(): void;
}

export interface ParallelIteratorOptions {
  /**
   * Number of workers. Each runs its own WASM instance and opens its own copy of the file,
   * so memory grows with this. Defaults to the number of cores less one, at most 4.
   */
  workers?: number;
  geometryLibrary?: string;
  /** Geometry settings by name, as `Settings.set` takes them. */
  settings?: Record<string, SettingInput>;
  include?: IteratorFilter;
  exclude?: IteratorFilter;
  signal?: AbortSignal;
  /** Start a worker on the given module URL; for hosts that need their own loader. */
  createWorker?: (url: URL) => ParallelWorker;
}

/**
 * Tessellate a model on several workers at once. Each worker has its own non-threaded WASM
 * instance, opens the file and converts every n-th product, so the work needs no shared
 * memory. Shapes arrive in the order workers finish them, not in file order.
 *
 * ```ts
 * for await (const shape of geom.iterateParallel(bytes, { geometryLibrary: 'manifold' })) { ... }
 * ```
 */
export async function* iterateParallel(
  bytes: Uint8Array | ArrayBuffer,
  options: ParallelIteratorOptions = {},
): AsyncGenerator<ParallelShape> {
  const { include, exclude, signal } = options;
  if (include !== undefined && exclude !== undefined) {
    throw new IfcOpenShellError('Specify either include or exclude, not both');
  }
  if (signal?.aborted) throw abortError('Parallel geometry iteration was aborted', signal.reason);
  const count = Math.max(1, Math.floor(options.workers ?? defaultWorkerCount()));
  const source = shareable(bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes));
  const createWorker = options.createWorker
    ? () => options.createWorker!(new URL('./parallel-worker.js', import.meta.url))
    : defaultCreateWorker;

  const queue: ParallelShape[] = [];
  let finished = 0;
  let failure: unknown;
  let wake: (() => void) | undefined;
  const notify = () => { wake?.(); wake = undefined; };
  const workers: ParallelWorker[] = [];
  const stop = () => { for (const worker of workers) worker.terminate(); };
  const onAbort = () => { failure = abortError('Parallel geometry iteration was aborted', signal?.reason); notify(); };
  signal?.addEventListener('abort', onAbort, { once: true });

  try {
    for (let index = 0; index < count; index++) {
      const worker = createWorker();
      workers.push(worker);
      worker.onMessage((data) => {
        const message = data as ParallelResponse;
        if (message.type === 'shapes') queue.push(...message.shapes);
        else if (message.type === 'done') finished++;
        else if (message.type === 'error') failure ??= new IfcOpenShellError(`Geometry worker ${index}: ${message.message}`);
        notify();
      });
      worker.onError((error) => {
        failure ??= new IfcOpenShellError(`Geometry worker ${index} failed`, error);
        notify();
      });
      const request: ParallelRequest = {
        type: 'start',
        bytes: source.shared ? source.bytes : source.bytes.slice(),
        index,
        count,
        geometryLibrary: options.geometryLibrary ?? 'opencascade',
        settings: Object.entries(options.settings ?? {}),
        include,
        exclude,
      };
      worker.postMessage(request, source.shared ? [] : [request.bytes.buffer as ArrayBuffer]);
    }

    while (true) {
      if (failure) throw failure;
      const shape = queue.shift();
      if (shape) {
        yield shape;
        continue;
      }
      if (finished === count) return;
      await new Promise<void>((resolve) => { wake = resolve; });
    }
  } finally {
    signal?.removeEventListener('abort', onAbort);
    stop();
  }
}

function defaultWorkerCount(): number {
  const cores = (globalThis as { navigator?: { hardwareConcurrency?: number } }).navigator?.hardwareConcurrency ?? 2;
  return Math.max(1, Math.min(cores - 1, 4));
}

// One copy of the file for all workers when memory can be shared, else a copy each.
function shareable(bytes: Uint8Array): { bytes: Uint8Array; shared: boolean } {
  const canShare = typeof SharedArrayBuffer !== 'undefined'
    && ((globalThis as { crossOriginIsolated?: boolean }).crossOriginIsolated === true || nodeWorkerThreads() !== undefined);
  if (!canShare) return { bytes, shared: false };
  const shared = new Uint8Array(new SharedArrayBuffer(bytes.byteLength));
  shared.set(bytes);
  return { bytes: shared, shared: true };
}

interface NodeWorker {
  postMessage(message: unknown, transfer?: readonly unknown[]): void;
  on(event: 'message' | 'error', listener: (value: unknown) => void): void;
  terminate(): unknown;
}

function nodeWorkerThreads(): { Worker: new (url: URL) => NodeWorker } | undefined {
  const process = (globalThis as { process?: { getBuiltinModule?(name: string): unknown } }).process;
  return process?.getBuiltinModule?.('node:worker_threads') as { Worker: new (url: URL) => NodeWorker } | undefined;
}

// The URLs are written out so that bundlers find the worker module.
function defaultCreateWorker(): ParallelWorker {
  const threads = nodeWorkerThreads();
  if (threads) {
    const worker = new threads.Worker(new URL('./parallel-worker.js', import.meta.url));
    return {
      postMessage: (message, transfer) => worker.postMessage(message, transfer),
      onMessage: (listener) => worker.on('message', listener),
      onError: (listener) => worker.on('error', listener),
      terminate: () => { void worker.terminate(); },
    };
  }
  if (typeof Worker === 'undefined') throw new IfcOpenShellError('This environment has no workers');
  const worker = new Worker(new URL('./parallel-worker.js', import.meta.url), { type: 'module' });
  return {
    postMessage: (message, transfer) => worker.postMessage(message, transfer ?? []),
    onMessage: (listener) => worker.addEventListener('message', (event) => listener(event.data)),
    onError: (listener) => worker.addEventListener('error', (event) => listener(event.error ?? event.message)),
    terminate: () => worker.terminate(),
  };
}
