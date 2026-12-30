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

#include <cmath>
#include <deque>

namespace {

// An IfcGridAxis in the plane of its grid: a line, or a circle around origin.
struct axis_curve {
	Eigen::Vector2d origin = Eigen::Vector2d::Zero();
	Eigen::Vector2d direction = Eigen::Vector2d::Zero(); // a line's
	double length = 0.;                                  // of a line that has ends, from origin
	double radius = 0.;                                  // a circle's
	bool counter_clockwise = true;

	// Positive to the left of the axis, as in IfcOffsetCurve2D.
	void offset(double distance) {
		if (radius > 0.) {
			radius += counter_clockwise ? -distance : distance;
		} else {
			origin += distance * Eigen::Vector2d(-direction.y(), direction.x());
		}
	}

	Eigen::Vector2d tangent(const Eigen::Vector2d& p) const {
		if (radius > 0.) {
			const Eigen::Vector2d v = (p - origin).normalized();
			return (counter_clockwise ? 1. : -1.) * Eigen::Vector2d(-v.y(), v.x());
		}
		return direction;
	}
};

std::optional<Eigen::Vector2d> intersect(const axis_curve& a, const axis_curve& b) {
	if (a.radius > 0. && b.radius > 0.) {
		return std::nullopt; // two arcs do not make a grid
	}
	if (a.radius > 0.) {
		return intersect(b, a);
	}
	const Eigen::Vector2d d = b.origin - a.origin;
	if (b.radius > 0.) {
		// Of the two points where a line meets a circle, the one on or
		// nearest to the axis as it is drawn.
		const double along = d.dot(a.direction);
		const double half_squared = b.radius * b.radius - (d - along * a.direction).squaredNorm();
		if (half_squared < 0.) {
			return std::nullopt;
		}
		const double half = std::sqrt(half_squared);
		const auto outside = [&](double t) { return a.length > 0. ? std::max({ 0., -t, t - a.length }) : std::max(0., -t); };
		const double t = outside(along + half) <= outside(along - half) ? along + half : along - half;
		return a.origin + t * a.direction;
	}
	const double cross = a.direction.x() * b.direction.y() - a.direction.y() * b.direction.x();
	if (std::abs(cross) < 1.e-9) {
		return std::nullopt;
	}
	return a.origin + (d.x() * b.direction.y() - d.y() * b.direction.x()) / cross * a.direction;
}

}

