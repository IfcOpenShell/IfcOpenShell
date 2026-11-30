
import { IfcOpenshellFile } from '@ifcopenshell/wasm/api';
import type { AttributeValueType, EntityInstance } from './entity_instance.js';
import { IfcOpenShellError, abortError, ifcopenshell } from './init.js';
import { Transaction, UndoSystemError } from './transaction.js';

/** Options controlling IFC byte-stream loading. */
export interface OpenOptions {
  /** Abort opening before native parsing begins. */
  signal?: AbortSignal;
  /** Open the native file in read-only mode when supported. */
  readonly?: boolean;
}

export interface GetInverseOptions {
  allowDuplicate?: boolean;
  withAttributeIndices?: boolean;
}

/** Open files by native file pointer, so that an entity can return its File. */
const openFiles = new Map<number, File>();

/** High-level wrapper for an IFC file and its entity graph. */
export class File extends IfcOpenshellFile {
  /** The most transactions that `undo()` can revert; 0 disables transactions. */
  historySize = 64;
  /** Ended transactions, from oldest to newest. */
  history: Transaction[] = [];
  /** Undone transactions, from newest to oldest. */
  future: Transaction[] = [];
  /** The transaction that records changes, between `beginTransaction()` and its end, or null. */
  transaction: Transaction | null = null;

  /** @internal The open File with this native file pointer, or null. */
  static byPointer(pointer: number): File | null {
    return openFiles.get(pointer) ?? null;
  }

  /** Create an empty file, or take ownership of an existing native file handle. */
  constructor(schemaOrHandle: string | IfcOpenshellFile = 'IFC4') {
    const handle = typeof schemaOrHandle === 'string'
      ? ifcopenshell.parse.newFile(schemaOrHandle, 0, '')
      : schemaOrHandle;
    if (!handle || handle.ptr === 0) throw new IfcOpenShellError('Failed to create IFC file');
    super(handle);
    this.pointer = this.filePointer();
    openFiles.set(this.pointer, this);
  }

  private readonly pointer: number;

  private forget(): void {
    if (openFiles.get(this.pointer) === this) openFiles.delete(this.pointer);
  }

  override destroy(): void {
    this.forget();
    super.destroy();
  }

  override dispose(): void {
    this.forget();
    super.dispose();
  }

  setHistorySize(size: number): void {
    this.historySize = size;
    while (this.history.length > this.historySize) this.history.shift();
  }

  /** Start recording the creations, edits and deletions of entities in a new transaction. */
  beginTransaction(): void {
    if (this.historySize) this.transaction = new Transaction(this);
  }

  /** Keep the current transaction in the history, so that `undo()` can revert it. */
  endTransaction(): void {
    if (!this.transaction) return;
    this.history.push(this.transaction);
    if (this.history.length > this.historySize) this.history.shift();
    this.future = [];
    this.transaction = null;
  }

  /** Revert the changes of the current transaction and stop recording. */
  discardTransaction(): void {
    // Stop recording first, so that the reverts are not recorded.
    const transaction = this.transaction;
    this.transaction = null;
    transaction?.rollback();
  }

  /** Revert the newest transaction of the history. */
  undo(): void {
    const transaction = this.history.pop();
    if (!transaction) return;
    try {
      transaction.rollback();
    } catch (error) {
      throw new UndoSystemError('Error during transaction undo.', transaction, error);
    }
    this.future.push(transaction);
  }

  /** Make again the newest undone transaction. */
  redo(): void {
    const transaction = this.future.pop();
    if (!transaction) return;
    try {
      transaction.commit();
    } catch (error) {
      throw new UndoSystemError('Error during transaction redo.', transaction, error);
    }
    this.history.push(transaction);
  }

  /** Remove an entity, recording its deletion in the current transaction, if any. */
  override remove(entity: EntityInstance): void {
    this.transaction?.storeDelete(entity);
    super.remove(entity);
  }

  /**
   * Enter batch mode, a low-level mechanism to speed up deleting large subgraphs: `remove()`
   * marks entities, and `unbatch()` deletes everything marked at once.
   */
  override batch(): void {
    this.transaction?.batch();
    super.batch();
  }

  /** Exit batch mode, deleting everything marked since `batch()`. */
  override unbatch(): void {
    this.transaction?.unbatch();
    super.unbatch();
  }

  /** Open IFC STEP bytes and retain ownership of the native file. */
  static open(
    bytes: Uint8Array | ArrayBuffer,
    filename?: string,
    options: OpenOptions = {},
  ): File {
    if (options.signal?.aborted) {
      throw abortError('Opening IFC file was aborted', options.signal.reason);
    }
    const handle = ifcopenshell.parse.openBytes(bytes, filename, options.readonly ?? false);
    if (options.signal?.aborted) {
      handle?.destroy();
      throw abortError('Opening IFC file was aborted', options.signal.reason);
    }
    if (!handle || handle.ptr === 0) throw new IfcOpenShellError('Failed to open IFC file');
    return new File(handle);
  }

