// Port of TestTransaction in ifcopenshell-python/test/test_file.py.
import { beforeAll, beforeEach, afterEach, expect, it } from 'vitest';
import * as ifcopenshell from 'ifcopenshell';
import { createInstance, describeOrSkip } from './_helper.js';

describeOrSkip('Transaction', () => {
  let file: ifcopenshell.File;
  beforeAll(async () => {
    const runtime = await createInstance();
    await runtime.loadPlugin('schema', 'ifc4');
  });
  beforeEach(() => {
    file = new ifcopenshell.File('IFC4');
  });
  afterEach(() => {
    file.dispose();
  });

  it('does nothing without a transaction', () => {
    const wall = file.create('IfcWall');
    file.undo();
    expect(file.byId(wall.id()).isA()).toBe('IfcWall');
  });

  it('undoes and redoes creation', () => {
    const unchanged = file.create('IfcWall');
    file.beginTransaction();
    file.create('IfcWall');
    file.endTransaction();
    file.undo();
    expect(file.byId(unchanged.id()).isA()).toBe('IfcWall');
    expect(() => file.byId(2)).toThrow();
    file.redo();
    expect(file.byId(2).isA()).toBe('IfcWall');
  });

  it('records a creation with its attributes, not their edits', () => {
    file.beginTransaction();
    const id = file.create('IfcWall', { GlobalId: 'id', Name: 'foo' }).id();
    expect(file.transaction!.operations.map(o => o.action)).toEqual(['create']);
    file.endTransaction();
    file.undo();
    file.redo();
    expect(file.byId(id).Name).toBe('foo');
  });

  it('undoes and redoes editing', () => {
    const element = file.create('IfcWall', { Name: 'foo' });
    file.beginTransaction();
    element.Name = 'bar';
    file.endTransaction();
    file.undo();
    expect(element.Name).toBe('foo');
    file.redo();
    expect(element.Name).toBe('bar');
  });

  it('undoes and redoes editing with set() and type wrappers', () => {
    const wrap = (type: string, value: ifcopenshell.AttributeValueType) => {
      const wrapper = file.createEntityByName(type) as ifcopenshell.EntityInstance;
      wrapper.set(0, value);
      return wrapper;
    };
    const property = file.create('IfcPropertySingleValue', { Name: 'p', NominalValue: wrap('IfcLabel', 'foo') });
    file.beginTransaction();
    property.set('NominalValue', wrap('IfcInteger', 3));
    file.endTransaction();
    file.undo();
    expect(property.NominalValue.isA()).toBe('IfcLabel');
    expect(property.NominalValue.wrappedValue).toBe('foo');
    file.redo();
    expect(property.NominalValue.isA()).toBe('IfcInteger');
    expect(property.NominalValue.wrappedValue).toBe(3);
  });

  it('undoes and redoes deletion', () => {
    const element = file.create('IfcWall', { GlobalId: 'id', Name: 'foo' });
    file.beginTransaction();
    file.remove(element);
    file.endTransaction();
    file.undo();
    expect(file.byId(1).Name).toBe('foo');
    file.redo();
    expect(() => file.byId(1)).toThrow();
  });

  it('undoes and redoes deletion with inverse relationships', () => {
    const element = file.create('IfcWall', { GlobalId: 'id' });
    const rel = file.create('IfcRelAggregates');
    rel.RelatingObject = element;
    file.beginTransaction();
    file.remove(element);
    file.endTransaction();
    file.undo();
    expect(rel.RelatingObject.id()).toBe(1);
    file.redo();
    expect(rel.RelatingObject).toBeNull();
  });

  it('undoes and redoes batched deletion with inverse relationships', () => {
    const element = file.create('IfcWall', { GlobalId: 'id' });
    const rel = file.create('IfcRelAggregates');
    rel.RelatingObject = element;
    file.beginTransaction();
    file.batch();
    file.remove(element);
    file.unbatch();
    file.endTransaction();
    file.undo();
    expect(rel.RelatingObject.id()).toBe(1);
    file.redo();
    expect(rel.RelatingObject).toBeNull();
  });

  it('undoes and redoes batched deletion of an aggregate and its members', () => {
    const elements = [0, 1, 2].map(i => file.create('IfcWall', { GlobalId: String(i) }));
    const rel = file.create('IfcRelAggregates', { RelatedObjects: elements });
    const ids = elements.map(element => element.id());
    const relId = rel.id();
    file.beginTransaction();
    file.batch();
    for (const element of [...elements, rel]) file.remove(element);
    file.unbatch();
    file.endTransaction();
    expect(file.entityCount).toBe(0);
    file.undo();
    expect(file.byId(relId).RelatedObjects.map((e: ifcopenshell.EntityInstance) => e.id())).toEqual(ids);
    file.redo();
    expect(file.entityCount).toBe(0);
  });

  it('restores every attribute of a shared inverse after a batched deletion', () => {
    const wall = file.create('IfcWall', { GlobalId: 'wall' });
    const pset = file.create('IfcPropertySet', { GlobalId: 'pset' });
    const rel = file.create('IfcRelDefinesByProperties', { RelatedObjects: [wall], RelatingPropertyDefinition: pset });
    const wallId = wall.id();
    const psetId = pset.id();
    file.beginTransaction();
    file.batch();
    file.remove(wall);
    file.remove(pset);
    file.unbatch();
    file.endTransaction();
    expect(rel.RelatedObjects).toEqual([]);
    expect(rel.RelatingPropertyDefinition).toBeNull();
    file.undo();
    expect(rel.RelatedObjects.map((e: ifcopenshell.EntityInstance) => e.id())).toEqual([wallId]);
    expect(rel.RelatingPropertyDefinition.id()).toBe(psetId);
  });

  it('undoes and redoes deletion with aggregated inverse relationships', () => {
    const element = file.create('IfcWall', { GlobalId: 'id' });
    const rel = file.create('IfcRelAggregates');
    rel.RelatedObjects = [element];
    file.beginTransaction();
    file.remove(element);
    file.endTransaction();
    file.undo();
    expect(rel.RelatedObjects.map((e: ifcopenshell.EntityInstance) => e.id())).toEqual([1]);
    file.redo();
    expect(rel.RelatedObjects).toHaveLength(0);
  });

  it('undoes the editing of invalid default values', () => {
    const element = file.create('IfcWall'); // Invalid, as GlobalId is null.
    file.beginTransaction();
    element.GlobalId = 'id';
    file.endTransaction();
    file.undo();
  });

  it('sets the history size', () => {
    file.setHistorySize(2);
    for (let i = 0; i < 3; i++) {
      file.beginTransaction();
      file.endTransaction();
    }
    expect(file.history).toHaveLength(2);
    file.setHistorySize(1);
    expect(file.history).toHaveLength(1);
  });

  it('records nothing with a history size of 0', () => {
    file.setHistorySize(0);
    file.beginTransaction();
    expect(file.transaction).toBeNull();
  });

  it('discards the active transaction', () => {
    file.beginTransaction();
    file.discardTransaction();
    file.endTransaction();
    expect(file.history).toHaveLength(0);
  });

  it('reverts the changes of a discarded transaction', () => {
    const wall = file.create('IfcWall', { GlobalId: 'id', Name: 'foo' });
    file.beginTransaction();
    wall.Name = 'bar';
    file.create('IfcWall', { GlobalId: 'other' });
    file.discardTransaction();
    expect(wall.Name).toBe('foo');
    expect(file.entityCount).toBe(1);
    expect(file.history).toHaveLength(0);
  });

  it('clears the redo stack when a transaction ends', () => {
    file.beginTransaction();
    file.create('IfcWall');
    file.endTransaction();
    file.undo();
    expect(file.future).toHaveLength(1);
    file.beginTransaction();
    file.endTransaction();
    expect(file.future).toHaveLength(0);
  });

  it('redoes without anything in the redo stack', () => {
    file.redo();
  });

  it('undoes and redoes added elements', () => {
    using other = new ifcopenshell.File('IFC4');
    const element = other.create('IfcWall');
    file.beginTransaction();
    file.add(element);
    file.endTransaction();
    file.undo();
    expect(file.entityCount).toBe(0);
    file.redo();
    expect(file.entityCount).toBe(1);
  });

  it('undoes and redoes added subelements', () => {
    using other = new ifcopenshell.File('IFC4');
    const owner = other.create('IfcOwnerHistory');
    const element = other.create('IfcWall', { OwnerHistory: owner });
    file.beginTransaction();
    file.add(element);
    file.endTransaction();
    file.undo();
    expect(file.entityCount).toBe(0);
    file.redo();
    expect(file.entityCount).toBe(2);
  });

  it('wraps errors of undo and redo in UndoSystemError', () => {
    const broken = new ifcopenshell.Transaction(file);
    broken.operations.push({ action: 'edit', id: 999, index: 0, old: null, new: null });
    file.future.push(broken);
    expect(() => file.redo()).toThrow(ifcopenshell.UndoSystemError);
    broken.operations = [{ action: 'create', value: { id: 999, type: 'IfcWall' } }];
    file.history.push(broken);
    expect(() => file.undo()).toThrow(ifcopenshell.UndoSystemError);
  });
});
