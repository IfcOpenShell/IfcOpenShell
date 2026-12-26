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

#include "../profile_helper.h"

taxonomy::ptr mapping::map_impl(const IfcSchema::IfcRightCircularCone& inst) {
	const double r = inst.BottomRadius() * length_unit_;
	const double h = inst.Height() * length_unit_;
	const double eps = settings_.get<settings::Precision>().get();
	if (r < eps || h < eps) {
		logger_.error("GEO", 417, "Radius or height is not positive:", inst);
		return nullptr;
	}

	// Half of the cone's section through its axis, revolved about that axis.
	const auto center = taxonomy::make<taxonomy::point3>(0., 0., 0.);
	auto loop = polygon_from_points({
		center,
		taxonomy::make<taxonomy::point3>(r, 0., 0.),
		taxonomy::make<taxonomy::point3>(0., 0., h),
		center
	});
	loop->external = true;

	auto face = taxonomy::make<taxonomy::face>();
	face->children = { loop };

	return taxonomy::make<taxonomy::revolve>(
		taxonomy::cast<taxonomy::matrix4>(map(inst.Position())),
		face,
		center,
		taxonomy::make<taxonomy::direction3>(0., 0., 1.),
		std::nullopt
	);
}
