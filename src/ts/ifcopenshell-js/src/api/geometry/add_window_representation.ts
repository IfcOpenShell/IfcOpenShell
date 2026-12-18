// Transpiled from src/ifcopenshell-python/ifcopenshell/api/geometry/add_window_representation.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_geometry_add_shape_aspect from "../../api/geometry/add_shape_aspect.js";
import * as tupleKeys from "../../helpers/collections.js";
import * as np from "numpy-ts";
import * as util_shape_builder from "../../util/shape_builder.js";
import * as util_unit from "../../util/unit.js";

export type WINDOW_TYPE = "SINGLE_PANEL" | "DOUBLE_PANEL_HORIZONTAL" | "DOUBLE_PANEL_VERTICAL" | "TRIPLE_PANEL_BOTTOM" | "TRIPLE_PANEL_HORIZONTAL" | "TRIPLE_PANEL_LEFT" | "TRIPLE_PANEL_RIGHT" | "TRIPLE_PANEL_TOP" | "TRIPLE_PANEL_VERTICAL";

export const DEFAULT_PANEL_SCHEMAS: any = ({ "SINGLE_PANEL": [[0]], "DOUBLE_PANEL_HORIZONTAL": [[0], [1]], "DOUBLE_PANEL_VERTICAL": [[0, 1]], "TRIPLE_PANEL_BOTTOM": [[0, 1], [2, 2]], "TRIPLE_PANEL_TOP": [[0, 0], [1, 2]], "TRIPLE_PANEL_LEFT": [[0, 1], [0, 2]], "TRIPLE_PANEL_RIGHT": [[0, 1], [2, 1]], "TRIPLE_PANEL_HORIZONTAL": [[0], [1], [2]], "TRIPLE_PANEL_VERTICAL": [[0, 1, 2]] });

export function createIfcWindowFrameSimple(builder: util_shape_builder.ShapeBuilder, size: np.NDArray, thickness: any, options: { position?: any; } = {}): Array<ifcopenshell.EntityInstance> {
  let { position = null, } = options;
  let curSegment: any, i: any, inner: any, npX: any, npY: any, npZ: any, outer: any, panelProfile: any, points: any, segments: any, segmentsItems: any, side: any, thBottom: any, thLeft: any, thRight: any, thUp: any, thickness_: any;
  if (!((Array.isArray(thickness)))) {
    thickness = Array.from({ length: 4 }).flatMap(() => [thickness]);
  }
  if ((position == null)) {
    position = (np.zeros([3]) as np.NDArray);
  }
  [npX, npY, npZ] = [0, 1, 2];
  const npXZ = [0, 2];
  [thLeft, thUp, thRight, thBottom] = thickness;
  function getExtrudedProfile(profile: ifcopenshell.EntityInstance): ifcopenshell.EntityInstance {
    return builder.extrude(profile, { magnitude: (size.get([npY]) as number), position, ...{ ...tupleKeys.keywords(builder.extrudeKwargs("Y"), []) } });
  }

  if ((thickness.filter((v: any) => v === 0).length === 0)) {
    const panelRect = builder.rectangle({ size: size.iindex(np.asarray(npXZ)) });
    const innerRectSize = np.subtract(size, np.asarray([(thLeft + thRight), 0, (thBottom + thUp)]));
    const innerRect = builder.rectangle({ size: innerRectSize.iindex(np.asarray(npXZ)), position: [thLeft, thBottom] });
    panelProfile = builder.profile(panelRect, { innerCurves: innerRect });
    return [getExtrudedProfile(panelProfile)];
  } else {
    function getSegmentsFromThickness(): Array<Array<number>> {
      const segments = [];
      let curSegment = [];
      for (const [i, thickness_] of Array.from<any>(thickness).entries()) {
        if ((thickness_ === 0)) {
          if (curSegment.length > 0) {
            segments.push((Array.from<any>(curSegment) as any));
          }
          curSegment = [];
        } else {
          curSegment.push(i);
        }
      }
      if (curSegment.length > 0) {
        if (((segments.length > 0) && (segments[0][0] === 0))) {
          segments[0] = [...(Array.from<any>(curSegment) as any), ...segments[0]];
        } else {
          segments.push((Array.from<any>(curSegment) as any));
        }
      }
      return segments;
    }

    const outerCoords = [[[0, 0], [0, (size.get([npZ]) as number)]], [[0, (size.get([npZ]) as number)], [(size.get([npX]) as number), (size.get([npZ]) as number)]], [[(size.get([npX]) as number), (size.get([npZ]) as number)], [(size.get([npX]) as number), 0]], [[(size.get([npX]) as number), 0], [0, 0]]];
    const innerCoords = [[[thLeft, thBottom], [thLeft, ((size.get([npZ]) as number) - thUp)]], [[thLeft, ((size.get([npZ]) as number) - thUp)], [((size.get([npX]) as number) - thRight), ((size.get([npZ]) as number) - thUp)]], [[((size.get([npX]) as number) - thRight), ((size.get([npZ]) as number) - thUp)], [((size.get([npX]) as number) - thRight), thBottom]], [[((size.get([npX]) as number) - thRight), thBottom], [thLeft, thBottom]]];
    function getPoints(segment: Array<number>): Array<[number, number]> {
      let side: any;
      const points = [];
      for (side of segment) {
        const outer = outerCoords[side];
        if ((side === segment[0])) {
          points.push(outer[0]);
        }
        points.push(outer[1]);
      }
      for (side of Array.from<any>(segment).reverse()) {
        const inner = innerCoords[side];
        if ((side === segment.at(-1))) {
          points.push(inner[1]);
        }
        points.push(inner[0]);
      }
      return points;
    }

    segments = getSegmentsFromThickness();
    segmentsItems = [];
    for (const seg of segments) {
      const polyline = builder.polyline(getPoints(seg), { closed: true });
      panelProfile = builder.profile(polyline);
      segmentsItems.push(getExtrudedProfile(panelProfile));
    }
    return segmentsItems;
  }
  return null;
}

