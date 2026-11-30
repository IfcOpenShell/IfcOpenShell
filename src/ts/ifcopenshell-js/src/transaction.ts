// This file was generated with the assistance of an AI coding tool.

// Not from './init.js': init.ts imports this module through entity_instance.ts and file.ts.
import { IfcOpenShellError, IfcOpenshellInstance } from '@ifcopenshell/wasm/api';
import type { AttributeValueType, EntityInstance } from './entity_instance.js';
import type { File } from './file.js';

/** An attribute value as a transaction stores it: entities by id, type wrappers by type and value. */
export type SerialisedValue =
  | null
  | boolean
  | number
  | bigint
  | string
  | { id: number }
  | { type: string; value: unknown }
  | ArrayBufferView
  | SerialisedValue[];

/** An attribute index of an entity that references a deleted entity, and its value at deletion. */
export type InverseReference = [index: number, value: SerialisedValue];

/** References to deleted entities, by the id of the entity that holds them. */
export type ElementInverses = Map<number, InverseReference[]>;

/** The serialised getInfo() of an entity. */
export interface SerialisedEntity {
  id: number;
  type: string;
  [attribute: string]: SerialisedValue;
}

export interface CreateOperation {
  action: 'create';
  value: SerialisedEntity;
}

export interface EditOperation {
  action: 'edit';
  id: number;
  index: number;
  old: SerialisedValue;
  new: SerialisedValue;
}

export interface DeleteOperation {
  action: 'delete';
  inverses: ElementInverses;
  value: SerialisedEntity;
}

export interface BatchDeleteOperation {
  action: 'batch_delete';
  inverses: ElementInverses;
}

export type TransactionOperation = CreateOperation | EditOperation | DeleteOperation | BatchDeleteOperation;

/** An error while undoing or redoing a transaction, as UndoSystemError in Python. */
export class UndoSystemError extends IfcOpenShellError {
  readonly transaction: Transaction;

  constructor(message: string, transaction: Transaction, cause?: unknown) {
    super(message, cause);
    this.name = 'UndoSystemError';
    this.transaction = transaction;
  }
}

function isEntity(value: unknown): value is EntityInstance {
  return value instanceof IfcOpenshellInstance;
}

function isSerialisedReference(value: unknown): value is { id?: number; type?: string; value?: unknown } {
  return value !== null
    && typeof value === 'object'
    && !Array.isArray(value)
    && !ArrayBuffer.isView(value)
    && !isEntity(value);
}

function walk(f: (value: unknown) => boolean, g: (value: unknown) => unknown, value: unknown): unknown {
  if (Array.isArray(value)) return value.map(item => walk(f, g, item));
  return f(value) ? g(value) : value;
}

/**
 * The creations, edits and deletions made to a file between `beginTransaction()` and
 * `endTransaction()`, which `rollback()` reverts and `commit()` makes again. As Transaction in
 * Python's ifcopenshell.file.
 */
export class Transaction {
  readonly file: File;
  operations: TransactionOperation[] = [];
  isBatched = false;
  batchDeleteIndex = 0;
  batchInverses: ElementInverses = new Map();

  constructor(file: File) {
    this.file = file;
  }

  serialiseEntityInstance(element: EntityInstance): SerialisedEntity {
    const info = element.getInfo() as Record<string, unknown>;
    const serialised: Record<string, SerialisedValue> = {};
    for (const [key, value] of Object.entries(info)) serialised[key] = this.serialiseValue(value);
    return serialised as SerialisedEntity;
  }

  serialiseValue(value: unknown): SerialisedValue {
    return walk(
      isEntity,
      v => {
        const entity = v as EntityInstance;
        return entity.id() ? { id: entity.id() } : { type: entity.isA(), value: entity.wrappedValue };
      },
      value,
    ) as SerialisedValue;
  }

  unserialiseValue(value: SerialisedValue): AttributeValueType {
    return walk(
      isSerialisedReference,
      v => {
        const reference = v as { id?: number; type: string; value?: unknown };
        return reference.id ? this.file.byId(reference.id) : this.createTypeWrapper(reference.type, reference.value);
      },
      value,
    ) as AttributeValueType;
  }

  batch(): void {
    this.isBatched = true;
    this.batchDeleteIndex = this.operations.length;
    this.batchInverses = new Map();
  }

  unbatch(): void {
    if (this.batchInverses.size) {
      this.operations.splice(this.batchDeleteIndex, 0, { action: 'batch_delete', inverses: this.batchInverses });
    }
    this.isBatched = false;
    this.batchDeleteIndex = 0;
    this.batchInverses = new Map();
  }