taxonomy::ptr mapping::map_impl(const IfcSchema::IfcObjectPlacement& inst) {
	bool ignore_translation = false;
	if (placement_rel_to_type_ || placement_rel_to_instance_) {
		using queue_item = std::pair<IfcSchema::IfcObjectPlacement, int>;
		std::deque<queue_item> q = {{inst, 0}};
		while (!q.empty()) {
			auto [placement, depth] = q.front();
			q.pop_front();

			if (!placement) {
				continue;
			}

			std::vector<IfcSchema::IfcProduct> self_places = placement.PlacesObject();
			for (auto& placed_product : self_places) {
				if ((placement_rel_to_type_ && placed_product.declaration().is(*placement_rel_to_type_)) ||
					(placement_rel_to_instance_ && placed_product == placement_rel_to_instance_)) {
					if (!placement_ignore_translation_only_) {
						return taxonomy::make<taxonomy::matrix4>();
					}
					ignore_translation = true;
				}
			}

			// Look for two levels deep, we want to know if we're at or *above* the
			// element we're ignoring, but we don't want to traverse the entire model.
#ifdef SCHEMA_IfcObjectPlacement_HAS_ReferencedByPlacements
			if (depth < 2) {
				auto refs = placement.ReferencedByPlacements();
				for (auto& ref : refs) {
					q.emplace_back(ref.template as<IfcSchema::IfcObjectPlacement>(), depth + 1);
				}
			}
#else
			ifcopenshell::logger::root().warning("Using --site-local-placement or --building-local-placement on IFC4.2 might have issues");
#endif
		}
	}

	IfcSchema::IfcObjectPlacement relative_to;
	express::base transform;
	taxonomy::matrix4::ptr grid_transform;
	IfcSchema::IfcObjectPlacement grid_relative_to;

	IfcSchema::IfcAxis2Placement3D fallback;

	if (inst.as<IfcSchema::IfcLocalPlacement>()) {
		transform = inst.as<IfcSchema::IfcLocalPlacement>().RelativePlacement();
	}
#ifdef SCHEMA_HAS_IfcLinearPlacement
   else if (inst.as<IfcSchema::IfcLinearPlacement>()) {
#ifdef SCHEMA_IfcLinearPlacement_HAS_RelativePlacement
        transform = inst.as<IfcSchema::IfcLinearPlacement>().RelativePlacement();
        fallback = inst.as<IfcSchema::IfcLinearPlacement>().CartesianPosition();
#else
        // @todo Ifc4x1 and Ifc4x2 don't have RelativePlacement
        return nullptr;
#endif
    }
#endif
    else if (inst.as<IfcSchema::IfcGridPlacement>()) {
		const auto grid_placement = inst.as<IfcSchema::IfcGridPlacement>();
		IfcSchema::IfcGrid grid;

		const auto axis_curve_of = [&](const IfcSchema::IfcGridAxis& axis) -> std::optional<axis_curve> {
			axis_curve result;
			bool same_sense = axis.SameSense();
			auto curve = axis.AxisCurve();
			if (curve.as<IfcSchema::IfcTrimmedCurve>()) {
				same_sense = same_sense == curve.as<IfcSchema::IfcTrimmedCurve>().SenseAgreement();
				curve = curve.as<IfcSchema::IfcTrimmedCurve>().BasisCurve();
			}
			if (curve.as<IfcSchema::IfcPolyline>()) {
				std::vector<IfcSchema::IfcCartesianPoint> points = curve.as<IfcSchema::IfcPolyline>().Points();
				std::vector<Eigen::Vector2d> coords;
				for (auto& p : points) {
					coords.push_back(taxonomy::cast<taxonomy::point3>(map(p))->ccomponents().head<2>());
				}
				if (!same_sense) {
					std::reverse(coords.begin(), coords.end());
				}
				if (coords.size() < 2 || (coords.back() - coords.front()).norm() < 1.e-9) {
					return std::nullopt;
				}
				result.origin = coords.front();
				result.length = (coords.back() - coords.front()).norm();
				result.direction = (coords.back() - coords.front()) / result.length;
				for (auto& c : coords) {
					const Eigen::Vector2d v = c - result.origin;
					if (std::abs(v.x() * result.direction.y() - v.y() * result.direction.x()) > settings_.get<settings::Precision>().get()) {
						return std::nullopt; // a bent axis
					}
				}
			} else if (curve.as<IfcSchema::IfcLine>()) {
				const auto line = curve.as<IfcSchema::IfcLine>();
				result.origin = taxonomy::cast<taxonomy::point3>(map(line.Pnt()))->ccomponents().head<2>();
				result.direction = taxonomy::cast<taxonomy::direction3>(map(line.Dir().Orientation()))->ccomponents().head<2>().normalized();
				if (!same_sense) {
					result.direction = -result.direction;
				}
			} else if (curve.as<IfcSchema::IfcCircle>()) {
				const auto circle = curve.as<IfcSchema::IfcCircle>();
				result.origin = taxonomy::cast<taxonomy::matrix4>(map(circle.Position()))->ccomponents().col(3).head<2>();
				result.radius = circle.Radius() * length_unit_;
				result.counter_clockwise = same_sense;
			} else {
				return std::nullopt;
			}
			if (!grid) {
				for (auto& grids : { axis.PartOfU(), axis.PartOfV(), axis.PartOfW() }) {
					if (!grids.empty()) {
						grid = grids.front();
						break;
					}
				}
			}
			return result;
		};

		// The point, and the direction of the first axis there.
		const auto locate = [&](const IfcSchema::IfcVirtualGridIntersection& at) -> std::optional<std::pair<Eigen::Vector3d, Eigen::Vector3d>> {
			std::vector<IfcSchema::IfcGridAxis> axes = at.IntersectingAxes();
			const std::vector<double> offsets = at.OffsetDistances();
			if (axes.size() != 2) {
				return std::nullopt;
			}
			auto a = axis_curve_of(axes[0]);
			auto b = axis_curve_of(axes[1]);
			if (!a || !b) {
				return std::nullopt;
			}
			if (offsets.size() >= 2) {
				a->offset(offsets[0] * length_unit_);
				b->offset(offsets[1] * length_unit_);
			}
			const auto p = intersect(*a, *b);
			if (!p) {
				return std::nullopt;
			}
			const Eigen::Vector2d tangent = a->tangent(*p);
			return std::make_pair(
				Eigen::Vector3d(p->x(), p->y(), offsets.size() > 2 ? offsets[2] * length_unit_ : 0.),
				Eigen::Vector3d(tangent.x(), tangent.y(), 0.)
			);
		};

		const auto location = locate(grid_placement.PlacementLocation());
		if (!location) {
			logger_.error("GEO", 419, "Unable to intersect the grid axes of:", inst);
			return nullptr;
		}
		Eigen::Vector3d x_axis = location->second;
		if (const auto ref = grid_placement.PlacementRefDirection()) {
			if (ref.template as<IfcSchema::IfcVirtualGridIntersection>()) {
				if (const auto towards = locate(ref.template as<IfcSchema::IfcVirtualGridIntersection>())) {
					x_axis = towards->first - location->first;
				}
			} else if (ref.template as<IfcSchema::IfcDirection>()) {
				x_axis = taxonomy::cast<taxonomy::direction3>(map(ref.template as<IfcSchema::IfcDirection>()))->ccomponents();
			}
			x_axis.z() = 0.;
			if (x_axis.norm() < 1.e-9) {
				x_axis = location->second;
			}
		}
		grid_transform = taxonomy::make<taxonomy::matrix4>(location->first, Eigen::Vector3d(0., 0., 1.), x_axis.normalized());
		if (grid) {
			grid_relative_to = grid.ObjectPlacement();
		}
	}

#ifdef SCHEMA_IfcObjectPlacement_HAS_PlacementRelTo
	relative_to = inst.PlacementRelTo();
#else
	if (inst.as<IfcSchema::IfcLocalPlacement>()) {
		relative_to = inst.as<IfcSchema::IfcLocalPlacement>().PlacementRelTo();
	}
#endif
	if (!relative_to && grid_relative_to) {
		relative_to = grid_relative_to; // the axes are in the coordinate system of their grid
	}

	bool parent_placement_ignored = false;
	if (!placement_ignore_translation_only_ && relative_to && (placement_rel_to_type_ || placement_rel_to_instance_)) {
		std::vector<IfcSchema::IfcProduct> parent_places = relative_to.PlacesObject();
        for (auto& pp : parent_places) {
            if ((placement_rel_to_type_ && pp.declaration().is(*placement_rel_to_type_)) ||
                (placement_rel_to_instance_ && pp == placement_rel_to_instance_)) {
				parent_placement_ignored = true;
			}
		}
	}

	taxonomy::matrix4::ptr result;
	if (!parent_placement_ignored && relative_to) {
        result = taxonomy::make<taxonomy::matrix4>(
			// @nb this is a bit silly, in 0.7 we didn't have a recursive function
			// but a while loop to apply the hierarchical placements, so after the
			// loop we could apply the global offset. Since we have a recursive
			// function now we need to undo the global offset when recursing.
			offset_and_rotation_.inverse() *
			taxonomy::cast<taxonomy::matrix4>(map(relative_to))->ccomponents() *
			(grid_transform ? grid_transform : taxonomy::cast<taxonomy::matrix4>(map(transform)))->ccomponents()
		);
	} else {
		// The parent placement of the current is a placement for a type that is
		// being ignored (Site or Building) or it is the host element of an opening.

		// Create a new copy around `result` so that it's cached copy is not altered
		// @todo immutability
		result = taxonomy::make<taxonomy::matrix4>(
			(grid_transform ? grid_transform : taxonomy::cast<taxonomy::matrix4>(map(transform)))->ccomponents()
		);
	}

	if (fallback) {
        auto mapped_fallback = taxonomy::cast<taxonomy::matrix4>(map(fallback));
        if (!result->ccomponents().isApprox(mapped_fallback->ccomponents())) {
            ifcopenshell::logger::root().warning("Computed placement differs from fallback", inst);
        }
    }

	if (ignore_translation) {
		result->components().block<3, 1>(0, 3).setZero();
	}

	result->components() = offset_and_rotation_ * result->ccomponents();

	auto abs_det = std::abs(result->ccomponents().determinant());
	if (abs_det < 1.e-7) {
		ifcopenshell::logger::root().warning("Ignoring singular matrix:", inst);
		return nullptr;
	}

	return result;
}