export function windowLShapeCheck(liningToPanelOffsetYFull: number, liningDepth: number, liningToPanelOffsetX: Array<number>, liningThickness: Array<number>): boolean {
  const lShapeCheck = ((liningToPanelOffsetYFull < liningDepth) && Array.from<any>(((...lists: any[][]) => Array.from({ length: Math.min(...lists.map((list) => list.length)) }, (_, i) => lists.map((list) => list[i])))(Array.from<any>(liningThickness), Array.from<any>(liningToPanelOffsetX))).map(([th, xOffset]: any) => ((xOffset < th))).some(Boolean));
  return lShapeCheck;
}

export function createIfcWindow(builder: util_shape_builder.ShapeBuilder, liningSize: np.NDArray, liningThickness: Array<number>, liningToPanelOffsetX: number, liningToPanelOffsetYFull: number, frameSize: np.NDArray, frameThickness: number, glassThickness: number, position: np.NDArray, options: { xOffsets?: Array<number> | null; } = {}): { [key: string]: Array<ifcopenshell.EntityInstance> } {
  let { xOffsets = null, } = options;
  let liningItems: any;
  liningItems = [];
  let mainLiningSize = liningSize;
  const npY = 1;
  if ((xOffsets == null)) {
    xOffsets = Array.from({ length: 4 }).flatMap(() => [liningToPanelOffsetX]);
  }
  const lShapeCheck = windowLShapeCheck(liningToPanelOffsetYFull, (liningSize.get([npY]) as number), xOffsets, liningThickness);
  if (lShapeCheck) {
    mainLiningSize = liningSize.copy();
    mainLiningSize.set([npY], liningToPanelOffsetYFull);
    const secondLiningSize = liningSize.copy();
    secondLiningSize.set([npY], ((liningSize.get([npY]) as number) - liningToPanelOffsetYFull));
    const secondLiningPosition = util_shape_builder.V(0, liningToPanelOffsetYFull, 0);
    const secondLiningThickness = Array.from<any>(((...lists: any[][]) => Array.from({ length: Math.min(...lists.map((list) => list.length)) }, (_, i) => lists.map((list) => list[i])))(Array.from<any>(liningThickness), Array.from<any>(xOffsets))).map(([th, xOffset]: any) => (Math.min(th, xOffset)));
    const secondLiningItems = createIfcWindowFrameSimple(builder, secondLiningSize, secondLiningThickness, { position: secondLiningPosition });
    liningItems.push(...(secondLiningItems as any));
  }
  const mainLiningItems = createIfcWindowFrameSimple(builder, mainLiningSize, liningThickness);
  liningItems.push(...(mainLiningItems as any));
  const framePosition = util_shape_builder.V(xOffsets[0], liningToPanelOffsetYFull, xOffsets[3]);
  const frameExtrudedItems = createIfcWindowFrameSimple(builder, frameSize, frameThickness, { position: framePosition });
  const glassPosition = np.add(framePosition, util_shape_builder.V(0, (((frameSize.get([npY]) as number) / 2) - (glassThickness / 2)), 0));
  const glassRect = builder.deepCopy(frameExtrudedItems[0].SweptArea.InnerCurves[0]);
  const glass = builder.extrude(glassRect, { magnitude: glassThickness, position: glassPosition, ...{ ...tupleKeys.keywords(builder.extrudeKwargs("Y"), []) } });
  const outputItems = [liningItems, frameExtrudedItems, [glass]];
  builder.translate(Array.from<any>(outputItems).flatMap((v: any) => [...v]), position);
  return ({ "Lining": liningItems, "Framing": frameExtrudedItems, "Glazing": [glass] });
}

