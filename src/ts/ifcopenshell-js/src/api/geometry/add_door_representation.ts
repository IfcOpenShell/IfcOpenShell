// Transpiled from src/ifcopenshell-python/ifcopenshell/api/geometry/add_door_representation.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_geometry_add_shape_aspect from "../../api/geometry/add_shape_aspect.js";
import * as api_geometry_add_window_representation from "../../api/geometry/add_window_representation.js";
import * as tupleKeys from "../../helpers/collections.js";
import * as np from "numpy-ts";
import * as util_shape_builder from "../../util/shape_builder.js";
import * as util_unit from "../../util/unit.js";

export type DOOR_TYPE = "SINGLE_SWING_LEFT" | "SINGLE_SWING_RIGHT" | "DOUBLE_SWING_RIGHT" | "DOUBLE_SWING_LEFT" | "DOUBLE_DOOR_SINGLE_SWING" | "DOUBLE_DOOR_DOUBLE_SWING" | "SLIDING_TO_LEFT" | "SLIDING_TO_RIGHT" | "DOUBLE_DOOR_SLIDING";

export const SUPPORTED_DOOR_TYPES: any = ["SINGLE_SWING_LEFT", "SINGLE_SWING_RIGHT", "DOUBLE_SWING_RIGHT", "DOUBLE_SWING_LEFT", "DOUBLE_DOOR_SINGLE_SWING", "DOUBLE_DOOR_DOUBLE_SWING", "SLIDING_TO_LEFT", "SLIDING_TO_RIGHT", "DOUBLE_DOOR_SLIDING"];

export function createIfcDoorLining(builder: util_shape_builder.ShapeBuilder, size: np.NDArray, thickness: any, options: { position?: any; } = {}): ifcopenshell.EntityInstance {
  let { position = null, } = options;
  let npX: any, npY: any, npZ: any, points: any, thSide: any, thUp: any;
  [npX, npY, npZ] = [0, 1, 2];
  const npXZ = [0, 2];
  if (!((Array.isArray(thickness)))) {
    thickness = [thickness, thickness];
  }
  [thSide, thUp] = thickness;
  points = util_shape_builder.V([[0.0, 0.0, 0.0], [0.0, 0.0, (size.get([npZ]) as number)], [(size.get([npX]) as number), 0.0, (size.get([npZ]) as number)], [(size.get([npX]) as number), 0.0, 0.0], [((size.get([npX]) as number) - thSide), 0.0, 0.0], [((size.get([npX]) as number) - thSide), 0.0, ((size.get([npZ]) as number) - thUp)], [thSide, 0.0, ((size.get([npZ]) as number) - thUp)], [thSide, 0.0, 0.0]]);
  points = points.slice(":", npXZ);
  let doorLining = builder.polyline(points, { closed: true });
  doorLining = builder.extrude(doorLining, { magnitude: (size.get([npY]) as number), ...{ ...tupleKeys.keywords(builder.extrudeKwargs("Y"), []) } });
  if ((position == null)) {
    position = (np.zeros([3]) as np.NDArray);
  }
  builder.translate(doorLining, position);
  return doorLining;
}

export function createIfcBox(builder: util_shape_builder.ShapeBuilder, size: np.NDArray, options: { position?: any; } = {}): ifcopenshell.EntityInstance {
  let { position = null, } = options;
  let npXY: any, npZ: any;
  [npZ, npXY] = [2, `:${2}`];
  const rect = builder.rectangle({ size: size.slice(npXY) });
  if ((position == null)) {
    position = (np.zeros([3]) as np.NDArray);
  }
  const box = builder.extrude(rect, { magnitude: (size.get([npZ]) as number), position, extrusionVector: [0, 0, 1] });
  return box;
}