  storeCreate(element: EntityInstance): void {
    if (element.id()) this.operations.push({ action: 'create', value: this.serialiseEntityInstance(element) });
  }

  storeEdit(element: EntityInstance, index: number, value: unknown): void {
    if (!element.id()) return;
    this.operations.push({
      action: 'edit',
      id: element.id(),
      index,
      old: this.serialiseValue(element.getArgument(index)),
      new: this.serialiseValue(value),
    });
  }

  storeDelete(element: EntityInstance): void {
    const inverses: ElementInverses = new Map();
    for (const inverse of this.file.getInverse(element)) {
      if (this.isBatched) {
        // Record an inverse once per batch, when the first instance it references is deleted.
        // Recording it again for every member of a large aggregate is quadratic in its length.
        if (!this.batchInverses.has(inverse.id())) {
          this.batchInverses.set(inverse.id(), this.getEntityReferences(inverse));
        }
      } else {
        inverses.set(inverse.id(), this.getEntityReferences(inverse));
      }
    }
    this.operations.push({ action: 'delete', inverses, value: this.serialiseEntityInstance(element) });
  }

  getEntityReferences(inverse: EntityInstance): InverseReference[] {
    const references: InverseReference[] = [];
    const count = inverse.attributes().length;
    for (let i = 0; i < count; i++) {
      const attribute = inverse.getArgument(i);
      if (this.hasEntityReference(attribute)) references.push([i, this.serialiseValue(attribute)]);
    }
    return references;
  }

  hasEntityReference(value: unknown): boolean {
    if (Array.isArray(value)) return value.some(v => this.hasEntityReference(v));
    return isEntity(value);
  }

  /** Revert the operations, newest first. */
  rollback(): void {
    for (let i = this.operations.length - 1; i >= 0; i--) {
      const operation = this.operations[i]!;
      switch (operation.action) {
        case 'create': {
          const element = this.file.byId(operation.value.id);
          if (element.attributes().includes('GlobalId') && element.get('GlobalId') == null) {
            // Otherwise IfcOpenShell refuses to remove the entity.
            element.set('GlobalId', 'x');
          }
          this.file.remove(element);
          break;
        }
        case 'edit': {
          const element = this.file.byId(operation.id);
          try {
            element.set(operation.index, this.unserialiseValue(operation.old));
          } catch {
            // IfcOpenShell may create, but not allow editing of, invalid values.
          }
          break;
        }
        case 'delete':
          this.recreate(operation.value);
          this.restoreInverses(operation.inverses);
          break;
        case 'batch_delete':
          this.restoreInverses(operation.inverses);
          break;
        default:
          operation satisfies never;
      }
    }
  }

  /** Make the operations again, oldest first. */
  commit(): void {
    for (const operation of this.operations) {
      switch (operation.action) {
        case 'create':
          this.recreate(operation.value);
          break;
        case 'edit': {
          const element = this.file.byId(operation.id);
          element.set(operation.index, this.unserialiseValue(operation.new));
          break;
        }
        case 'delete':
          this.file.remove(this.file.byId(operation.value.id));
          break;
        case 'batch_delete':
          break;
        default:
          operation satisfies never;
      }
    }
  }

  /** A defined-type wrapper such as IfcLabel, which has no id, so creating it is not recorded. */
  private createTypeWrapper(type: string, value: unknown): EntityInstance {
    const wrapper = this.file.createEntityByName(type) as EntityInstance | null;
    if (!wrapper) throw new IfcOpenShellError(`Failed to create ${type}`);
    wrapper.set(0, value as AttributeValueType);
    return wrapper;
  }

  /** Create the entity with its id, as create_entity(type, id=...) in Python, then set its attributes. */
  private recreate(value: SerialisedEntity): void {
    const element = this.file.createEntityByNameWithId(value.type, value.id) as EntityInstance | null;
    if (!element) throw new IfcOpenShellError(`Failed to create ${value.type} #${value.id}`);
    this.file.transaction?.storeCreate(element);
    for (const [key, attribute] of Object.entries(value)) {
      if (key === 'id' || key === 'type') continue;
      try {
        element.set(key, this.unserialiseValue(attribute));
      } catch {
        // IfcOpenShell may create, but not allow editing of, invalid values.
      }
    }
  }

  private restoreInverses(inverses: ElementInverses): void {
    for (const [inverseId, data] of inverses) {
      const inverse = this.file.byId(inverseId);
      for (const [index, value] of data) inverse.set(index, this.unserialiseValue(value));
    }
  }
}
