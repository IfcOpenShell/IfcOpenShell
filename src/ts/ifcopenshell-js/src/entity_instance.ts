// This file was generated with the assistance of an AI coding tool.

import { IfcOpenshellInstance } from '@ifcopenshell/wasm/api';
import type { AttributeValueType as NativeAttributeValueType } from '@ifcopenshell/wasm/api';
import { IfcOpenShellError } from './init.js';
import { File } from './file.js';

/** Values decoded by the native WASM attribute typemap. */
export type AttributeValueType = NativeAttributeValueType<EntityInstance>;

export type EntityInfoValue<T = never> = null | boolean | number | bigint | string | EntityInstance | EntityInstanceInfo<T> | T | EntityInfoValue<T>[];

/** Flat dictionary returned by `EntityInstance.getInfo()`. */
export interface EntityInstanceInfo<T = never> {
  id?: number;
  type: string;
  [attribute: string]: EntityInfoValue<T> | undefined;
}

export interface GetInfoOptions<T = EntityInstanceInfo> {
  includeIdentifier?: boolean;
  recursive?: boolean;
  ignore?: readonly string[];
  returnType?: (info: EntityInstanceInfo<unknown>) => T;
}

/**
 * IFC entity instance.
 *
 * Schema attributes are properties, as in Python: `wall.Name`,
 * `wall.Name = 'W1'`, and inverse attributes such as `wall.Decomposes`.
 * Unknown attributes throw instead of reading `undefined` or adding a property.
 * `get` and `set` remain for index access and computed names.
 */
export class EntityInstance extends IfcOpenshellInstance {
  /** Schema attribute or inverse, such as `Name` or `Decomposes`. */
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  [ifcAttribute: Capitalize<string>]: any;
  /** Value of a defined-type wrapper such as `IfcLabel`. */
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  declare wrappedValue: any;

  constructor(
    handle: IfcOpenshellInstance,
  ) {
    super(handle);
  }

  override isA(name: string): boolean;
  override isA(withSchema?: boolean): string;
  override isA(nameOrSchema: string | boolean = false): string | boolean {
    return typeof nameOrSchema === 'string'
      ? super.isA(nameOrSchema)
      : this.className(nameOrSchema);
  }

  /** Read an attribute by name or index. Prefer `entity.Name`. */
  get(nameOrIndex: string | number): AttributeValueType {
    if (typeof nameOrIndex === 'string') {
      // Inverse attributes are served through the same accessor, as getattr() does in Python.
      if (this.inverseAttributes().includes(nameOrIndex)) {
        return this.inverse(nameOrIndex) as unknown as AttributeValueType;
      }
      return this.getArgumentByName(nameOrIndex) as AttributeValueType;
    }
    return this.getArgument(nameOrIndex) as AttributeValueType;
  }

  /**
   * `g(value)` where `f(value)` holds, applied to each item of nested lists, as
   * entity_instance.walk in Python.
   */
  static walk(f: (value: unknown) => boolean, g: (value: unknown) => unknown, value: unknown): unknown {
    if (Array.isArray(value)) return value.map(item => EntityInstance.walk(f, g, item));
    return f(value) ? g(value) : value;
  }

  attributes(): string[] {
    return this.getAttributeNames();
  }

  /** The attribute values in order, as iterating an entity_instance in Python. */
  *[Symbol.iterator](): IterableIterator<AttributeValueType> {
    const count = this.getAttributeNames().length;
    for (let i = 0; i < count; i++) yield this.getArgument(i) as AttributeValueType;
  }

  /** The open File that contains this entity, or null. */
  override file(): File | null {
    return File.byPointer(this.filePointer());
  }

  entries(): [string, AttributeValueType][] {
    return this.attributes().map((name) => [name, this.get(name)]);
  }

  /**
   * Return the entity id, type, and decoded forward attributes.
   *
   * With `recursive`, referenced entities are expanded as well.
   */
  getInfo(options?: GetInfoOptions): EntityInstanceInfo;
  getInfo<T>(options: Omit<GetInfoOptions<T>, 'returnType'> & { returnType: (info: EntityInstanceInfo<unknown>) => T }): T;
  getInfo<T = EntityInstanceInfo>(options: GetInfoOptions<T> = {}): T | EntityInstanceInfo<T> {
    const active = new Set<number>();
    const ignore = new Set(options.ignore);
    const mapValue = (value: AttributeValueType): EntityInfoValue<T> => {
      if (value instanceof EntityInstance) {
        return buildInfo(value);
      }
      if (Array.isArray(value)) {
        return value.map(mapValue);
      }
      return value;
    }
    const buildInfo = (instance: EntityInstance): T | EntityInstanceInfo<T> => {
      const identity = instance.identity();
      if (active.has(identity)) throw new RangeError('Cyclic entity reference in recursive getInfo');
      active.add(identity);
      const info: EntityInstanceInfo<T> = options.includeIdentifier ?? true
        ? { id: instance.id(), type: instance.isA() }
        : { type: instance.isA() };
      try {
        for (const name of instance.attributes()) {
          if (ignore.has(name)) continue;
          const value = instance.get(name);
          if (options.recursive) {
            info[name] = mapValue(value);
          } else {
            info[name] = value;
          }
        }
        return options.returnType ? options.returnType(info) : info;
      } finally {
        active.delete(identity);
      }
    };
    return buildInfo(this);
  }