export class DoorLiningProperties {
  [key: string]: any;
  LiningDepth: number | null;
  LiningThickness: number | null;
  LiningOffset: number | null;
  LiningToPanelOffsetX: number | null;
  LiningToPanelOffsetY: number | null;
  TransomThickness: number | null;
  TransomOffset: number | null;
  ShapeAspectStyle: null;
  CasingDepth: number | null;
  CasingThickness: number | null;
  ThresholdDepth: number | null;
  ThresholdThickness: number | null;
  ThresholdOffset: number | null;

  constructor(options: { LiningDepth?: number | null; LiningThickness?: number | null; LiningOffset?: number | null; LiningToPanelOffsetX?: number | null; LiningToPanelOffsetY?: number | null; TransomThickness?: number | null; TransomOffset?: number | null; ShapeAspectStyle?: null; CasingDepth?: number | null; CasingThickness?: number | null; ThresholdDepth?: number | null; ThresholdThickness?: number | null; ThresholdOffset?: number | null; } = {}) {
    this.LiningDepth = "LiningDepth" in options ? options.LiningDepth! : null;
    this.LiningThickness = "LiningThickness" in options ? options.LiningThickness! : null;
    this.LiningOffset = "LiningOffset" in options ? options.LiningOffset! : null;
    this.LiningToPanelOffsetX = "LiningToPanelOffsetX" in options ? options.LiningToPanelOffsetX! : null;
    this.LiningToPanelOffsetY = "LiningToPanelOffsetY" in options ? options.LiningToPanelOffsetY! : null;
    this.TransomThickness = "TransomThickness" in options ? options.TransomThickness! : null;
    this.TransomOffset = "TransomOffset" in options ? options.TransomOffset! : null;
    this.ShapeAspectStyle = "ShapeAspectStyle" in options ? options.ShapeAspectStyle! : null;
    this.CasingDepth = "CasingDepth" in options ? options.CasingDepth! : null;
    this.CasingThickness = "CasingThickness" in options ? options.CasingThickness! : null;
    this.ThresholdDepth = "ThresholdDepth" in options ? options.ThresholdDepth! : null;
    this.ThresholdThickness = "ThresholdThickness" in options ? options.ThresholdThickness! : null;
    this.ThresholdOffset = "ThresholdOffset" in options ? options.ThresholdOffset! : null;
  }

  /** Python `DoorLiningProperties(**kwargs)`. */
  static fromKwargs(kwargs: Record<string, any>): DoorLiningProperties {
    return new DoorLiningProperties({ ...("LiningDepth" in kwargs ? { LiningDepth: kwargs["LiningDepth"] } : {}), ...("LiningThickness" in kwargs ? { LiningThickness: kwargs["LiningThickness"] } : {}), ...("LiningOffset" in kwargs ? { LiningOffset: kwargs["LiningOffset"] } : {}), ...("LiningToPanelOffsetX" in kwargs ? { LiningToPanelOffsetX: kwargs["LiningToPanelOffsetX"] } : {}), ...("LiningToPanelOffsetY" in kwargs ? { LiningToPanelOffsetY: kwargs["LiningToPanelOffsetY"] } : {}), ...("TransomThickness" in kwargs ? { TransomThickness: kwargs["TransomThickness"] } : {}), ...("TransomOffset" in kwargs ? { TransomOffset: kwargs["TransomOffset"] } : {}), ...("ShapeAspectStyle" in kwargs ? { ShapeAspectStyle: kwargs["ShapeAspectStyle"] } : {}), ...("CasingDepth" in kwargs ? { CasingDepth: kwargs["CasingDepth"] } : {}), ...("CasingThickness" in kwargs ? { CasingThickness: kwargs["CasingThickness"] } : {}), ...("ThresholdDepth" in kwargs ? { ThresholdDepth: kwargs["ThresholdDepth"] } : {}), ...("ThresholdThickness" in kwargs ? { ThresholdThickness: kwargs["ThresholdThickness"] } : {}), ...("ThresholdOffset" in kwargs ? { ThresholdOffset: kwargs["ThresholdOffset"] } : {}), });
  }
  
  
  
  
  
  
  
  
  
  
  
  
  
