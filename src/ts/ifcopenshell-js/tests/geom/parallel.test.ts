// This file was generated with the assistance of an AI coding tool.
import { expect, it } from 'vitest';
import * as ifcopenshell from 'ifcopenshell';
import * as geom from 'ifcopenshell/geom';
import type { ParallelShape } from 'ifcopenshell/geom';
import { describeOrSkip } from '../_helper.js';

// Boxes of different sizes, one product each, and an opening the iterator must leave out.
function model(count: number): Uint8Array {
  const lines = [
    '#1=IFCCARTESIANPOINT((0.,0.,0.));',
    '#2=IFCAXIS2PLACEMENT3D(#1,$,$);',
    '#3=IFCDIRECTION((0.,0.,1.));',
    "#4=IFCGEOMETRICREPRESENTATIONCONTEXT($,'Model',3,1.E-5,#2,$);",
  ];
  let id = 10;
  for (let i = 0; i < count; i++) {
    const type = i === 0 ? 'IFCOPENINGELEMENT' : 'IFCBUILDINGELEMENTPROXY';
    lines.push(
      `#${id}=IFCRECTANGLEPROFILEDEF(.AREA.,$,$,${i + 1}.,1.);`,
      `#${id + 1}=IFCEXTRUDEDAREASOLID(#${id},#2,#3,1.);`,
      `#${id + 2}=IFCSHAPEREPRESENTATION(#4,'Body','SweptSolid',(#${id + 1}));`,
      `#${id + 3}=IFCPRODUCTDEFINITIONSHAPE($,$,(#${id + 2}));`,
      `#${id + 4}=IFCLOCALPLACEMENT($,#2);`,
      `#${id + 5}=${type}('${String(i).padStart(22, '0')}',$,'P${i}',$,$,#${id + 4},#${id + 3},$${i === 0 ? ',.OPENING.' : ',.NOTDEFINED.'});`,
    );
    id += 10;
  }
  return new TextEncoder().encode(`ISO-10303-21;
HEADER;
FILE_DESCRIPTION((''),'2;1');
FILE_NAME('','',(),(),'','','');
FILE_SCHEMA(('IFC4'));
ENDSEC;
DATA;
${lines.join('\n')}
ENDSEC;
END-ISO-10303-21;`);
}

async function collect(shapes: AsyncIterable<ParallelShape>): Promise<ParallelShape[]> {
  const result: ParallelShape[] = [];
  for await (const shape of shapes) result.push(shape);
  return result.sort((a, b) => a.id - b.id);
}

describeOrSkip('iterateParallel', () => {
  it('converts the same shapes as one Iterator, split over workers', async () => {
    const runtime = await ifcopenshell.init();
    await runtime.loadPlugin('schema', 'ifc4');
    await runtime.loadPlugin('mapping', 'ifc4');
    await runtime.loadPlugin('kernel', 'manifold');
    const bytes = model(9);
    const exclude = ['IfcOpeningElement'];

    using file = ifcopenshell.open(bytes);
    const settings = new geom.Settings();
    settings.set('weld-vertices', false);
    using iterator = new geom.Iterator(settings, file, { geometryLibrary: 'manifold', exclude });
    const expected: { id: number; vertices: Float64Array; faces: Int32Array }[] = [];
    expect(iterator.initialize()).toBe(true);
    do {
      const element = iterator.get()!;
      const geometry = element.asTriangulationElement()!.geometry();
      expected.push({ id: element.id(), vertices: geometry.vertsBuffer(), faces: geometry.facesBuffer() });
    } while (iterator.next());
    expected.sort((a, b) => a.id - b.id);

    const shapes = await collect(geom.iterateParallel(bytes, {
      workers: 3, geometryLibrary: 'manifold', settings: { 'weld-vertices': false }, exclude,
    }));
    expect(shapes.map((shape) => shape.id)).toEqual(expected.map((shape) => shape.id));
    shapes.forEach((shape, i) => {
      expect(shape.vertices).toEqual(expected[i]!.vertices);
      expect(shape.faces).toEqual(expected[i]!.faces);
      expect(shape.transformation).toHaveLength(16);
      expect(shape.type).toBe('IfcBuildingElementProxy');
    });
  });

  it('converts only the included products, with more workers than products', async () => {
    const bytes = model(4);
    const shapes = await collect(geom.iterateParallel(bytes, { workers: 5, geometryLibrary: 'manifold', include: [25, 45] }));
    expect(shapes.map((shape) => shape.id)).toEqual([25, 45]);
  });

  it('loads every plugin of a hybrid kernel', async () => {
    const shapes = await collect(geom.iterateParallel(model(3), {
      workers: 2, geometryLibrary: 'hybrid-manifold-opencascade', exclude: ['IfcOpeningElement'],
    }));
    expect(shapes).toHaveLength(2);
  });

  it('rejects with the worker error and stops on abort', async () => {
    await expect(collect(geom.iterateParallel(model(2), { workers: 2, geometryLibrary: 'no-such-kernel' }))).rejects.toThrow(/Geometry worker/);
    const controller = new AbortController();
    controller.abort();
    await expect(collect(geom.iterateParallel(model(2), { signal: controller.signal }))).rejects.toThrow(/aborted/);
  });
});
