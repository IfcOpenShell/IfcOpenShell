// Transpiled from src/ifcopenshell-python/ifcopenshell/api/system/connect_port.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import * as api_owner_create_owner_history from "../../api/owner/create_owner_history.js";
import * as util_element from "../../util/element.js";

export function connectPort(file: ifcopenshell.File, port1: ifcopenshell.EntityInstance, port2: ifcopenshell.EntityInstance, options: { direction?: string; element?: ifcopenshell.EntityInstance | null; } = {}): void {
  let { direction = "NOTDEFINED", element = null, } = options;
  const usecase = new Usecase();
  usecase.file = file;
  { usecase.execute(port1, port2, direction, element); return; }
}

export class Usecase {
  // Python instances accept new attributes at any time.
  [key: string]: any;
  file!: ifcopenshell.File;
  execute(port1: ifcopenshell.EntityInstance, port2: ifcopenshell.EntityInstance, direction: string, element: ifcopenshell.EntityInstance | null): void {
    if ((port1 === port2)) {
      return null;
    }
    this.purgeExistingConnectionsToOtherPorts(port1, port2);
    if ((direction === "SOURCE")) {
      port1.FlowDirection = "SOURCE";
      port2.FlowDirection = "SINK";
    } else if ((direction === "SINK")) {
      port1.FlowDirection = "SINK";
      port2.FlowDirection = "SOURCE";
    } else {
      port1.FlowDirection = direction;
      port2.FlowDirection = direction;
    }
    if (["SOURCE", "SOURCEANDSINK", "NOTDEFINED"].includes(direction as any)) {
      this.setConnectedTo(port1, port2);
    } else {
      this.purgeConnectedTo(port1);
    }
    if (["SINK", "SOURCEANDSINK", "NOTDEFINED"].includes(direction as any)) {
      this.setConnectedFrom(port1, port2);
    } else {
      this.purgeConnectedFrom(port1);
    }
    this.setRealisingElement(port1, element);
  }

  purgeExistingConnectionsToOtherPorts(port1: ifcopenshell.EntityInstance, port2: ifcopenshell.EntityInstance): void {
    let history: any, rel: any;
    for (rel of (port1.ConnectedTo ?? [])) {
      if ((rel.RelatedPort !== port2)) {
        history = rel.OwnerHistory;
        this.file.remove(rel);
        if (history) {
          util_element.removeDeep2(this.file, history);
        }
      }
    }
    for (rel of (port1.ConnectedFrom ?? [])) {
      if ((rel.RelatingPort !== port2)) {
        history = rel.OwnerHistory;
        this.file.remove(rel);
        if (history) {
          util_element.removeDeep2(this.file, history);
        }
      }
    }
    for (rel of (port2.ConnectedTo ?? [])) {
      if ((rel.RelatedPort !== port1)) {
        history = rel.OwnerHistory;
        this.file.remove(rel);
        if (history) {
          util_element.removeDeep2(this.file, history);
        }
      }
    }
    for (rel of (port2.ConnectedFrom ?? [])) {
      if ((rel.RelatingPort !== port1)) {
        history = rel.OwnerHistory;
        this.file.remove(rel);
        if (history) {
          util_element.removeDeep2(this.file, history);
        }
      }
    }
  }

  setConnectedTo(port1: ifcopenshell.EntityInstance, port2: ifcopenshell.EntityInstance): void {
    if (port1.ConnectedTo.length > 0) {
      return null;
    }
    this.file.create("IfcRelConnectsPorts", { GlobalId: ifcopenshell.guid.new(), OwnerHistory: api_owner_create_owner_history.createOwnerHistory(this.file), RelatingPort: port1, RelatedPort: port2 });
  }

  setConnectedFrom(port1: ifcopenshell.EntityInstance, port2: ifcopenshell.EntityInstance): void {
    if (port1.ConnectedFrom.length > 0) {
      return null;
    }
    this.file.create("IfcRelConnectsPorts", { GlobalId: ifcopenshell.guid.new(), OwnerHistory: api_owner_create_owner_history.createOwnerHistory(this.file), RelatingPort: port2, RelatedPort: port1 });
  }

  purgeConnectedTo(port1: ifcopenshell.EntityInstance): void {
    for (const rel of (port1.ConnectedTo ?? [])) {
      const history = rel.OwnerHistory;
      this.file.remove(rel);
      if (history) {
        util_element.removeDeep2(this.file, history);
      }
    }
  }

  purgeConnectedFrom(port1: ifcopenshell.EntityInstance): void {
    for (const rel of (port1.ConnectedFrom ?? [])) {
      const history = rel.OwnerHistory;
      this.file.remove(rel);
      if (history) {
        util_element.removeDeep2(this.file, history);
      }
    }
  }

  setRealisingElement(port1: ifcopenshell.EntityInstance, element: ifcopenshell.EntityInstance | null): void {
    let rel: any;
    for (rel of (port1.ConnectedTo ?? [])) {
      rel.RealizingElement = element;
    }
    for (rel of (port1.ConnectedFrom ?? [])) {
      rel.RealizingElement = element;
    }
  }

}