  get maxId(): number {
    return this.getMaxId();
  }

  get ids(): number[] {
    // The C API yields entities in reverse insertion order; Python iterates by id.
    return this.entityNames().sort((a, b) => a - b);
  }

  get entityCount(): number {
    return this.ids.length;
  }

  declare byId: (id: number) => EntityInstance;
  declare byGuid: (guid: string) => EntityInstance;
  declare byType: (typeName: string) => EntityInstance[];
  declare byTypeExclSubtypes: (typeName: string) => EntityInstance[];
  declare traverse: (entity: EntityInstance, maxDepth: number) => EntityInstance[];
  declare traverseBreadthFirst: (entity: EntityInstance, maxDepth: number) => EntityInstance[];

  /** Create an entity with any of its IFC attributes, using their schema names. */
  create(ifcClass: string, attributes: Record<string, AttributeValueType> = {}): EntityInstance {
    const entity = this.createEntityByName(ifcClass) as EntityInstance | null;
    if (!entity) throw new IfcOpenShellError(`Failed to create ${ifcClass}`);
    // The creation is recorded with its attributes, so their edits are not recorded.
    const transaction = this.transaction;
    this.transaction = null;
    try {
      for (const [name, value] of Object.entries(attributes)) entity.set(name, value);
    } catch (error) {
      this.remove(entity);
      throw error;
    } finally {
      this.transaction = transaction;
    }
    this.transaction?.storeCreate(entity);
    return entity;
  }

  /** General IFC schema version, without addendum or technical corrigendum suffixes. */
  schema(): string {
    return this.schemaIdentifier().replace(/(_ADD|_TC)\d+.*$/, '');
  }

  /** Add an entity, assigning a new id unless `instanceId` is given explicitly. */
  override add(entity: EntityInstance, instanceId = -1): EntityInstance {
    const maxId = this.transaction ? this.getMaxId() : 0;
    const added = super.add(entity, instanceId) as EntityInstance | null;
    if (!added) throw new IfcOpenShellError(`Failed to add ${entity.isA()} to file`);
    if (this.transaction) {
      const created = this.traverse(added, -1).filter(e => e.id() > maxId);
      for (const e of created.reverse()) this.transaction.storeCreate(e);
    }
    return added;
  }

  getInverse(entity: EntityInstance, options: { allowDuplicate?: false; withAttributeIndices?: false }): Set<EntityInstance>;
  getInverse(entity: EntityInstance, options: { allowDuplicate: true; withAttributeIndices: true }): [EntityInstance, number][];
  getInverse(entity: EntityInstance, options: { allowDuplicate: true; withAttributeIndices?: false }): EntityInstance[];
  getInverse(entity: EntityInstance): Set<EntityInstance>;
  getInverse(entity: EntityInstance, options: GetInverseOptions): Set<EntityInstance> | EntityInstance[] | [EntityInstance, number][];
  getInverse(entity: EntityInstance, options: GetInverseOptions = {}): Set<EntityInstance> | EntityInstance[] | [EntityInstance, number][] {
    const { allowDuplicate = false, withAttributeIndices = false } = options;
    if (withAttributeIndices && !allowDuplicate) {
      throw new IfcOpenShellError('withAttributeIndices requires allowDuplicate to be true');
    }
    const entities = this.getInverseList(entity) as EntityInstance[];
    if (withAttributeIndices) {
      const indices = this.getInverseIndices(entity);
      return entities.map((item, i) => [item, indices[i]!] as [EntityInstance, number]);
    }
    if (allowDuplicate) return entities;
    // JS Set uses object identity; native getters produce a fresh handle for each occurrence.
    const unique = new Map<number, EntityInstance>();
    for (const item of entities) {
      if (!unique.has(item.identity())) unique.set(item.identity(), item);
    }
    return new EntityInstanceSet(unique.values());
  }


}

/** Set membership follows IFC identity, like Python entity equality. */
class EntityInstanceSet extends Set<EntityInstance> {
  private readonly byIdentity = new Map<number, EntityInstance>();

  constructor(values: Iterable<EntityInstance>) {
    super();
    for (const value of values) this.add(value);
  }

  override add(value: EntityInstance): this {
    const identity = value.identity();
    if (!this.byIdentity.has(identity)) {
      this.byIdentity.set(identity, value);
      super.add(value);
    }
    return this;
  }

  override has(value: EntityInstance): boolean {
    return this.byIdentity.has(value.identity());
  }

  override delete(value: EntityInstance): boolean {
    const identity = value.identity();
    const member = this.byIdentity.get(identity);
    if (!member) return false;
    this.byIdentity.delete(identity);
    return super.delete(member);
  }

  override clear(): void {
    this.byIdentity.clear();
    super.clear();
  }
}

/** Parse IFC bytes after explicitly loading their schema plugin. */
export function open(bytes: Uint8Array | ArrayBuffer, filename?: string, options?: OpenOptions): File {
  return File.open(bytes, filename, options);
}