  initializeProperties(unitScale: number): void {
    let defaultValues: any;
    defaultValues = ({ "LiningDepth": util_unit.mmToM(50), "LiningThickness": util_unit.mmToM(50), "LiningOffset": 0.0, "LiningToPanelOffsetX": util_unit.mmToM(25), "LiningToPanelOffsetY": util_unit.mmToM(25), "TransomThickness": 0.0, "TransomOffset": util_unit.mmToM(1525), "CasingDepth": util_unit.mmToM(5), "CasingThickness": util_unit.mmToM(75), "ThresholdDepth": util_unit.mmToM(100), "ThresholdThickness": util_unit.mmToM(25), "ThresholdOffset": 0.0 });
    const siConversion = (1 / unitScale);
    for (const [attr, defaultValue] of Object.entries<any>(defaultValues)) {
      if ((this[attr] != null)) {
        continue;
      }
      (this[attr] = (defaultValue * siConversion));
    }
  }

}

export class DoorPanelProperties {
  [key: string]: any;
  PanelDepth: number | null;
  PanelWidth: number;
  FrameDepth: number | null;
  FrameThickness: number | null;
  PanelPosition: null;
  PanelOperation: null;
  ShapeAspectStyle: null;

  constructor(options: { PanelDepth?: number | null; PanelWidth?: number; FrameDepth?: number | null; FrameThickness?: number | null; PanelPosition?: null; PanelOperation?: null; ShapeAspectStyle?: null; } = {}) {
    this.PanelDepth = "PanelDepth" in options ? options.PanelDepth! : null;
    this.PanelWidth = "PanelWidth" in options ? options.PanelWidth! : 1.0;
    this.FrameDepth = "FrameDepth" in options ? options.FrameDepth! : null;
    this.FrameThickness = "FrameThickness" in options ? options.FrameThickness! : null;
    this.PanelPosition = "PanelPosition" in options ? options.PanelPosition! : null;
    this.PanelOperation = "PanelOperation" in options ? options.PanelOperation! : null;
    this.ShapeAspectStyle = "ShapeAspectStyle" in options ? options.ShapeAspectStyle! : null;
  }

  /** Python `DoorPanelProperties(**kwargs)`. */
  static fromKwargs(kwargs: Record<string, any>): DoorPanelProperties {
    return new DoorPanelProperties({ ...("PanelDepth" in kwargs ? { PanelDepth: kwargs["PanelDepth"] } : {}), ...("PanelWidth" in kwargs ? { PanelWidth: kwargs["PanelWidth"] } : {}), ...("FrameDepth" in kwargs ? { FrameDepth: kwargs["FrameDepth"] } : {}), ...("FrameThickness" in kwargs ? { FrameThickness: kwargs["FrameThickness"] } : {}), ...("PanelPosition" in kwargs ? { PanelPosition: kwargs["PanelPosition"] } : {}), ...("PanelOperation" in kwargs ? { PanelOperation: kwargs["PanelOperation"] } : {}), ...("ShapeAspectStyle" in kwargs ? { ShapeAspectStyle: kwargs["ShapeAspectStyle"] } : {}), });
  }
  
  
  
  
  
  
  
  initializeProperties(unitScale: number): void {
    let defaultValues: any;
    defaultValues = ({ "PanelDepth": util_unit.mmToM(35), "FrameDepth": util_unit.mmToM(35), "FrameThickness": util_unit.mmToM(35) });
    const siConversion = (1 / unitScale);
    for (const [attr, defaultValue] of Object.entries<any>(defaultValues)) {
      if ((this[attr] != null)) {
        continue;
      }
      (this[attr] = (defaultValue * siConversion));
    }
  }

}

