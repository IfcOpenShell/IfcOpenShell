// This file was generated with the assistance of an AI coding tool.

/**
 * The `ifcopenshell` API without the packaged plugin list, for bundled apps.
 *
 * Import the core assets and each plugin entry that the app loads from
 * `@ifcopenshell/wasm`, so that the bundle contains only those wasm files.
 *
 * @module Explicit assets
 */

import { init as initialize } from './init.js';
import type { InitOptions, WasmAssets } from './types.js';

/**
 * Initialize the WASM runtime from explicit assets.
 *
 * Unlike the `ifcopenshell` entry, this entry never imports the packaged
 * plugin list, so `wasmAssets` is required.
 *
 * @param options Asset locations and optional plugin-loader overrides.
 * @returns An initialized, frozen runtime facade, shared with the `ifcopenshell` entry.
 */
export function init(options: InitOptions & { wasmAssets: WasmAssets }) {
  return initialize(options);
}

export {
  schemaByName,
  ifcopenshell,
  IfcOpenShellError,
  IfcOpenShellErrorCode,
  IfcOpenShellErrorKind,
  abortError,
  isIfcOpenShellAbortError,
} from './init.js';
export type { IfcOpenShell } from './init.js';
export { File, open, openPath, readResource, registerResource } from './file.js';
export type { GetInverseOptions, OpenOptions } from './file.js';
export { EntityInstance } from './entity_instance.js';
export * as guid from './guid.js';
export { Transaction, UndoSystemError } from './transaction.js';
export type {
  BatchDeleteOperation,
  CreateOperation,
  DeleteOperation,
  EditOperation,
  ElementInverses,
  InverseReference,
  SerialisedEntity,
  SerialisedValue,
  TransactionOperation,
} from './transaction.js';
export type { AttributeValueType, EntityInfoValue, EntityInstanceInfo, GetInfoOptions } from './entity_instance.js';
export { exportToBuffer } from './serializers/index.js';
export type {
  OperationProgress,
  ExportOptions,
  ExportResult,
  SerializerFormat,
} from './serializers/index.js';
export type {
  EmscriptenFS,
  EmscriptenOption,
  EmscriptenOptions,
  EmscriptenModuleFactory,
  IfcOpenShellApiFactory,
  IfcOpenShellModule,
  InitOptions,
  PluginEntry,
  PluginKind,
  PluginLoader,
  PluginManifest,
  Ptr,
  WasmAssets,
} from './types.js';
export * as helpers from './helpers/index.js';
