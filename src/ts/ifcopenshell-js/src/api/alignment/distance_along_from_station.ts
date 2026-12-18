// Transpiled from src/ifcopenshell-python/ifcopenshell/api/alignment/distance_along_from_station.py by src/transpiler.

import * as ifcopenshell from "../../index.js";

import { _referentDistanceAlong } from "../../api/alignment/_referent_distance_along.js";
import { getAlignmentStartStation } from "../../api/alignment/get_alignment_start_station.js";
import { getStationingNest } from "../../api/alignment/get_stationing_nest.js";
import { getPset } from "../../util/element.js";

export function distanceAlongFromStation(file: ifcopenshell.File, alignment: ifcopenshell.EntityInstance, station: number): number | null {
  let _: any, distanceAlong: any, hasIncreasingStation: any, i: any, nextDistanceAlong: any, outgoingStation: any, referents: any, regionSign: any;
  const stationingNest = getStationingNest(file, alignment);
  if ((stationingNest == null)) {
    const startStation = getAlignmentStartStation(file, alignment);
    return (station - startStation);
  }
  referents = stationingNest.RelatedObjects.map((referent: any) => ([_referentDistanceAlong(referent), getPset(referent, "Pset_Stationing", { prop: "Station" }), getPset(referent, "Pset_Stationing", { prop: "HasIncreasingStation" })]));
  referents.sort((a: any, b: any) => (((entry: any) => entry[0]))(a) - (((entry: any) => entry[0]))(b));
  let sigma = 1.0;
  const stations = [];
  for ([distanceAlong, outgoingStation, hasIncreasingStation] of referents) {
    if ((hasIncreasingStation != null)) {
      sigma = (hasIncreasingStation ? 1.0 : (-1.0));
    }
    stations.push([distanceAlong, outgoingStation, sigma]);
  }
  let index = null;
  for ([i, [distanceAlong, outgoingStation, regionSign]] of Array.from<any>(stations).entries()) {
    if (((regionSign * (station - outgoingStation)) >= 0.0)) {
      index = i;
    }
  }
  if ((index == null)) {
    [distanceAlong, outgoingStation, regionSign] = stations[0];
    return (distanceAlong + (regionSign * (station - outgoingStation)));
  }
  [distanceAlong, outgoingStation, regionSign] = stations[index];
  const advance = (regionSign * (station - outgoingStation));
  if (((index + 1) < stations.length)) {
    [nextDistanceAlong, _, _] = stations[(index + 1)];
    if ((advance > (nextDistanceAlong - distanceAlong))) {
      return null;
    }
  }
  return (distanceAlong + advance);
}