  inverseAttributes(): string[] {
    return this.getInverseAttributeNames();
  }

  /** Return entities referenced by the named inverse attribute. */
  inverse(name: string): EntityInstance[] {
    return this.getInverse(name) as EntityInstance[];
  }

  attributeIndex(name: string): number {
    return this.getArgumentIndex(name);
  }

  attributeName(index: number): string {
    return this.getArgumentName(index);
  }

  attributeType(nameOrIndex: string | number): string {
    const index = typeof nameOrIndex === 'number' ? nameOrIndex : this.attributeIndex(nameOrIndex);
    return this.getArgumentType(index);
  }

  attributeCategory(name: string): number {
    return this.getAttributeCategory(name);
  }

  /** Set an attribute by name or index. Prefer `entity.Name = value`. */
  set(nameOrIndex: string | number, value: AttributeValueType): void {
    if (typeof nameOrIndex === 'string' && this.inverseAttributes().includes(nameOrIndex)) {
      throw new IfcOpenShellError(`Cannot set inverse attribute ${nameOrIndex}`);
    }
    this.setArgument(typeof nameOrIndex === 'number' ? nameOrIndex : this.getArgumentIndex(nameOrIndex), value);
  }

  /**
   * Write an attribute by index. Typed values such as IfcLabel('x') created in another file are
   * recreated in this one, since they have no identity; Python accepts them the same way.
   */
  override setArgument(index: number, value: AttributeValueType): void {
    const owned = this.ownValue(value);
    // The edit is recorded in the transaction of the file, if any.
    this.file()?.transaction?.storeEdit(this, index, owned);
    super.setArgument(index, owned as never);
  }

  private ownValue(value: unknown): unknown {
    if (Array.isArray(value)) return value.map(item => this.ownValue(item));
    if (value instanceof EntityInstance && value.id() === 0 && value.filePointer() !== this.filePointer()) {
      const file = this.file();
      if (file) return file.create(value.isA(), [this.ownValue(value.wrappedValue) as AttributeValueType]);
    }
    return value;
  }
}

/**
 * Rejects names that neither EntityInstance nor the native class defines. Writes are rejected
 * like Python's AttributeError; reads are rejected only for capitalized names, because promises,
 * test matchers and serializers probe lowercase names such as `then` or `toJSON`.
 * `getPrototypeOf` exposes the native prototype so `instanceof IfcOpenshellInstance` still holds.
 */
Object.setPrototypeOf(EntityInstance.prototype, new Proxy(IfcOpenshellInstance.prototype, {
  getPrototypeOf(target) {
    return target;
  },
  get(target, key, receiver) {
    // entity[0] reads the first attribute, as Python entity indexing.
    if (typeof key === 'string' && /^\d+$/.test(key)) return (receiver as EntityInstance).getArgument(Number(key));
    if (key === 'Dim' && !(key in target)) {
      // Derived attribute of geometric items, which Python computes from the schema's EXPRESS rules.
      const dim = dimensionCount(receiver as EntityInstance);
      if (dim !== null) return dim;
    }
    if (typeof key === 'string' && /^[A-Z]/.test(key) && !(key in target)) throw noAttribute(receiver, key);
    return Reflect.get(target, key, receiver);
  },
  set(target, key, value, receiver) {
    if (typeof key === 'string' && /^\d+$/.test(key)) {
      (receiver as EntityInstance).set(Number(key), value);
      return true;
    }
    if (typeof key === 'string' && !(key in target)) throw noAttribute(receiver, key);
    return Reflect.set(target, key, value, receiver);
  },
}));