export class WindowLiningProperties {
  [key: string]: any;
  LiningDepth: number | null;
  LiningThickness: number | null;
  LiningOffset: number | null;
  LiningToPanelOffsetX: number | null;
  LiningToPanelOffsetY: number | null;
  MullionThickness: number | null;
  FirstMullionOffset: number | null;
  SecondMullionOffset: number | null;
  TransomThickness: number | null;
  FirstTransomOffset: number | null;
  SecondTransomOffset: number | null;
  ShapeAspectStyle: null;

  constructor(options: { LiningDepth?: number | null; LiningThickness?: number | null; LiningOffset?: number | null; LiningToPanelOffsetX?: number | null; LiningToPanelOffsetY?: number | null; MullionThickness?: number | null; FirstMullionOffset?: number | null; SecondMullionOffset?: number | null; TransomThickness?: number | null; FirstTransomOffset?: number | null; SecondTransomOffset?: number | null; ShapeAspectStyle?: null; } = {}) {
    this.LiningDepth = "LiningDepth" in options ? options.LiningDepth! : null;
    this.LiningThickness = "LiningThickness" in options ? options.LiningThickness! : null;
    this.LiningOffset = "LiningOffset" in options ? options.LiningOffset! : null;
    this.LiningToPanelOffsetX = "LiningToPanelOffsetX" in options ? options.LiningToPanelOffsetX! : null;
    this.LiningToPanelOffsetY = "LiningToPanelOffsetY" in options ? options.LiningToPanelOffsetY! : null;
    this.MullionThickness = "MullionThickness" in options ? options.MullionThickness! : null;
    this.FirstMullionOffset = "FirstMullionOffset" in options ? options.FirstMullionOffset! : null;
    this.SecondMullionOffset = "SecondMullionOffset" in options ? options.SecondMullionOffset! : null;
    this.TransomThickness = "TransomThickness" in options ? options.TransomThickness! : null;
    this.FirstTransomOffset = "FirstTransomOffset" in options ? options.FirstTransomOffset! : null;
    this.SecondTransomOffset = "SecondTransomOffset" in options ? options.SecondTransomOffset! : null;
    this.ShapeAspectStyle = "ShapeAspectStyle" in options ? options.ShapeAspectStyle! : null;
  }

