// Transpiled from src/ifcopenshell-python/ifcopenshell/api/style/assign_item_style.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

export function assignItemStyle(file: ifcopenshell.File, item: ifcopenshell.EntityInstance, style: ifcopenshell.EntityInstance | null, options: { shouldUsePresentationStyleAssignment?: boolean; } = {}): ifcopenshell.EntityInstance | null {
  let { shouldUsePresentationStyleAssignment = false, } = options;
  let styledItem: any;
  if (!((styledItem = ((r: IteratorResult<any>) => (r.done ? null : r.value))(item.StyledByItem[Symbol.iterator]().next())))) {
    if ((style == null)) {
      return null;
    }
    if (((file.schema() === "IFC2X3") || shouldUsePresentationStyleAssignment)) {
      style = file.create("IfcPresentationStyleAssignment", [[style]]);
    }
    return file.create("IfcStyledItem", [item, [style]]);
  }
  const styledItemStyles = styledItem.Styles;
  if ((style && ((a: readonly any[] | null, b: readonly any[] | null) => a != null && b != null && a.length === b.length && a.every((v, i) => v === b[i]))(styledItemStyles, [style]))) {
    return styledItem;
  }
  if ((file.schema() === "IFC4X3")) {
    if ((style == null)) {
      file.remove(styledItem);
      return null;
    }
    styledItem.Styles = [style];
    return styledItem;
  }
  let assignment = null;
  for (const style_ of styledItemStyles) {
    if (!(style_.isA("IfcPresentationStyleAssignment"))) {
      continue;
    }
    if (((style == null) || assignment)) {
      file.remove(style_);
    } else {
      assignment = style_;
      if (!((a: readonly any[] | null, b: readonly any[] | null) => a != null && b != null && a.length === b.length && a.every((v, i) => v === b[i]))(assignment.Styles, [style])) {
        assignment.Styles = [style];
      }
    }
  }
  if ((style == null)) {
    file.remove(styledItem);
    return null;
  }
  if (assignment) {
    if (((a: readonly any[] | null, b: readonly any[] | null) => a != null && b != null && a.length === b.length && a.every((v, i) => v === b[i]))(styledItemStyles, [assignment])) {
      return styledItem;
    }
    styledItem.Styles = [assignment];
    return styledItem;
  }
  styledItem.Styles = [style];
  return styledItem;
}