export function addDoorRepresentation(file: ifcopenshell.File, options: { context?: ifcopenshell.EntityInstance; overallHeight?: number | null; overallWidth?: number | null; operationType?: string; liningProperties?: any; panelProperties?: any; partOfProduct?: ifcopenshell.EntityInstance | null; unitScale?: number | null; } = {}): ifcopenshell.EntityInstance | null {
  let { context, overallHeight = null, overallWidth = null, operationType = "SINGLE_SWING_LEFT", liningProperties = null, panelProperties = null, partOfProduct = null, unitScale = null, } = options;
  const usecase = new Usecase();
  usecase.file = file;
  unitScale = ((unitScale == null) ? util_unit.calculateUnitScale(file) : unitScale);
  if ((liningProperties == null)) {
    liningProperties = new DoorLiningProperties();
  } else if (!((liningProperties instanceof DoorLiningProperties))) {
    liningProperties = DoorLiningProperties.fromKwargs({ ...liningProperties });
  }
  liningProperties.initializeProperties(unitScale);
  liningProperties = structuredClone({ ...liningProperties });
  if ((panelProperties == null)) {
    panelProperties = new DoorPanelProperties();
  } else if (!((panelProperties instanceof DoorPanelProperties))) {
    panelProperties = DoorPanelProperties.fromKwargs({ ...panelProperties });
  }
  panelProperties.initializeProperties(unitScale);
  panelProperties = structuredClone({ ...panelProperties });
  return usecase.execute(context, unitScale, overallHeight, overallWidth, operationType, liningProperties, panelProperties, partOfProduct);
}