  /** Python `WindowLiningProperties(**kwargs)`. */
  static fromKwargs(kwargs: Record<string, any>): WindowLiningProperties {
    return new WindowLiningProperties({ ...("LiningDepth" in kwargs ? { LiningDepth: kwargs["LiningDepth"] } : {}), ...("LiningThickness" in kwargs ? { LiningThickness: kwargs["LiningThickness"] } : {}), ...("LiningOffset" in kwargs ? { LiningOffset: kwargs["LiningOffset"] } : {}), ...("LiningToPanelOffsetX" in kwargs ? { LiningToPanelOffsetX: kwargs["LiningToPanelOffsetX"] } : {}), ...("LiningToPanelOffsetY" in kwargs ? { LiningToPanelOffsetY: kwargs["LiningToPanelOffsetY"] } : {}), ...("MullionThickness" in kwargs ? { MullionThickness: kwargs["MullionThickness"] } : {}), ...("FirstMullionOffset" in kwargs ? { FirstMullionOffset: kwargs["FirstMullionOffset"] } : {}), ...("SecondMullionOffset" in kwargs ? { SecondMullionOffset: kwargs["SecondMullionOffset"] } : {}), ...("TransomThickness" in kwargs ? { TransomThickness: kwargs["TransomThickness"] } : {}), ...("FirstTransomOffset" in kwargs ? { FirstTransomOffset: kwargs["FirstTransomOffset"] } : {}), ...("SecondTransomOffset" in kwargs ? { SecondTransomOffset: kwargs["SecondTransomOffset"] } : {}), ...("ShapeAspectStyle" in kwargs ? { ShapeAspectStyle: kwargs["ShapeAspectStyle"] } : {}), });
  }
  
  
  
  
  
  
  
  
  
  
  
  
  initializeProperties(unitScale: number): void {
    let defaultValues: any;
    defaultValues = ({ "LiningDepth": util_unit.mmToM(50), "LiningThickness": util_unit.mmToM(50), "LiningOffset": util_unit.mmToM(50), "LiningToPanelOffsetX": util_unit.mmToM(25), "LiningToPanelOffsetY": util_unit.mmToM(25), "MullionThickness": util_unit.mmToM(50), "FirstMullionOffset": util_unit.mmToM(300), "SecondMullionOffset": util_unit.mmToM(450), "TransomThickness": util_unit.mmToM(50), "FirstTransomOffset": util_unit.mmToM(300), "SecondTransomOffset": util_unit.mmToM(600) });
    const siConversion = (1 / unitScale);
    for (const [attr, defaultValue] of Object.entries<any>(defaultValues)) {
      if ((this[attr] != null)) {
        continue;
      }
      (this[attr] = (defaultValue * siConversion));
    }
  }

}

export class WindowPanelProperties {
  [key: string]: any;
  FrameDepth: number | null;
  FrameThickness: number | null;
  PanelPosition: null;
  PanelOperation: null;
  ShapeAspectStyle: null;

  constructor(options: { FrameDepth?: number | null; FrameThickness?: number | null; PanelPosition?: null; PanelOperation?: null; ShapeAspectStyle?: null; } = {}) {
    this.FrameDepth = "FrameDepth" in options ? options.FrameDepth! : null;
    this.FrameThickness = "FrameThickness" in options ? options.FrameThickness! : null;
    this.PanelPosition = "PanelPosition" in options ? options.PanelPosition! : null;
    this.PanelOperation = "PanelOperation" in options ? options.PanelOperation! : null;
    this.ShapeAspectStyle = "ShapeAspectStyle" in options ? options.ShapeAspectStyle! : null;
  }

  /** Python `WindowPanelProperties(**kwargs)`. */
  static fromKwargs(kwargs: Record<string, any>): WindowPanelProperties {
    return new WindowPanelProperties({ ...("FrameDepth" in kwargs ? { FrameDepth: kwargs["FrameDepth"] } : {}), ...("FrameThickness" in kwargs ? { FrameThickness: kwargs["FrameThickness"] } : {}), ...("PanelPosition" in kwargs ? { PanelPosition: kwargs["PanelPosition"] } : {}), ...("PanelOperation" in kwargs ? { PanelOperation: kwargs["PanelOperation"] } : {}), ...("ShapeAspectStyle" in kwargs ? { ShapeAspectStyle: kwargs["ShapeAspectStyle"] } : {}), });
  }
  
  
  
  
  
