/********************************************************************************
 *                                                                              *
 * This file is part of IfcOpenShell.                                           *
 *                                                                              *
 * IfcOpenShell is free software: you can redistribute it and/or modify         *
 * it under the terms of the Lesser GNU General Public License as published by  *
 * the Free Software Foundation, either version 3.0 of the License, or          *
 * (at your option) any later version.                                          *
 *                                                                              *
 * IfcOpenShell is distributed in the hope that it will be useful,              *
 * but WITHOUT ANY WARRANTY; without even the implied warranty of               *
 * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the                 *
 * Lesser GNU General Public License for more details.                          *
 *                                                                              *
 * You should have received a copy of the Lesser GNU General Public License     *
 * along with this program. If not, see <http://www.gnu.org/licenses/>.         *
 *                                                                              *
 ********************************************************************************/

#include "mapping.h"
#define mapping POSTFIX_SCHEMA(mapping)
using namespace ifcopenshell::geom;

taxonomy::ptr mapping::map_impl(const IfcSchema::IfcCurveBoundedPlane& inst) {
	taxonomy::plane::ptr pl = taxonomy::cast<taxonomy::plane>(map(inst.BasisSurface()));
	auto f = taxonomy::make<taxonomy::face>();

	// Some curve mappings (e.g. IfcPolyline) mark every loop as external, so set
	// the flag on each boundary. Copy the loops, as mapped curves can be shared.
	auto outer = taxonomy::loop::ptr(taxonomy::cast<taxonomy::loop>(map(inst.OuterBoundary()))->clone_());
	outer->external = true;
	f->children.push_back(outer);

	std::vector<IfcSchema::IfcCurve> boundaries = inst.InnerBoundaries();

	for (auto& b : boundaries) {
		auto inner = taxonomy::loop::ptr(taxonomy::cast<taxonomy::loop>(map(b))->clone_());
		inner->external = false;
		f->children.push_back(inner);
	}
	f->matrix = pl->matrix;

	return f;
}