/** The derived `Dim` (IfcDimensionCount) of a geometric representation item, or null where it has none. */
function dimensionCount(entity: EntityInstance): number | null {
  const e = entity as unknown as Record<string, unknown>;
  const first = (values: unknown) => (values ? Array.from(values as Iterable<unknown>)[0] : undefined);
  const of = (item: unknown): number | null => (item ? dimensionCount(item as EntityInstance) : null);
  const is = (name: string) => entity.isA(name);
  if (is('IfcCartesianPoint')) return Array.from(e.Coordinates as Iterable<unknown>).length;
  if (is('IfcDirection')) return Array.from(e.DirectionRatios as Iterable<unknown>).length;
  if (is('IfcCartesianPointList2D') || is('IfcAxis2Placement2D') || is('IfcCartesianTransformationOperator2D') || is('IfcOffsetCurve2D')) return 2;
  if (is('IfcCartesianPointList3D') || is('IfcAxis2Placement3D') || is('IfcAxis1Placement') || is('IfcCartesianTransformationOperator3D') || is('IfcOffsetCurve3D') || is('IfcSurface') || is('IfcSolidModel')) return 3;
  if (is('IfcPlacement')) return of(e.Location);
  if (is('IfcVector')) return of(e.Orientation);
  if (is('IfcPolyline')) return of(first(e.Points));
  if (is('IfcIndexedPolyCurve')) return of(e.Points);
  if (is('IfcLine')) return of(e.Pnt);
  if (is('IfcConic')) return of(e.Position);
  if (is('IfcTrimmedCurve') || is('IfcOffsetCurve') || is('IfcPointOnCurve')) return of(e.BasisCurve);
  if (is('IfcCompositeCurve')) return of(first(e.Segments));
  if (is('IfcCompositeCurveSegment')) return of(e.ParentCurve);
  if (is('IfcBSplineCurve')) return of(first(e.ControlPointsList));
  return null;
}

function noAttribute(entity: EntityInstance, name: string): IfcOpenShellError {
  return new IfcOpenShellError(`entity instance of type '${entity.className(true)}' has no attribute '${name}'`);
}

/** One generated subclass per schema-qualified IFC class, carrying its attribute accessors. */
const instanceClasses = new Map<string, typeof EntityInstance>();

/**
 * @internal Wrap a native instance, installing `entity.AttributeName` accessors for its class.
 * Registered as the WASM instance factory. An entity of an open File has one wrapper, so that ===,
 * Set and Map compare entities by identity(), as Python's == does.
 */
export function adoptInstance(handle: IfcOpenshellInstance): EntityInstance {
  const file = File.byPointer(handle.filePointer());
  const identity = handle.identity();
  const known = file?.entityByIdentity(identity);
  if (known) {
    handle.destroy();
    return known;
  }
  const key = handle.className(true);
  let InstanceClass = instanceClasses.get(key);
  if (!InstanceClass) {
    InstanceClass = class extends EntityInstance {};
    Object.defineProperty(InstanceClass, 'name', { value: handle.className(false) });
    // Chrome labels objects by the compiled class name, ignoring the `name` override above.
    Object.defineProperty(InstanceClass.prototype, Symbol.toStringTag, { value: handle.className(false) });
    defineAttributeAccessors(InstanceClass.prototype, handle);
    instanceClasses.set(key, InstanceClass);
  }
  const entity = new InstanceClass(handle);
  file?.rememberEntity(identity, entity);
  return entity;
}

/** The attributes that IfcGeometricRepresentationSubContext derives from its ParentContext. */
const SUBCONTEXT_DERIVED = new Set(['WorldCoordinateSystem', 'CoordinateSpaceDimension', 'TrueNorth', 'Precision']);

/** Non-enumerable, so listing an entity does not read every attribute. */
function defineAttributeAccessors(prototype: EntityInstance, handle: IfcOpenshellInstance): void {
  const subcontext = handle.isA('IfcGeometricRepresentationSubContext');
  for (const name of handle.getAttributeNames()) {
    if (name in prototype) continue;
    const index = handle.getArgumentIndex(name);
    // A subcontext derives these attributes from its parent context, as Python's EXPRESS rules compute them.
    const fromParent = subcontext && SUBCONTEXT_DERIVED.has(name);
    Object.defineProperty(prototype, name, {
      get(this: EntityInstance) {
        const value = this.getArgument(index);
        if (value !== null || !fromParent) return value;
        const parent = (this as unknown as { ParentContext?: Record<string, AttributeValueType> | null }).ParentContext;
        return parent ? parent[name] ?? null : null;
      },
      set(this: EntityInstance, value: AttributeValueType) {
        this.setArgument(index, value);
      },
    });
  }
  for (const name of handle.getInverseAttributeNames()) {
    if (name in prototype) continue;
    Object.defineProperty(prototype, name, {
      get(this: EntityInstance) {
        return this.inverse(name);
      },
      set() {
        throw new IfcOpenShellError(`Cannot set inverse attribute ${name}`);
      },
    });
  }
}