  initializeProperties(unitScale: number): void {
    let defaultValues: any;
    defaultValues = ({ "FrameDepth": util_unit.mmToM(35), "FrameThickness": util_unit.mmToM(35) });
    const siConversion = (1 / unitScale);
    for (const [attr, defaultValue] of Object.entries<any>(defaultValues)) {
      if ((this[attr] != null)) {
        continue;
      }
      (this[attr] = (defaultValue * siConversion));
    }
  }

}

export function addWindowRepresentation(file: ifcopenshell.File, options: { context?: ifcopenshell.EntityInstance; overallHeight?: number | null; overallWidth?: number | null; partitionType?: string; liningProperties?: any; panelProperties?: Array<WindowPanelProperties | { [key: string]: any }> | null; partOfProduct?: ifcopenshell.EntityInstance | null; unitScale?: number | null; } = {}): ifcopenshell.EntityInstance {
  let { context, overallHeight = null, overallWidth = null, partitionType = "SINGLE_PANEL", liningProperties = null, panelProperties = null, partOfProduct = null, unitScale = null, } = options;
  let i: any;
  const usecase = new Usecase();
  usecase.file = file;
  unitScale = ((unitScale == null) ? util_unit.calculateUnitScale(file) : unitScale);
  if ((liningProperties == null)) {
    liningProperties = new WindowLiningProperties();
  } else if (!((liningProperties instanceof WindowLiningProperties))) {
    liningProperties = WindowLiningProperties.fromKwargs({ ...liningProperties });
  }
  liningProperties.initializeProperties(unitScale);
  liningProperties = structuredClone({ ...liningProperties });
  if ((panelProperties == null)) {
    panelProperties = [new WindowPanelProperties()];
  }
  for (i = 0; i < panelProperties.length; i++) {
    let properties = panelProperties[i];
    if (!((properties instanceof WindowPanelProperties))) {
      properties = WindowPanelProperties.fromKwargs({ ...properties });
    }
    properties.initializeProperties(unitScale);
    panelProperties[i] = structuredClone({ ...properties });
  }
  return usecase.execute(context, unitScale, overallHeight, overallWidth, DEFAULT_PANEL_SCHEMAS[partitionType], liningProperties, panelProperties, partOfProduct);
}