export class Usecase {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  file!: ifcopenshell.File;
  execute(context: ifcopenshell.EntityInstance, unitScale: number, overallHeight: number | null, overallWidth: number | null, operationType: string, liningProperties: { [key: string]: any }, panelProperties: { [key: string]: any }, partOfProduct: ifcopenshell.EntityInstance | null): ifcopenshell.EntityInstance | null {
    let arrowSymbol: any, casingDepth: any, casingItems: any, casingThickness: any, door: any, doorHandle: any, doorHandleMirrored: any, doorItems: any, doorSwingType: any, frameDepth: any, frameItems: any, frameThickness: any, glassItems: any, handlePoints: any, handlePolyline: any, handlePosition: any, items2d: any, lining: any, liningDepth: any, liningHeight: any, liningItems: any, liningOffset: any, liningThicknessDefault: any, liningToPanelOffsetX: any, liningToPanelOffsetYFull: any, mirrorPoint: any, npX: any, npY: any, npZ: any, panelDepth: any, panelHeight: any, panelPosition: any, panelSize: any, panelWidth: any, representation2d: any, secondSwingLine: any, semicircle: any, thresholdDepth: any, thresholdItems: any, thresholdOffset: any, thresholdThickness: any, transfomOffset: any, transomThickness: any, trimPointsMask: any, windowLiningItems: any;
    this.unit_scale = unitScale;
    if ((overallHeight == null)) {
      overallHeight = this.convertSiToUnit(2.0);
    }
    if ((overallWidth == null)) {
      overallWidth = this.convertSiToUnit(0.9);
    }
    const builder = new util_shape_builder.ShapeBuilder(this.file);
    [npX, npY, npZ] = [0, 1, 2];
    const npXY = `:${2}`;
    const npYX = [1, 0];
    const doubleSwingDoor = operationType.includes("DOUBLE_SWING");
    const doubleDoor = operationType.includes("DOUBLE_DOOR");
    const slidingDoor = operationType.includes("SLIDING");
    if ((context.TargetView === "ELEVATION_VIEW")) {
      const rect = builder.rectangle({ size: [overallWidth, 0, overallHeight] });
      const representationEvelevation = builder.getRepresentation(context, rect);
      return representationEvelevation;
    }
    liningDepth = liningProperties["LiningDepth"];
    liningThicknessDefault = liningProperties["LiningThickness"];
    liningOffset = liningProperties["LiningOffset"];
    liningToPanelOffsetX = (!(slidingDoor) ? liningProperties["LiningToPanelOffsetX"] : liningThicknessDefault);
    panelDepth = panelProperties["PanelDepth"];
    liningToPanelOffsetYFull = (!(slidingDoor) ? liningProperties["LiningToPanelOffsetY"] : (-panelDepth));
    transomThickness = (liningProperties["TransomThickness"] / 2);
    transfomOffset = liningProperties["TransomOffset"];
    if ((transomThickness === 0)) {
      transfomOffset = 0;
    }
    const windowLiningHeight = ((overallHeight - transfomOffset) - transomThickness);
    let sideLiningThickness = liningThicknessDefault;
    const panelLiningOverlapX = (!(slidingDoor) ? Math.max((liningThicknessDefault - liningToPanelOffsetX), 0) : 0);
    let topLiningThickness = (transomThickness || liningThicknessDefault);
    const panelTopLiningOverlapX = (!(slidingDoor) ? Math.max((topLiningThickness - liningToPanelOffsetX), 0) : 0);
    const doorOpeningWidth = (overallWidth - (liningToPanelOffsetX * 2));
    if (doubleSwingDoor) {
      sideLiningThickness = (sideLiningThickness - panelLiningOverlapX);
      topLiningThickness = (topLiningThickness - panelTopLiningOverlapX);
    }
    thresholdThickness = liningProperties["ThresholdThickness"];
    thresholdDepth = liningProperties["ThresholdDepth"];
    thresholdOffset = liningProperties["ThresholdOffset"];
    const thresholdWidth = (overallWidth - (sideLiningThickness * 2));
    casingThickness = liningProperties["CasingThickness"];
    casingDepth = liningProperties["CasingDepth"];
    panelWidth = (doorOpeningWidth * panelProperties["PanelWidth"]);
    frameDepth = panelProperties["FrameDepth"];
    frameThickness = panelProperties["FrameThickness"];
    const frameHeight = (windowLiningHeight - (liningToPanelOffsetX * 2));
    const glassThickness = this.convertSiToUnit(0.01);
    const handleSize = this.convertSiToUnit(np.multiply(util_shape_builder.V(120, 40, 20), 0.001));
    const handleOffset = this.convertSiToUnit(np.multiply(util_shape_builder.V(60, 0, 1000), 0.001));
    const handleCenterOffset = np.divide(util_shape_builder.V(((handleSize.get([npY]) as number) / 2), 0, (handleSize.get([npZ]) as number)), 2);
    const sliderArrowSymbolSize = this.convertSiToUnit((30 * 0.001));
    if (transfomOffset) {
      panelHeight = (((transfomOffset + transomThickness) - liningToPanelOffsetX) - thresholdThickness);
      liningHeight = (transfomOffset + transomThickness);
    } else {
      panelHeight = ((overallHeight - liningToPanelOffsetX) - thresholdThickness);
      liningHeight = overallHeight;
    }
    const liningSize = util_shape_builder.V(overallWidth, liningDepth, liningHeight);
    const liningThickness = [sideLiningThickness, topLiningThickness];
    const lShapeCheck = (liningThickness: Array<number>): boolean => {
      return ((liningToPanelOffsetYFull < liningDepth) && Array.from<any>(liningThickness).map((th: any) => ((liningToPanelOffsetX < th))).some(Boolean));
    };

    if ((context.TargetView === "PLAN_VIEW")) {
      items2d = [];
      panelSize = util_shape_builder.V(panelWidth, panelDepth);
      if (!(slidingDoor)) {
        panelPosition = util_shape_builder.V(liningToPanelOffsetX, liningDepth);
      } else {
        panelPosition = util_shape_builder.V(liningToPanelOffsetX, (-(panelSize.get([npY]) as number)));
      }
      if ((context.ContextIdentifier === "Annotation")) {
        if (!(slidingDoor)) {
          return null;
        }
        arrowSymbol = [];
        const arrowOffset = (sliderArrowSymbolSize / Math.cos(((v: number) => v * Math.PI / 180)(15)));
        arrowSymbol.push(builder.polyline([[(0.35 * (panelSize.get([npX]) as number)), 0], [(0.65 * (panelSize.get([npX]) as number)), 0]]));
        arrowSymbol.push(builder.polyline([[sliderArrowSymbolSize, arrowOffset], [0, 0], [sliderArrowSymbolSize, (-arrowOffset)]], { positionOffset: [(0.35 * (panelSize.get([npX]) as number)), 0] }));
        builder.translate(arrowSymbol, np.add(panelPosition, np.asarray([0, ((-arrowOffset) * 1.5)])));
        items2d.push(...(arrowSymbol as any));
        representation2d = builder.getRepresentation(context, items2d, { representationType: "Curve2D" });
        return representation2d;
      }
      doorItems = [];
      if (lShapeCheck([sideLiningThickness])) {
        const liningPoints = [[0, 0], [0, liningDepth], [liningToPanelOffsetX, liningDepth], [liningToPanelOffsetX, liningToPanelOffsetYFull], [liningThicknessDefault, liningToPanelOffsetYFull], [liningThicknessDefault, 0]];
        lining = builder.polyline(liningPoints, { closed: true });
      } else {
        lining = builder.rectangle({ size: [sideLiningThickness, liningDepth] });
      }
      items2d.push(lining);
      items2d.push(builder.mirror(lining, { mirrorAxes: util_shape_builder.V(1, 0), mirrorPoint: util_shape_builder.V((overallWidth / 2), 0), createCopy: true }));
      const createIfcDoorPanel2d = (panelSize: np.NDArray, panelPosition: np.NDArray, doorSwingType: string, options: { sliding?: boolean; } = {}): Array<ifcopenshell.EntityInstance> => {
        let { sliding = false, } = options;
        let doorItems: any, trimPointsMask: any;
        if (sliding) {
          return createIfcDoorSlidingPanel2d(panelSize, panelPosition, doorSwingType);
        }
        doorItems = [];
        panelSize = panelSize.iindex(np.asarray(npYX));
        if (doubleSwingDoor) {
          trimPointsMask = [3, 1];
          const secondSwingLine = builder.polyline([[0, 0], [0, (-(panelSize.get([npY]) as number))], [(panelSize.get([npX]) as number), (-(panelSize.get([npY]) as number))]]);
          doorItems.push(secondSwingLine);
        } else {
          trimPointsMask = [0, 1];
        }
        const semicircle = builder.createEllipseCurve(((panelSize.get([npY]) as number) - (panelSize.get([npX]) as number)), (panelSize.get([npY]) as number), { position: [(panelSize.get([npX]) as number), 0], trimPointsMask });
        doorItems.push(semicircle);
        const door = builder.rectangle({ size: panelSize });
        doorItems.push(door);
        builder.translate(doorItems, panelPosition);
        if ((doorSwingType === "RIGHT")) {
          const mirrorPoint = np.add(panelPosition, np.asarray([((panelSize.get([npY]) as number) / 2), 0]));
          builder.mirror(doorItems, { mirrorAxes: [1, 0], mirrorPoint });
        }
        return doorItems;
      };

      const createIfcDoorSlidingPanel2d = (panelSize: np.NDArray, panelPosition: np.NDArray, doorSwingType: string): Array<ifcopenshell.EntityInstance> => {
        const door = builder.rectangle({ size: panelSize, position: np.subtract(panelPosition, np.asarray([((panelSize.get([npX]) as number) * 0.5), 0])) });
        if ((doorSwingType === "RIGHT")) {
          const mirrorPoint = np.add(panelPosition, np.asarray([((panelSize.get([npX]) as number) / 2), 0]));
          builder.mirror(door, { mirrorAxes: [1, 0], mirrorPoint });
        }
        return [door];
      };

      doorItems = [];
      if (doubleDoor) {
        panelSize.set([npX], ((panelSize.get([npX]) as number) / 2));
        doorItems.push(...(createIfcDoorPanel2d(panelSize, panelPosition, "LEFT", { sliding: slidingDoor }) as any));
        mirrorPoint = np.add(panelPosition, util_shape_builder.V((doorOpeningWidth / 2), 0));
        doorItems.push(...(builder.mirror(doorItems, { mirrorAxes: [1, 0], mirrorPoint, createCopy: true }) as any));
      } else {
        doorSwingType = (operationType.endsWith("LEFT") ? "LEFT" : "RIGHT");
        doorItems.push(...(createIfcDoorPanel2d(panelSize, panelPosition, doorSwingType, { sliding: slidingDoor }) as any));
      }
      items2d.push(...(doorItems as any));
      builder.translate(items2d, [0, liningOffset]);
      representation2d = builder.getRepresentation(context, items2d);
      return representation2d;
    }
    liningItems = [];
    let mainLiningSize = liningSize;
    if (lShapeCheck(liningThickness)) {
      mainLiningSize = liningSize.copy();
      mainLiningSize.set([npY], liningToPanelOffsetYFull);
      const secondLiningSize = liningSize.copy();
      secondLiningSize.set([npY], ((liningSize.get([npY]) as number) - liningToPanelOffsetYFull));
      const secondLiningPosition = util_shape_builder.V(0, liningToPanelOffsetYFull, 0);
      const secondLiningThickness = liningThickness.map((th: any) => (Math.min(th, liningToPanelOffsetX)));
      const secondLining = createIfcDoorLining(builder, secondLiningSize, secondLiningThickness, { position: secondLiningPosition });
      liningItems.push(secondLining);
    }
    const mainLining = createIfcDoorLining(builder, mainLiningSize, liningThickness);
    liningItems.push(mainLining);
    if (!(thresholdThickness)) {
      thresholdItems = [];
    } else {
      const thresholdSize = util_shape_builder.V(thresholdWidth, thresholdDepth, thresholdThickness);
      const thresholdPosition = util_shape_builder.V(sideLiningThickness, thresholdOffset, 0);
      thresholdItems = [createIfcBox(builder, thresholdSize, { position: thresholdPosition })];
    }
    casingItems = [];
    if ((!(liningOffset) && casingThickness)) {
      const casingWallOverlap = Math.max((casingThickness - liningThicknessDefault), 0);
      const innerCasingThickness = [(casingThickness - panelLiningOverlapX), (casingThickness - panelTopLiningOverlapX)];
      const outerCasingThickness = (doubleSwingDoor ? [...innerCasingThickness] : casingThickness);
      const casingSize = util_shape_builder.V((overallWidth + (casingWallOverlap * 2)), casingDepth, (overallHeight + casingWallOverlap));
      const casingPosition = util_shape_builder.V((-casingWallOverlap), (-casingDepth), 0);
      const outerCasing = createIfcDoorLining(builder, casingSize, outerCasingThickness, { position: casingPosition });
      casingItems.push(outerCasing);
      const innerCasingPosition = util_shape_builder.V((-casingWallOverlap), liningDepth, 0);
      const innerCasing = createIfcDoorLining(builder, casingSize, innerCasingThickness, { position: innerCasingPosition });
      casingItems.push(innerCasing);
    }
    const createIfcDoorPanel = (panelSize: np.NDArray, panelPosition: np.NDArray, doorSwingType: string): Array<ifcopenshell.EntityInstance> => {
      let doorItems: any;
      doorItems = [];
      doorItems.push(createIfcBox(builder, panelSize, { position: panelPosition }));
      const handlePoints = [[0, 0], [0, (-(handleSize.get([npY]) as number))], [(handleSize.get([npX]) as number), (-(handleSize.get([npY]) as number))], [(handleSize.get([npX]) as number), ((-(handleSize.get([npY]) as number)) / 2)], [((handleSize.get([npY]) as number) / 2), ((-(handleSize.get([npY]) as number)) / 2)], [((handleSize.get([npY]) as number) / 2), 0]];
      const handlePolyline = builder.polyline(handlePoints, { closed: true });
      const handlePosition = np.subtract(np.add(panelPosition, handleOffset), handleCenterOffset);
      const doorHandle = builder.extrude(handlePolyline, { magnitude: (handleSize.get([npZ]) as number), position: handlePosition });
      doorItems.push(doorHandle);
      if ((doorSwingType === "LEFT")) {
        builder.mirror(doorHandle, { mirrorAxes: [1, 0], mirrorPoint: np.add(panelPosition.slice(npXY), np.asarray([((panelSize.get([npX]) as number) / 2), 0])) });
      }
      const doorHandleMirrored = builder.mirror(doorHandle, { mirrorAxes: [0, 1], mirrorPoint: np.add(handlePosition.slice(npXY), np.asarray([0, ((panelSize.get([npY]) as number) / 2)])), createCopy: true });
      doorItems.push(doorHandleMirrored);
      return doorItems;
    };

    doorItems = [];
    panelSize = util_shape_builder.V(panelWidth, panelDepth, panelHeight);
    panelPosition = util_shape_builder.V(liningToPanelOffsetX, liningToPanelOffsetYFull, thresholdThickness);
    if (doubleDoor) {
      const doubleDoorOffset = this.convertSiToUnit(0.001);
      panelSize.set([npX], (((panelSize.get([npX]) as number) / 2) - doubleDoorOffset));
      doorItems.push(...(createIfcDoorPanel(panelSize, panelPosition, "LEFT") as any));
      mirrorPoint = np.add(panelPosition, util_shape_builder.V((doorOpeningWidth / 2), 0, 0));
      doorItems.push(...(builder.mirror(doorItems, { mirrorAxes: [1, 0], mirrorPoint: mirrorPoint.slice(npXY), createCopy: true }) as any));
    } else {
      doorSwingType = (operationType.endsWith("LEFT") ? "LEFT" : "RIGHT");
      doorItems.push(...(createIfcDoorPanel(panelSize, panelPosition, doorSwingType) as any));
    }
    if (!(transomThickness)) {
      windowLiningItems = [];
      frameItems = [];
      glassItems = [];
    } else {
      const windowLiningThickness = [sideLiningThickness, liningThicknessDefault, sideLiningThickness, transomThickness];
      const windowLiningSize = util_shape_builder.V(overallWidth, liningDepth, windowLiningHeight);
      const windowPosition = util_shape_builder.V(0, 0, (overallHeight - windowLiningHeight));
      const frameSize = util_shape_builder.V(doorOpeningWidth, frameDepth, frameHeight);
      const currentWindowItems = api_geometry_add_window_representation.createIfcWindow(builder, windowLiningSize, windowLiningThickness, liningToPanelOffsetX, liningToPanelOffsetYFull, frameSize, frameThickness, glassThickness, windowPosition);
      windowLiningItems = currentWindowItems["Lining"];
      frameItems = currentWindowItems["Framing"];
      glassItems = currentWindowItems["Glazing"];
    }
    const liningOffsetItems = [...[...[...[...liningItems, ...doorItems], ...windowLiningItems], ...frameItems], ...glassItems];
    builder.translate(liningOffsetItems, [0, liningOffset, 0]);
    const outputItems = [...[...liningOffsetItems, ...thresholdItems], ...casingItems];
    const representation = builder.getRepresentation(context, outputItems);
    if (partOfProduct) {
      api_geometry_add_shape_aspect.addShapeAspect(this.file, "Lining", [...[...[...liningItems, ...windowLiningItems], ...thresholdItems], ...casingItems], representation, partOfProduct);
      api_geometry_add_shape_aspect.addShapeAspect(this.file, "Framing", [...doorItems, ...frameItems], representation, partOfProduct);
      if (glassItems.length > 0) {
        api_geometry_add_shape_aspect.addShapeAspect(this.file, "Glazing", glassItems, representation, partOfProduct);
      }
    }
    return representation;
  }

  
  
  convertSiToUnit(value: number | np.NDArray): any {
    const siConversion = (1 / this.unit_scale);
    return ((a: any, b: any): any => typeof a === "number" && typeof b === "number" ? a * b : np.multiply(np.asarray(a), b))(value, siConversion);
  }

}