export class Usecase {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  file!: ifcopenshell.File;
  execute(context: ifcopenshell.EntityInstance, unitScale: number, overallHeight: number | null, overallWidth: number | null, panelSchema: Array<Array<number>>, liningProperties: { [key: string]: any }, panelProperties: Array<{ [key: string]: any }>, partOfProduct: ifcopenshell.EntityInstance | null): ifcopenshell.EntityInstance {
    let accumulatedHeight: any, accumulatedWidth: any, baseFrameClear: any, builtPanels: any, closedLining: any, columnI: any, curPanelItems: any, currentOffsetX: any, firstColumn: any, firstMullionOffset: any, firstTransomOffset: any, frameDepth: any, frameHorizontal: any, frameItems: any, framePosition: any, frameThickness: any, frameVertical: any, frameWidth: any, framingItems: any, glassThickness: any, glazingItems: any, hasMullion: any, items2d: any, lShapeCheck: any, lastColumn: any, leftToMullion: any, liningDepth: any, liningItems: any, liningOffset: any, liningShape: any, liningThickness: any, liningToPanelOffsetX: any, liningToPanelOffsetY: any, liningToPanelOffsetYFull: any, mullionThickness: any, npX: any, npY: any, npZ: any, panelHeight: any, panelI: any, panelWidth: any, representation2d: any, rightToMullion: any, secondMullionOffset: any, secondTransomOffset: any, topRow: any, transomThickness: any, uniqueCols: any, windowItems: any, windowLiningThickness: any, xOffset: any, xOffsets: any;
    this.unit_scale = unitScale;
    if ((overallHeight == null)) {
      overallHeight = this.convertSiToUnit(0.9);
    }
    if ((overallWidth == null)) {
      overallWidth = this.convertSiToUnit(0.6);
    }
    const builder = new util_shape_builder.ShapeBuilder(this.file);
    [npX, npY, npZ] = [0, 1, 2];
    if ((context.TargetView === "ELEVATION_VIEW")) {
      const rect = builder.rectangle({ size: util_shape_builder.V(overallWidth, 0, overallHeight) });
      const representationEvelevation = builder.getRepresentation(context, rect);
      return representationEvelevation;
    }
    accumulatedHeight = Array.from({ length: panelSchema[0].length }).flatMap(() => [0]);
    builtPanels = [];
    windowItems = [];
    liningItems = [];
    framingItems = [];
    glazingItems = [];
    liningThickness = liningProperties["LiningThickness"];
    liningDepth = liningProperties["LiningDepth"];
    liningOffset = liningProperties["LiningOffset"];
    liningToPanelOffsetX = liningProperties["LiningToPanelOffsetX"];
    liningToPanelOffsetY = liningProperties["LiningToPanelOffsetY"];
    mullionThickness = (liningProperties["MullionThickness"] / 2);
    firstMullionOffset = liningProperties["FirstMullionOffset"];
    secondMullionOffset = liningProperties["SecondMullionOffset"];
    transomThickness = (liningProperties["TransomThickness"] / 2);
    firstTransomOffset = liningProperties["FirstTransomOffset"];
    secondTransomOffset = liningProperties["SecondTransomOffset"];
    glassThickness = this.convertSiToUnit(0.01);
    panelSchema = Array.from<any>(Array.from<any>(panelSchema).reverse());
    const createIfcWindow2dRepresentation = (): ifcopenshell.EntityInstance => {
      let accumulatedWidth: any, builtPanels: any, curPanelItems: any, frameDepth: any, frameItems: any, frameThickness: any, items2d: any, lShapeCheck: any, liningShape: any, panelWidth: any, xOffset: any;
      items2d = [];
      const topRow = panelSchema.at(-1);
      const uniqueCols = new Set<any>(topRow).size;
      builtPanels = [];
      accumulatedWidth = 0;
      for (const [columnI, panelI] of Array.from<any>(topRow).entries()) {
        curPanelItems = [];
        const windowLiningThickness = Array.from({ length: 2 }).flatMap(() => [liningThickness]);
        const closedLining = Array.from({ length: 2 }).flatMap(() => [true]);
        if (builtPanels.includes(panelI)) {
          continue;
        }
        const hasMullion = (uniqueCols > 1);
        const firstColumn = (columnI === 0);
        const lastColumn = (columnI === (uniqueCols - 1));
        const leftToMullion = (hasMullion && !(lastColumn));
        const rightToMullion = (hasMullion && !(firstColumn));
        if (hasMullion) {
          if (firstColumn) {
            panelWidth = firstMullionOffset;
          } else if (lastColumn) {
            panelWidth = (overallWidth - accumulatedWidth);
          } else {
            panelWidth = (secondMullionOffset - accumulatedWidth);
          }
          if (!(firstColumn)) {
            windowLiningThickness[0] = mullionThickness;
            closedLining[0] = false;
          }
          if (!(lastColumn)) {
            windowLiningThickness[1] = mullionThickness;
            closedLining[1] = false;
          }
        } else {
          panelWidth = overallWidth;
        }
        frameDepth = panelProperties[panelI]["FrameDepth"];
        frameThickness = panelProperties[panelI]["FrameThickness"];
        const liningToPanelOffsetYFull = ((liningDepth - frameDepth) + liningToPanelOffsetY);
        const baseFrameClear = ((liningToPanelOffsetX + frameThickness) - liningThickness);
        const currentOffsetX = ((baseFrameClear - frameThickness) + mullionThickness);
        curPanelItems.push(builder.polyline([[windowLiningThickness[0], 0], [(panelWidth - windowLiningThickness[1]), 0]]));
        const getLiningShape = (liningThickness: number, options: { closed?: boolean; mirror?: boolean; xOffset?: number | null; } = {}): ifcopenshell.EntityInstance => {
          let { closed = true, mirror = false, xOffset = null, } = options;
          let liningShape: any;
          if ((xOffset == null)) {
            xOffset = liningToPanelOffsetX;
          }
          const lShapeCheck = windowLShapeCheck(liningToPanelOffsetYFull, liningDepth, [xOffset], [liningThickness]);
          if (lShapeCheck) {
            liningShape = builder.polyline([[0, liningDepth], [xOffset, liningDepth], [xOffset, liningToPanelOffsetYFull], [liningThickness, liningToPanelOffsetYFull], [liningThickness, 0], [0, 0]], { closed });
          } else {
            liningShape = builder.polyline([[0, liningDepth], [liningThickness, liningDepth], [liningThickness, 0], [0, 0]], { closed });
          }
          if (mirror) {
            builder.mirror(liningShape, { mirrorAxes: [1, 0], mirrorPoint: [(panelWidth / 2), 0] });
          }
          return liningShape;
        };

        curPanelItems.push(...([getLiningShape(windowLiningThickness[0], { closed: closedLining[0], xOffset: (rightToMullion ? currentOffsetX : null) }), getLiningShape(windowLiningThickness[1], { closed: closedLining[1], mirror: true, xOffset: (leftToMullion ? currentOffsetX : null) })] as any));
        frameItems = [];
        const framePosition = [(rightToMullion ? currentOffsetX : liningToPanelOffsetX), liningToPanelOffsetYFull];
        let frameWidth = panelWidth;
        frameWidth -= (leftToMullion ? currentOffsetX : liningToPanelOffsetX);
        frameWidth -= (rightToMullion ? currentOffsetX : liningToPanelOffsetX);
        const frameVertical = builder.rectangle({ size: [frameThickness, frameDepth] });
        frameItems.push(...([frameVertical, builder.mirror(frameVertical, { mirrorAxes: [1, 0], mirrorPoint: [(frameWidth / 2), 0], createCopy: true })] as any));
        const frameHorizontal = builder.polyline([[frameThickness, 0], [(frameWidth - frameThickness), 0]]);
        frameItems.push(...([frameHorizontal, builder.translate(frameHorizontal, [0, frameDepth], { createCopy: true })] as any));
        frameItems.push(builder.translate(frameHorizontal, [0, (frameDepth / 2)], { createCopy: true }));
        builder.translate(frameItems, framePosition);
        curPanelItems.push(...(frameItems as any));
        builder.translate(curPanelItems, [accumulatedWidth, 0]);
        accumulatedWidth += panelWidth;
        builtPanels.push(panelI);
        items2d.push(...(curPanelItems as any));
      }
      builder.translate(items2d, [0, liningOffset]);
      const representation2d = builder.getRepresentation(context, items2d);
      return representation2d;
    };

    if ((context.TargetView === "PLAN_VIEW")) {
      return createIfcWindow2dRepresentation();
    }
    const uniqueRowsInCol = Array.from({length: panelSchema[0].length}, (_, i) => i).map((columnI: any) => (new Set<any>(Array.from<any>(panelSchema).map((row: any) => (row[columnI]))).size));
    for (const [rowI, panelRow] of Array.from<any>(panelSchema).entries()) {
      accumulatedWidth = 0;
      uniqueCols = new Set<any>(panelRow).size;
      for ([columnI, panelI] of Array.from<any>(panelRow).entries()) {
        hasMullion = (uniqueCols > 1);
        firstColumn = (columnI === 0);
        lastColumn = (columnI === (uniqueCols - 1));
        leftToMullion = (hasMullion && !(lastColumn));
        rightToMullion = (hasMullion && !(firstColumn));
        const hasTransom = (uniqueRowsInCol[columnI] > 1);
        const firstRow = (rowI === 0);
        const lastRow = (rowI === (uniqueRowsInCol[columnI] - 1));
        const topToTransom = (hasTransom && !(firstRow));
        const bottomToTransom = (hasTransom && !(lastRow));
        if (hasMullion) {
          if (firstColumn) {
            panelWidth = firstMullionOffset;
          } else if (lastColumn) {
            panelWidth = (overallWidth - accumulatedWidth);
          } else {
            panelWidth = (secondMullionOffset - accumulatedWidth);
          }
        } else {
          panelWidth = overallWidth;
        }
        if (hasTransom) {
          if (firstRow) {
            panelHeight = firstTransomOffset;
          } else if (lastRow) {
            panelHeight = (overallHeight - accumulatedHeight[columnI]);
          } else {
            panelHeight = (secondTransomOffset - accumulatedHeight[columnI]);
          }
        } else {
          panelHeight = overallHeight;
        }
        if (builtPanels.includes(panelI)) {
          accumulatedHeight[columnI] += panelHeight;
          accumulatedWidth += panelWidth;
          continue;
        }
        const curPanel = panelProperties[panelI];
        frameDepth = curPanel["FrameDepth"];
        frameThickness = curPanel["FrameThickness"];
        liningToPanelOffsetYFull = ((liningDepth - frameDepth) + liningToPanelOffsetY);
        windowLiningThickness = [(rightToMullion ? mullionThickness : liningThickness), (bottomToTransom ? transomThickness : liningThickness), (leftToMullion ? mullionThickness : liningThickness), (topToTransom ? transomThickness : liningThickness)];
        baseFrameClear = ((liningToPanelOffsetX + frameThickness) - liningThickness);
        currentOffsetX = ((baseFrameClear - frameThickness) + mullionThickness);
        const currentOffsetZ = ((baseFrameClear - frameThickness) + transomThickness);
        xOffsets = [(rightToMullion ? currentOffsetX : liningToPanelOffsetX), (bottomToTransom ? currentOffsetZ : liningToPanelOffsetX), (leftToMullion ? currentOffsetX : liningToPanelOffsetX), (topToTransom ? currentOffsetZ : liningToPanelOffsetX)];
        const windowLiningSize = util_shape_builder.V(panelWidth, liningDepth, panelHeight);
        const frameSize = windowLiningSize.copy();
        frameSize.set([npY], frameDepth);
        frameSize.set([npX], (frameSize.get([npX]) as number) - (xOffsets[0] + xOffsets[2]));
        frameSize.set([npZ], (frameSize.get([npZ]) as number) - (xOffsets[1] + xOffsets[3]));
        const windowPanelPosition = util_shape_builder.V(accumulatedWidth, 0, accumulatedHeight[columnI]);
        const currentWindowItems = createIfcWindow(builder, windowLiningSize, windowLiningThickness, liningToPanelOffsetX, liningToPanelOffsetYFull, frameSize, frameThickness, glassThickness, windowPanelPosition, { xOffsets });
        builtPanels.push(panelI);
        windowItems.push(...(Array.from<any>(Object.values<any>(currentWindowItems)).flatMap((v: any) => [...v]) as any));
        liningItems.push(...(currentWindowItems["Lining"] as any));
        framingItems.push(...(currentWindowItems["Framing"] as any));
        glazingItems.push(...(currentWindowItems["Glazing"] as any));
        accumulatedHeight[columnI] += panelHeight;
        accumulatedWidth += panelWidth;
      }
    }
    builder.translate(windowItems, [0, liningOffset, 0]);
    const representation = builder.getRepresentation(context, windowItems);
    if (partOfProduct) {
      api_geometry_add_shape_aspect.addShapeAspect(this.file, "Lining", liningItems, representation, partOfProduct);
      api_geometry_add_shape_aspect.addShapeAspect(this.file, "Framing", framingItems, representation, partOfProduct);
      api_geometry_add_shape_aspect.addShapeAspect(this.file, "Glazing", glazingItems, representation, partOfProduct);
    }
    return representation;
  }

  
  
  convertSiToUnit(value: number | np.NDArray): any {
    const siConversion = (1 / this.unit_scale);
    return ((a: any, b: any): any => typeof a === "number" && typeof b === "number" ? a * b : np.multiply(np.asarray(a), b))(value, siConversion);
  }

}
