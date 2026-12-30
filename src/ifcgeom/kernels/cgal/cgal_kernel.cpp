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
#define _USE_MATH_DEFINES
#include <cmath>

#include "cgal_kernel.h"
#include "cgal_profile.h"

#include "../../../ifcparse/logger.h"
#include "../../../ifcgeom/kernels/cgal/cgal_conversion_result.h"

#ifdef IFOPSH_SIMPLE_KERNEL
#define cgal_shape SimpleCgalShape
#endif

#include <CGAL/minkowski_sum_3.h>
#include <CGAL/exceptions.h>

#include <CGAL/Polygon_set_2.h>
#include <CGAL/Boolean_set_operations_2.h>
#include <CGAL/Arr_vertical_decomposition_2.h>
#include <CGAL/Polygon_vertical_decomposition_2.h>
#include <CGAL/Polygon_triangulation_decomposition_2.h>
#include <CGAL/Polygon_mesh_processing/locate.h>
#include <CGAL/boost/graph/copy_face_graph.h>

#ifndef IFOPSH_SIMPLE_KERNEL
#include <CGAL/Nef_nary_union_3.h>
#include <CGAL/Polygon_mesh_processing/corefinement.h>
#include <CGAL/Polygon_mesh_processing/manifoldness.h>
#include <CGAL/Polygon_mesh_processing/orient_polygon_soup.h>
#include <CGAL/boost/graph/convert_nef_polyhedron_to_polygon_mesh.h>
#endif

using namespace ifcopenshell::geom;
using namespace ifcopenshell::geom::kernels;
using ifcopenshell::logger;

namespace {
#ifndef IFOPSH_SIMPLE_KERNEL
	// Open surfaces have no marked volume. Construct their Nef as a union of
	// facets so subtraction retains the surface instead of regularizing it away.
	CGAL::Nef_polyhedron_3<kernel_> mesh_to_nef(cgal_polyhedron& mesh) {
	    if (mesh.empty()) {
	        return CGAL::Nef_polyhedron_3<kernel_>();
	    }
	    if (mesh.is_closed()) {
	        return CGAL::Nef_polyhedron_3<kernel_>(mesh);
	    }
	    CGAL::Nef_nary_union_3<CGAL::Nef_polyhedron_3<kernel_>> facets;
	    for (auto f : faces(mesh)) {
	        std::vector<kernel_::Point_3> points;
	        for (auto v : CGAL::vertices_around_face(f->halfedge(), mesh)) {
	            points.push_back(v->point());
	        }
	        facets.add_polyhedron(CGAL::Nef_polyhedron_3<kernel_>(points.begin(), points.end()));
	    }
	    return facets.get_union();
	}

	void nef_to_mesh(const CGAL::Nef_polyhedron_3<kernel_>& nef, cgal_polyhedron& mesh) {
	    mesh.clear();
	    if (nef.is_empty()) {
	        return;
	    }
	    if (nef.is_simple()) {
	        nef.convert_to_polyhedron(mesh);
	    } else {
	        std::vector<kernel_::Point_3> points;
	        std::vector<std::vector<std::size_t>> polygons;
	        CGAL::convert_nef_polyhedron_to_polygon_soup(nef, points, polygons, true);
	        // Split vertices at non-manifold junctions to represent the boundary
	        // in Polyhedron_3, including open surfaces and facets with holes.
	        CGAL::Polygon_mesh_processing::orient_polygon_soup(points, polygons);
	        CGAL::Polygon_mesh_processing::polygon_soup_to_polygon_mesh(points, polygons, mesh);
	    }
	    if (!mesh.is_valid()) {
	        throw std::runtime_error("Invalid mesh extracted from Nef");
	    }
	}

    // What a mesh is as a boolean operand. Only a solid can go through
    // corefinement or the Nef_polyhedron_3 constructor; the other states name
    // why not, so the caller can decide per operand role.
    enum class operand_state {
        solid,
        open,
        non_manifold,
        self_intersecting,
        invalid
    };

    operand_state prepare_corefinement(cgal_polyhedron& mesh, logger& log, const express::base& instance) {
        IFOPSH_CGAL_PROFILE_SCOPE(total, log, "prepare.total", instance);
	    namespace PMP = CGAL::Polygon_mesh_processing;
	    if (mesh.empty()) {
            return operand_state::solid;
        }
	    {
	        IFOPSH_CGAL_PROFILE_SCOPE(timer, log, "prepare.validity_triangulation", instance);
            if (!mesh.is_valid()) {
                log.message(logger::LOG_DEBUG, "CGP", 2, "CGAL prepare rejected invalid mesh", instance);
                return operand_state::invalid;
            }
            if (!mesh.is_closed()) {
                log.message(logger::LOG_DEBUG, "CGP", 2, "CGAL prepare rejected open mesh", instance);
                return operand_state::open;
            }
            if (!PMP::triangulate_faces(mesh)) {
                log.message(logger::LOG_DEBUG, "CGP", 2, "CGAL prepare rejected untriangulatable mesh", instance);
                return operand_state::invalid;
            }
        }
	    std::vector<cgal_polyhedron::Halfedge_handle> non_manifold;
	    {
	        IFOPSH_CGAL_PROFILE_SCOPE(timer, log, "prepare.manifold_check", instance);
	        PMP::non_manifold_vertices(mesh, std::back_inserter(non_manifold));
            if (!non_manifold.empty()) {
                log.message(logger::LOG_DEBUG, "CGP", 2, "CGAL prepare rejected mesh with non-manifold vertices", instance);
                return operand_state::non_manifold;
            }
        }
	    {
	        IFOPSH_CGAL_PROFILE_SCOPE(timer, log, "prepare.self_intersection", instance);
            if (PMP::does_self_intersect(mesh)) {
                log.message(logger::LOG_DEBUG, "CGP", 2, "CGAL prepare rejected self-intersecting mesh", instance);
                return operand_state::self_intersecting;
            }
        }
	    {
	        IFOPSH_CGAL_PROFILE_SCOPE(timer, log, "prepare.orient", instance);
	        PMP::orient_to_bound_a_volume(mesh);
	    }
	    IFOPSH_CGAL_PROFILE_SCOPE(timer, log, "prepare.bounds_volume", instance);
        if (!PMP::does_bound_a_volume(mesh)) {
            log.message(logger::LOG_DEBUG, "CGP", 2, "CGAL prepare rejected mesh that does not bound a volume", instance);
            return operand_state::invalid;
        }
        return operand_state::solid;
    }

    const char* describe(operand_state state) {
        switch (state) {
        case operand_state::solid:
            return "solid";
        case operand_state::open:
            return "open";
        case operand_state::non_manifold:
            return "non-manifold";
        case operand_state::self_intersecting:
            return "self-intersecting";
        case operand_state::invalid:
            return "invalid";
        }
        return "unknown";
    }

    struct profile_visitor : CGAL::Polygon_mesh_processing::Corefinement::Default_visitor<cgal_polyhedron> {
	    logger* log;
	    express::base instance;
	    using clock = std::chrono::steady_clock;
	    std::shared_ptr<std::map<std::string, clock::time_point>> starts = std::make_shared<std::map<std::string, clock::time_point>>();
	    profile_visitor(logger& logger, const express::base& ref) : log(&logger), instance(ref) {}
	    void start(const char* phase) const { (*starts)[phase] = clock::now(); }
	    void end(const char* phase) const {
	        auto found = starts->find(phase);
	        if (found != starts->end()) {
	            double seconds = std::chrono::duration<double>(clock::now() - found->second).count();
	            log->message(logger::LOG_DEBUG, "CGP", 1, std::string("CGAL corefine.") + phase + ": " + std::to_string(seconds), instance);
	        }
	    }
	    void start_filtering_intersections() const { start("filter_intersections"); }
	    void end_filtering_intersections() const { end("filter_intersections"); }
	    void start_triangulating_faces(std::size_t) const { start("retriangulate"); }
	    void end_triangulating_faces() const { end("retriangulate"); }
	    void start_handling_intersection_of_coplanar_faces(std::size_t) const { start("coplanar_intersections"); }
	    void end_handling_intersection_of_coplanar_faces() const { end("coplanar_intersections"); }
	    void start_handling_edge_face_intersections(std::size_t) const { start("edge_face_intersections"); }
	    void end_handling_edge_face_intersections() const { end("edge_face_intersections"); }
	    void start_building_output() const { start("classify_build_output"); }
	    void end_building_output() const { end("classify_build_output"); }
	};

	bool corefine_boolean(cgal_polyhedron a, cgal_polyhedron b, taxonomy::boolean_result::operation_type operation, cgal_polyhedron& result, logger& log, const express::base& instance) {
	    IFOPSH_CGAL_PROFILE_SCOPE(timer, log, "corefine.api", instance);
	    using boolean = taxonomy::boolean_result;
	    if (a.empty() || b.empty()) {
	        result = operation == boolean::INTERSECTION ? cgal_polyhedron() : (operation == boolean::UNION && a.empty() ? b : a);
	        return true;
	    }
	    profile_visitor visitor(log, instance);
	    // Inputs are checked by prepare_corefinement; successful exact Booleans
	    // preserve that invariant. Rechecking intersecting patches at every cut
	    // dominates the cost on walls with many openings.
	    auto params = CGAL::parameters::throw_on_self_intersection(false).visitor(visitor);
	    switch (operation) {
	    case boolean::UNION:
	        return CGAL::Polygon_mesh_processing::corefine_and_compute_union(a, b, result, params);
	    case boolean::SUBTRACTION:
	        return CGAL::Polygon_mesh_processing::corefine_and_compute_difference(a, b, result, params);
	    case boolean::INTERSECTION:
	        return CGAL::Polygon_mesh_processing::corefine_and_compute_intersection(a, b, result, params);
	    }
	    return false;
	}

	bool dilate_subtraction_operand(cgal_polyhedron& mesh, double dilation, logger& log, const express::base& instance) {
	    IFOPSH_CGAL_PROFILE_SCOPE(total, log, "dilate.total", instance);
	    namespace PMP = CGAL::Polygon_mesh_processing;
	    if (mesh.empty() || dilation == 0.) {
	        return true;
	    }
	    if (!mesh.is_valid() || !PMP::triangulate_faces(mesh)) {
	        return false;
	    }
	    {
	        IFOPSH_CGAL_PROFILE_SCOPE(timer, log, "dilate.self_intersection_orient", instance);
	        if (mesh.is_closed() && !PMP::does_self_intersect(mesh)) {
	            PMP::orient_to_bound_a_volume(mesh);
	        }
	    }

	    // Match the manifold kernel: normalize the sum of area-weighted triangle
	    // normals, and compute every displacement before moving any vertex.
	    std::map<cgal_vertex_descriptor, Eigen::Vector3d> normals;
	    for (auto v : vertices(mesh)) {
	        normals.emplace(v, Eigen::Vector3d::Zero());
	    }
	    for (auto f : faces(mesh)) {
	        auto h = f->halfedge();
	        const auto& a = h->vertex()->point();
	        const auto& b = h->next()->vertex()->point();
	        const auto& c = h->next()->next()->vertex()->point();
	        auto cross = CGAL::cross_product(b - a, c - a);
	        Eigen::Vector3d normal(CGAL::to_double(cross.x()) / 2., CGAL::to_double(cross.y()) / 2., CGAL::to_double(cross.z()) / 2.);
	        for (auto v : CGAL::vertices_around_face(h, mesh)) {
	            normals.at(v) += normal;
	        }
	    }
	    for (auto& entry : normals) {
	        auto& normal = entry.second;
	        if (normal.norm() > 0.) {
	            normal.normalize();
	        }
	        normal *= dilation;
	        // Store the approximate normal offset as exact coordinates so later
	        // predicates and corefinement still use the exact arithmetic backend.
	        entry.first->point() = entry.first->point() + kernel_::Vector_3(normal.x(), normal.y(), normal.z());
	    }
	    return true;
	}

#endif

	struct polyhedron_builder : public CGAL::Modifier_base<CGAL::Polyhedron_3<kernel_>::HalfedgeDS> {
	private:
		std::list<cgal_face> *face_list;
      logger& logger_;
	public:
		std::optional<cgal_polyhedron> from_soup;
		polyhedron_builder(std::list<cgal_face> *face_list, logger& logger = ifcopenshell::logger::root());
		void operator()(CGAL::Polyhedron_3<kernel_>::HalfedgeDS &hds);
	};
}

CGAL::Polyhedron_3<kernel_> ifcopenshell::geom::utils::create_polyhedron(std::list<cgal_face> &face_list, bool stitch_borders, logger& logger) {

	// Naive creation
	CGAL::Polyhedron_3<kernel_> polyhedron;
	polyhedron_builder builder(&face_list, logger);
	polyhedron.delegate(builder);
	if (builder.from_soup) {
		polyhedron = *builder.from_soup;
	}

	// Stitch edges
	//  std::cout << "Before: " << polyhedron.size_of_vertices() << " vertices and " << polyhedron.size_of_facets() << " facets" << std::endl;

	if (stitch_borders) {
		// we have a map of points now in the builder, it's maybe not necessary anymore to stitch_borders?
		// size_t ne = polyhedron.size_of_border_edges();
		CGAL::Polygon_mesh_processing::stitch_borders(polyhedron);
		// size_t ne2 = polyhedron.size_of_border_edges();
		// std::wcout << (ne - ne2) << " removed" << std::endl;
	}

	polyhedron.normalize_border();
	if (!polyhedron.is_valid(false, 1)) {
		logger.message(ifcopenshell::logger::LOG_ERROR, "GEO", 69, "create_polyhedron: Polyhedron not valid!");
		//    std::ofstream fresult;
		//    fresult.open("/Users/ken/Desktop/invalid.off");
		//    fresult << polyhedron << std::endl;
		//    fresult.close();
		return CGAL::Polyhedron_3<kernel_>();
	}

	//  std::cout << "After: " << polyhedron.size_of_vertices() << " vertices and " << polyhedron.size_of_facets() << " facets" << std::endl;

	return polyhedron;
}

#ifndef IFOPSH_SIMPLE_KERNEL
CGAL::Polyhedron_3<kernel_> ifcopenshell::geom::utils::create_polyhedron(const CGAL::Nef_polyhedron_3<kernel_>& nef_polyhedron, logger& logger) {
	try {
		cgal_polyhedron polyhedron;
		nef_to_mesh(nef_polyhedron, polyhedron);
		return polyhedron;
	} catch (...) {
		logger.message(ifcopenshell::logger::LOG_ERROR, "GEO", 70, "Conversion from Nef to polyhedron failed!");
		return cgal_polyhedron();
	}
}

CGAL::Nef_polyhedron_3<kernel_> ifcopenshell::geom::utils::create_nef_polyhedron(std::list<cgal_face> &face_list, logger& logger) {
	CGAL::Polyhedron_3<kernel_> polyhedron = create_polyhedron(face_list, true, logger);
	if (polyhedron.is_closed()) {
		try {
			if (!CGAL::Polygon_mesh_processing::is_outward_oriented(polyhedron)) {
				CGAL::Polygon_mesh_processing::reverse_face_orientations(polyhedron);
			}
		} catch (CGAL::Failure_exception& e) {
            logger.message(ifcopenshell::logger::LOG_ERROR, "GEO", 72, e);
		}
	}
	CGAL::Polygon_mesh_processing::triangulate_faces(polyhedron);
	CGAL::Nef_polyhedron_3<kernel_> nef_polyhedron;
	try {
		nef_polyhedron = mesh_to_nef(polyhedron);
	} catch (...) {
        logger.message(ifcopenshell::logger::LOG_ERROR, "GEO", 73, "Conversion to Nef polyhedron failed!");
	}
	return nef_polyhedron;
}

CGAL::Nef_polyhedron_3<kernel_> ifcopenshell::geom::utils::create_nef_polyhedron(CGAL::Polyhedron_3<kernel_> &polyhedron, logger& logger) {
	// @todo needed?
	polyhedron.normalize_border();

	if (polyhedron.is_closed()) {
		try {
			if (!CGAL::Polygon_mesh_processing::is_outward_oriented(polyhedron)) {
				CGAL::Polygon_mesh_processing::reverse_face_orientations(polyhedron);
			}
		} catch (CGAL::Failure_exception& e) {
			logger.message(ifcopenshell::logger::LOG_ERROR, "GEO", 74, e);
		}
	}

	if (polyhedron.is_valid(false, 3)) {
		// @todo is it necessary to triangulat?
		CGAL::Polygon_mesh_processing::triangulate_faces(polyhedron);
		CGAL::Nef_polyhedron_3<kernel_> nef_polyhedron;
		try {
			nef_polyhedron = mesh_to_nef(polyhedron);
		} catch (...) {
            logger.message(ifcopenshell::logger::LOG_ERROR, "GEO", 75, "Conversion to Nef polyhedron failed!");
		}
		return nef_polyhedron;
	} else {
		logger.message(ifcopenshell::logger::LOG_ERROR, "GEO", 76, "Polyhedron not valid: cannot create Nef polyhedron!");
		return CGAL::Nef_polyhedron_3<kernel_>();
	}
}
#endif

namespace {
	// Whether the outer bounds of a face enclose less than min_area. Two kinds of
	// bound qualify:
	// - one that only goes back over its own points, such as A, B, C, B
	// - one that fits in a strip with a smaller area than min_area
	// The signed area is not used, because that also cancels out on a bound that
	// crosses itself and does enclose an area.
	bool is_degenerate_face(const taxonomy::face::ptr& face, const ifcopenshell::geom::settings& settings, double min_area) {
		bool has_outer_bound = false;
		for (auto& bound : face->children) {
			if (!(bound->external.value_or(false) || face->children.size() == 1)) {
				continue;
			}
			has_outer_bound = true;

			std::vector<Eigen::Vector3d> points;
			for (auto& p : bound->to_polygon(settings)) {
				points.push_back(p.ccomponents());
			}

			// Take out the points at which the bound turns back onto itself, and the
			// repeated points this leaves behind, until there are none left.
			std::vector<Eigen::Vector3d> remaining = points;
			for (bool changed = true; changed && remaining.size() > 1;) {
				changed = false;
				for (size_t i = 0; i < remaining.size(); ++i) {
					const auto& prev = remaining[(i + remaining.size() - 1) % remaining.size()];
					const auto& next = remaining[(i + 1) % remaining.size()];
					if (remaining[i] == prev || prev == next) {
						remaining.erase(remaining.begin() + i);
						changed = true;
						break;
					}
				}
			}
			if (remaining.size() < 3) {
				continue;
			}

			const Eigen::Vector3d& origin = points.front();
			Eigen::Vector3d axis = Eigen::Vector3d::Zero();
			for (auto& p : points) {
				if ((p - origin).squaredNorm() > axis.squaredNorm()) {
					axis = p - origin;
				}
			}
			const double extent = axis.norm();
			double width = 0.;
			for (auto& p : points) {
				width = (std::max)(width, (p - origin).cross(axis).norm() / extent);
			}
			// The points are within extent of the first point along the axis, on
			// either side of it, and within width of the axis.
			if (2. * extent * 2. * width >= min_area) {
				return false;
			}
		}
		return has_outer_bound;
	}
}

bool cgal_kernel::convert(const taxonomy::shell::ptr l, cgal_polyhedron& shape) {
	for (auto& f : l->children) {
		if (f->basis && f->basis->kind() != taxonomy::PLANE) {
			logger().error("UNS", 3, "CGAL Kernel: Non-planar faces not supported at the moment");
			throw not_supported_error();
		}
		for (auto& w : f->children) {
			for (auto& e : w->children) {
				if (e->basis && e->basis->kind() == taxonomy::BSPLINE_CURVE) {
					logger().error("UNS", 4, "CGAL Kernel: B-spline edge curves not supported at the moment");
					throw not_supported_error();
				}
			}
		}
	}
#if 0
	if (l->children.size() > 100) {
		static double inf = 1.e9; //  std::numeric_limits<double>::infinity();
		std::pair<Eigen::Vector3d, Eigen::Vector3d> minmax(
			Eigen::Vector3d(+inf, +inf, +inf),
			Eigen::Vector3d(-inf, -inf, -inf)
		);
		size_t num_points = 0;
		visit_2<taxonomy::point3, taxonomy::shell>(l, [&minmax, &num_points](const taxonomy::point3::ptr p) {
			auto& c = p->ccomponents();
			++num_points;
			for (int i = 0; i < 3; ++i) {
				if (c(i) < minmax.first(i)) {
					minmax.first(i) = c(i);
				}
				if (c(i) > minmax.second(i)) {
					minmax.second(i) = c(i);
				}
			}
		});
		auto diag = minmax.second - minmax.first;
		double volume = diag(0) * diag(1) * diag(2);
		// @todo volume van be zero also..
		double density = num_points / volume;
		logger().notice("GEO", 77, "Density " + boost::lexical_cast<std::string>(density), l->instance);
		if (density > 5000) {
			logger().notice("GEO", 78, "Substituted element with " + boost::lexical_cast<std::string>(density) + " vertices / m3 with a bounding box");
			CGAL::Point_3<kernel_> lower(minmax.first(0), minmax.first(1), minmax.first(2));
			CGAL::Point_3<kernel_> upper(minmax.second(0), minmax.second(1), minmax.second(2));
			shape = utils::create_cube(lower, upper);
			return true;
		}
	}
#endif

	// The same threshold as in the OpenCASCADE kernel
	const double min_face_area = settings_.get<settings::Precision>().get() * settings_.get<settings::Precision>().get() * 0.5;

	std::list<cgal_face> face_list;
	for (auto& f : l->children) {
		bool success = false;
		try {
			success = convert(f, face_list);
		} catch (...) {}

		if (!success) {
			// A face without area contributes nothing to the shell: leaving it out is not
			// a partial result, so it is no reason to fail the shell. The OpenCASCADE
			// kernel leaves such faces out as well.
			bool degenerate = false;
			try {
				degenerate = is_degenerate_face(f, settings_, min_face_area);
			} catch (...) {}
			if (degenerate) {
				logger().message(ifcopenshell::logger::LOG_WARNING, "GEO", 417, "Degenerate face:", f->instance);
				continue;
			}
			if (this->partial_success_is_success) {
				logger().message(ifcopenshell::logger::LOG_WARNING, "Failed to convert face, skipping:", f->instance);
                continue;
			} else {
				logger().message(ifcopenshell::logger::LOG_ERROR, "Failed to convert face:", f->instance);
                return false;
            }
		}

		//    std::cout << "Face in ConnectedFaceSet: " << std::endl;
		//    for (auto &point: face.outer) {
		//      std::cout << "\tPoint(" << point << ")" << std::endl;
		//    }
	}

	shape = utils::create_polyhedron(face_list);
	return shape.size_of_facets();
}

bool cgal_kernel::convert(const taxonomy::face::ptr face, std::list<cgal_face>& result) {
	int num_outer_bounds = 0;

	for (auto& bound : face->children) {
		if (bound->external.value_or(false)) num_outer_bounds++;
	}

	if (face->children.size() > 1 && num_outer_bounds > 1 && face->children.size() != num_outer_bounds) {
		logger().message(ifcopenshell::logger::LOG_ERROR, "GEO", 80, "Invalid configuration of boundaries for:", face->instance);
		return false;
	}

	cgal_face mf;

	for (auto& bound : face->children) {

		const bool is_interior = !(bound->external.value_or(false) || face->children.size() == 1);
		// single face bound is always external... even if not marked as such

		cgal_wire wire;
		if (!convert(bound, wire)) {
            logger().message(ifcopenshell::logger::LOG_ERROR, "GEO", 81, "Failed to process face boundary loop", bound->instance);
			return false;
		}

		if (!is_interior) {
			mf.outer = wire;
		} else {
			mf.inner.push_back(wire);
		}

		if (num_outer_bounds > 1) {
			result.push_back(mf);
			mf = cgal_face{};
		}
	}

	if (num_outer_bounds == 1 || face->children.size() == 1) {
		result.push_back(mf);
	}

	//  std::cout << "Face: " << std::endl;
	//  for (auto &point: face.outer) {
	//    std::cout << "\tPoint(" << point << ")" << std::endl;
	//  }

	return true;
}

#include <CGAL/Exact_predicates_inexact_constructions_kernel.h>
#include <CGAL/box_intersection_d.h>
#include <vector>
#include <fstream>

typedef CGAL::Box_intersection_d::Box_with_handle_d<double, 3, int*> box;

namespace {
	void loop_to_segments(const cgal_wire& wire, std::vector<kernel_::Segment_3>& segments) {
		for (int i = 0; i < wire.size(); ++i) {
			int j = (i + 1) % wire.size();
			segments.emplace_back(wire[i], wire[j]);
		}
	}

	struct intersection_collector {

		const std::vector<kernel_::Segment_3>& segments;
		int num_self_intersections = 0;

		explicit intersection_collector(const std::vector<kernel_::Segment_3>& s)
			: segments(s)
		{}

		void operator()(const box& a, const box& b) {
			int aid = *a.handle();
			int bid = *b.handle();

			if (aid > bid) {
				std::swap(aid, bid);
			}

			if (((aid + 1) == bid) || ((aid == 0) && (static_cast<std::size_t>(bid) == segments.size() - 1))) {
				// consecutive segments.
				return;
			}

			auto s0 = segments[aid];
			auto s1 = segments[bid];

			if (CGAL::do_intersect(s0, s1)) {
				num_self_intersections++;
			}
		}
	};

	bool do_segments_intersect(const std::vector<kernel_::Segment_3>& segments) {
		std::vector<box> boxes;
		std::vector<int> handles(segments.size());
		std::iota(handles.begin(), handles.end(), 0);
		for (auto it = segments.begin(); it != segments.end(); ++it) {
			boxes.push_back(box(it->bbox(), &*(handles.begin() + std::distance(segments.begin(), it))));
		}
		intersection_collector x(segments);
		CGAL::box_self_intersection_d(boxes.begin(), boxes.end(), x);
		return !!x.num_self_intersections;
	}
}

namespace {
	cgal_direction newell(const std::vector<cgal_point> & loop) {
		kernel_::FT a(0.0), b(0.0), c(0.0);
		for (size_t i = 0; i < loop.size(); ++i) {
			auto & curr = loop[i];
			auto & next = loop[(i + 1) % loop.size()];
			a += (curr.y() - next.y()) * (curr.z() + next.z());
			b += (curr.z() - next.z()) * (curr.x() + next.x());
			c += (curr.x() - next.x()) * (curr.y() + next.y());
		}
		return cgal_direction(a, b, c);
	}
}

namespace {
	CGAL::Polygon_2<kernel_> loop_to_polygon_2(taxonomy::loop::ptr loop) {
		CGAL::Polygon_2<kernel_> polygon;
		for (auto& e : loop->children) {
			auto& p = *std::get<taxonomy::point3::ptr>(e->start);
			CGAL::Point_2<kernel_> pnt(p.ccomponents()(0), p.ccomponents()(1));
			polygon.push_back(pnt);
		}
		return polygon;
	}

	CGAL::Polygon_2<kernel_> wire_to_polygon_2(const cgal_wire& w) {
		CGAL::Polygon_2<kernel_> polygon;
		for (auto& p : w) {
			CGAL::Point_2<kernel_> pnt(p.cartesian(0), p.cartesian(1));
			polygon.push_back(pnt);
		}
		return polygon;
	}

	cgal_face wire_to_face(const cgal_wire& w) {
		cgal_face f;
		f.outer = w;
		return f;
	}

	class polygon_2_to_wire {
	private:
		const CGAL::Aff_transformation_3<kernel_>& t_;

	public:
		polygon_2_to_wire(const CGAL::Aff_transformation_3<kernel_>& t)
			: t_(t) {}

		cgal_wire operator()(const CGAL::Polygon_2<kernel_>& p) {
			cgal_wire w;
			for (auto it = p.vertices_begin(); it != p.vertices_end(); ++it) {
				cgal_point P(it->cartesian(0), it->cartesian(1), 0);
				P = t_.transform(P);
				w.push_back(P);
			}
			return w;
		}
	};

	void transform_in_place(cgal_wire& w, const CGAL::Aff_transformation_3<kernel_>& t) {
		for (auto& p : w) {
			p = p.transform(t);
		}
	}
}

namespace {
	void face_to_poly_with_holes(const cgal_face& face, CGAL::Polygon_with_holes_2<kernel_>& pwh, CGAL::Aff_transformation_3<kernel_>& place) {
		// static
		kernel_::Vector_3 Z(0, 0, 1);
		// static
		kernel_::Vector_3 X(1, 0, 0);

		auto refz = newell(face.outer);
		refz /= std::sqrt(CGAL::to_double(refz.squared_length()));
		auto refx = CGAL::abs(refz.cartesian(0)) > CGAL::abs(refz.cartesian(2)) ? Z : X;
		auto refy = CGAL::cross_product(refz, refx);
		auto refl = face.outer.front();

		place = CGAL::Aff_transformation_3<kernel_>(
			refx.cartesian(0), refy.cartesian(0), refz.cartesian(0), refl.cartesian(0),
			refx.cartesian(1), refy.cartesian(1), refz.cartesian(1), refl.cartesian(1),
			refx.cartesian(2), refy.cartesian(2), refz.cartesian(2), refl.cartesian(2)
			);

		/*
		CGAL::NT_converter<kernel_::FT, double> c;
		std::array<std::array<double, 4>, 4> matrix;
		for (int i = 0; i < 4; ++i) {
			for (int j = 0; j < 4; ++j) {
				matrix[i][j] = c(place.cartesian(i, j));
			}
		}
		*/

		auto ref = place.inverse();

		auto face_copy = face;
		transform_in_place(face_copy.outer, ref);
		for (auto& w : face_copy.inner) {
			transform_in_place(w, ref);
		}

		std::vector<CGAL::Polygon_2<kernel_>> holes;
		holes.reserve(face_copy.inner.size());
		std::transform(face_copy.inner.begin(), face_copy.inner.end(), std::back_inserter(holes), wire_to_polygon_2);
		pwh = CGAL::Polygon_with_holes_2<kernel_>(wire_to_polygon_2(face_copy.outer), holes.begin(), holes.end());
	}
}


bool cgal_kernel::convert(const taxonomy::loop::ptr loop, cgal_wire& result) {
	// @todo only implement polygonal loops

	auto points = loop->to_polygon(settings_);

	if (points.size() >= 2) {
		// the edges -> <p0, ... pn> conversion left us with a duplicate global begin,end point.
		double d = (points.back().ccomponents() - points.front().ccomponents()).norm();
		if (d < 1.e-5) {
			points.erase(points.end() - 1);
		} else {
            logger().warning("GEO", 82, "Loop not closed", loop->instance);
		}
	}

	// Parse and store the points in a sequence
	cgal_wire polygon = std::vector<kernel_::Point_3>();
	for (auto& p : points) {
		cgal_point pnt(p.ccomponents()(0), p.ccomponents()(1), p.ccomponents()(2));
		polygon.push_back(pnt);
	}

	// A loop should consist of at least three vertices
	std::size_t original_count = polygon.size();
	if (original_count < 3) {
        logger().warning("GEO", 83, "Not enough edges for:", loop->instance);
		return false;
	}

	// Remove points that are too close to one another
	// this is done now in the mapping layer with Eigen
	// remove_duplicate_points_from_loop(polygon);

	std::size_t count = polygon.size();
	if (original_count - count != 0) {
		std::stringstream ss; ss << (original_count - count) << " edges removed for:";
        logger().warning("GEO", 84, ss.str(), loop->instance);
	}

	{
		std::set<cgal_point> visited_points;
		for (auto& p : polygon) {
			if (visited_points.find(p) != visited_points.end()) {
                logger().error("GEO", 85, "Skipping self-intersecting loop", loop->instance);
				// @todo signal somehow that occt kernel might be able to solve this
				// @todo implement cycle detection using Arrangement_2, but that only works in exact kernel
				return false;
			}
			visited_points.insert(p);
		}
	}

	std::vector<kernel_::Segment_3> segments;
	loop_to_segments(polygon, segments);

	auto inf = 1.e9; //  std::numeric_limits<double>::infinity();
	double min_len = +inf;
	for (auto& s : segments) {
		auto l = std::sqrt(CGAL::to_double(s.squared_length()));
		if (l < min_len) {
			min_len = l;
		}
	}

	if (do_segments_intersect(segments)) {
        logger().message(ifcopenshell::logger::LOG_WARNING, "GEO", 86, "Skipping self-intersecting loop", loop->instance);
		return false;
	}

	auto dir = newell(polygon);
	kernel_::FT min_dot(+inf), max_dot(-inf);
	for (auto& p : polygon) {
		auto dot = dir * (p - CGAL::ORIGIN);
		if (dot < min_dot) {
			min_dot = dot;
		}
		if (dot > max_dot) {
			max_dot = dot;
		}
	}

	auto delta_dot = max_dot - min_dot;
	(void)delta_dot;
	// @todo this can be used to assess face planarity.

	/*
	std::wcerr << "[" << std::endl;
	for (auto& p : polygon) {
		std::wcerr << "    (" << CGAL::to_double(p.cartesian(0)) << ", " << CGAL::to_double(p.cartesian(1)) << ", " << CGAL::to_double(p.cartesian(2)) << ")," << std::endl;
	}
	std::wcerr << "]" << std::endl;
	*/

	if (count < 3) {
        logger().message(ifcopenshell::logger::LOG_ERROR, "GEO", 87, "Not enough edges for:", loop->instance);
		return false;
	}

	result = polygon;

	//  std::cout << "PolyLoop: " << std::endl;
	//  for (auto &point: polygon) {
	//    std::cout << "\tPoint(" << point << ")" << std::endl;
	//  }

	return true;
}


bool cgal_kernel::convert_impl(const taxonomy::shell::ptr shell, std::vector<conversion_result>& results) {
	cgal_polyhedron shape;
	if (!convert(shell, shape)) {
		return false;
	}
	if (shape.size_of_facets() == 0) {
		return false;
	}
	results.emplace_back(conversion_result(
		shell->instance.id(),
		shell->matrix,
		new cgal_shape(shape),
		shell->surface_style
	));
	return true;
}

bool cgal_kernel::convert_impl(const taxonomy::solid::ptr solid, std::vector<conversion_result>& results) {
	if (solid->children.empty()) {
		return false;
	}
	namespace PMP = CGAL::Polygon_mesh_processing;
	cgal_polyhedron shape;
	for (size_t i = 0; i < solid->children.size(); ++i) {
		cgal_polyhedron shell;
		if (!convert(solid->children[i], shell) || shell.size_of_facets() == 0 ||
			!shell.is_valid() || !shell.is_closed() || !PMP::triangulate_faces(shell)) {
			return false;
		}
		// The first shell is the exterior; subsequent shells bound cavities.
		// Orient each shell independently before appending it to the solid.
		PMP::orient_to_bound_a_volume(shell);
		if (i > 0) {
			PMP::reverse_face_orientations(shell);
		}
		CGAL::copy_face_graph(shell, shape);
	}
	results.emplace_back(conversion_result(
		solid->instance.id(),
		solid->matrix,
		new cgal_shape(shape),
		solid->surface_style
	));
	return true;
}

namespace {
	bool convert_placement(const Eigen::Matrix4d& m, cgal_placement& trsf) {
		// @todo check
		trsf = cgal_placement(
			m(0, 0), m(0, 1), m(0, 2), m(0, 3),
			m(1, 0), m(1, 1), m(1, 2), m(1, 3),
			m(2, 0), m(2, 1), m(2, 2), m(2, 3));

		return true;
	}
	bool convert_placement(ifcopenshell::geom::taxonomy::matrix4::ptr place, cgal_placement& trsf) {
		return convert_placement(place->ccomponents(), trsf);
	}
}

bool ifcopenshell::geom::kernels::cgal_kernel::convert_openings(const express::base& entity, const std::vector<std::pair<taxonomy::ptr, ifcopenshell::geom::taxonomy::matrix4>>& openings, const std::vector<ifcopenshell::geom::conversion_result> & entity_shapes, const ifcopenshell::geom::taxonomy::matrix4 & entity_trsf, std::vector<ifcopenshell::geom::conversion_result> & cut_shapes)
{
#ifdef IFOPSH_SIMPLE_KERNEL
	(void)entity;
	(void)openings;
	(void)entity_shapes;
	(void)entity_trsf;
	(void)cut_shapes;
	return false;
#else
	IFOPSH_CGAL_PROFILE_SCOPE(total, logger(), "openings.total", entity);
	std::list<cgal_polyhedron> first_operands;
	std::list<std::pair<express::base, std::list<cgal_polyhedron>>> operands;
	operands.emplace_back(entity, std::list<cgal_polyhedron>());

	for (auto& shp : entity_shapes) {
		IFOPSH_CGAL_PROFILE_SCOPE(timer, logger(), "openings.host_copy_transform", entity);
		cgal_polyhedron entity_shape = *std::static_pointer_cast<cgal_shape>(shp.shape());
		const auto& m = shp.placement()->ccomponents();
		if (!m.isIdentity()) {
			cgal_placement trsf;
			convert_placement(m, trsf);
			for (auto &vertex : vertices(entity_shape)) {
				vertex->point() = vertex->point().transform(trsf);
			}
		}
		first_operands.push_back(entity_shape);
	}

	for (auto& op : openings) {
		IFOPSH_CGAL_PROFILE_SCOPE(timer, logger(), "openings.cutter_convert_transform", op.first->instance);
		auto opening_trsf = op.second;
		Eigen::Matrix4d relative = entity_trsf.ccomponents().inverse() * opening_trsf.ccomponents();
		opening_trsf = relative;

		operands.emplace_back(op.first->instance, std::list<cgal_polyhedron>());
		std::vector<conversion_result> opening_shapes;
		abstract_kernel::convert(op.first, opening_shapes);

		for (unsigned int i = 0; i < opening_shapes.size(); ++i) {
			cgal_polyhedron entity_shape_unlocated = *std::static_pointer_cast<cgal_shape>(opening_shapes[i].shape());
			cgal_polyhedron entity_shape(entity_shape_unlocated);
			auto gtrsf = opening_shapes[i].placement();
			// @todo check
			Eigen::Matrix4d m = opening_trsf.ccomponents() * gtrsf->ccomponents();
			if (!m.isIdentity()) {
				cgal_placement trsf;
				convert_placement(m, trsf);
				for (auto &vertex : vertices(entity_shape)) {
					vertex->point() = vertex->point().transform(trsf);
				}
			}
			operands.back().second.push_back(std::move(entity_shape));
		}
	}

	if (operands.size() == 1) {
		return false;
	}

	std::vector<conversion_result> converted;
	auto it = entity_shapes.begin();
	for (auto& entity_shape : first_operands) {
		operands.front().second = { entity_shape };
		cgal_polyhedron result;
		if (!boolean_operation(operands, taxonomy::boolean_result::SUBTRACTION, result)) {
			return false;
		}
		converted.emplace_back(it->ItemId(), new cgal_shape(result), it->style_ptr());
		++it;
	}
	cut_shapes.insert(cut_shapes.end(), converted.begin(), converted.end());

	return true;
#endif
}


bool cgal_kernel::convert_impl(const taxonomy::extrusion::ptr extrusion, std::vector<conversion_result>& results) {
	cgal_polyhedron shape;
	if (!convert(extrusion, shape)) {
		return false;
	}
	results.emplace_back(conversion_result(
		extrusion->instance.id(),
		extrusion->matrix,
		new cgal_shape(shape),
		extrusion->surface_style
	));
	return true;
}

bool cgal_kernel::process_extrusion(const cgal_face& bottom_face, taxonomy::direction3::ptr direction, double height, cgal_polyhedron& shape) {

	bool has_inner_bounds = !bottom_face.inner.empty();

	std::list<cgal_wire> faces_to_extrude;
	std::set<std::pair<size_t, size_t>> internal_edges;

	// CGAL::Cartesian_converter<CGAL::Epeck, CGAL::Simple_cartesian<double>> C;

	if (has_inner_bounds) {
		CGAL::Polygon_with_holes_2<kernel_> pwh;
		CGAL::Aff_transformation_3<kernel_> place;
		// @todo check for segment intersections, analogous to other places.
		// they are caught now below after triangulation.
		face_to_poly_with_holes(bottom_face, pwh, place);
		CGAL::Polygon_triangulation_decomposition_2<kernel_> decompositor;
		std::list<CGAL::Polygon_2<kernel_>> decom_polies;
		decompositor(pwh, std::back_inserter(decom_polies));

		int n_vertices = 0;
		std::map<kernel_::Point_2, size_t> point_map;
		for (auto& p : decom_polies) {
			for (auto it = p.vertices_begin(); it != p.vertices_end(); ++it) {
				point_map.insert({ *it, point_map.size() });
				++n_vertices;
			}
		}

		std::map<std::pair<size_t, size_t>, std::pair<size_t, size_t>> external_edges;

		size_t i = 0;
		for (auto& p : decom_polies) {
			// this is always 3 given the usage of Polygon_triangulation_decomposition_2
			size_t n = std::distance(p.vertices_begin(), p.vertices_end());
			for (size_t j = 0; j < n; ++j) {
				auto k = (j + 1) % n;
				auto& p0 = *(p.vertices_begin() + j);
				auto& p1 = *(p.vertices_begin() + k);
				auto i0 = point_map.find(p0)->second;
				auto i1 = point_map.find(p1)->second;
				if (i0 > i1) {
					std::swap(i0, i1);
				}
				auto insertion = external_edges.insert({ { i0, i1 }, { i, j} });
				if (!insertion.second) {
					// Mark as internal before erasure in external
					// This is {i,j} at the time the edge use was inserted.
					internal_edges.insert(insertion.first->second);
					// not inserted, remove
					external_edges.erase(insertion.first);

					// @nb note the difference here in indices, {i0, i1} is point indices in
					// point_map. i is index in faces_to_extrude, j is segment index in wire.
					internal_edges.insert({ i, j });
				}
			}
			i++;
		}

		polygon_2_to_wire wire_builder(place);
		std::transform(decom_polies.begin(), decom_polies.end(), std::back_inserter(faces_to_extrude), wire_builder);
	} else {
		faces_to_extrude.push_front(bottom_face.outer);
	}

	std::list<cgal_face> face_list;

	auto& fs = direction->ccomponents();
	cgal_direction dir(fs(0), fs(1), fs(2));

	int wi = 0;
	for (auto& w : faces_to_extrude) {

		auto fnorm = newell(w);
		const bool reverse = fnorm * dir > 0;

		if (reverse) {
			cgal_face reversed_bottom_face;
			for (auto vertex = w.rbegin(); vertex != w.rend(); ++vertex) {
				reversed_bottom_face.outer.push_back(*vertex);
			}
			face_list.push_back(reversed_bottom_face);
		} else {
			face_list.push_back(cgal_face{ w });
		}

		int si = 0;
		for (std::vector<kernel_::Point_3>::const_iterator current_vertex = w.begin();
			current_vertex != w.end();
			++current_vertex, ++si) {
			if (internal_edges.find({ wi, si }) != internal_edges.end()) {
				continue;
			}

			auto next_vertex = current_vertex + 1;
			if (next_vertex == w.end()) {
				next_vertex = w.begin();
			}

			cgal_face side_face;
			if (reverse) {
				side_face.outer.push_back(*current_vertex + height * dir);
				side_face.outer.push_back(*next_vertex + height * dir);
				side_face.outer.push_back(*next_vertex);
				side_face.outer.push_back(*current_vertex);
			} else {
				side_face.outer.push_back(*current_vertex);
				side_face.outer.push_back(*next_vertex);
				side_face.outer.push_back(*next_vertex + height * dir);
				side_face.outer.push_back(*current_vertex + height * dir);
			}
			face_list.push_back(side_face);
		}

		cgal_face top_face;
		if (reverse) {
			for (auto vertex = w.begin(); vertex != w.end(); ++vertex) {
				top_face.outer.push_back(*vertex + height * dir);
			}
		} else {
			for (auto vertex = w.rbegin(); vertex != w.rend(); ++vertex) {
				top_face.outer.push_back(*vertex + height * dir);
			}
		}
		face_list.push_back(top_face);

		wi++;
	}

	shape = utils::create_polyhedron(face_list);
	// if (has_position) for (auto &vertex : vertices(shape)) vertex->point() = vertex->point().transform(trsf);
	return true;

	/*
	CGAL::Nef_polyhedron_3<kernel_> nef_shape = utils::create_nef_polyhedron(face_list);
	// Inner
	// TODO: Would be faster to triangulate top/bottom face template rather than use Nef polyhedra for subtraction
	for (auto &inner : bottom_face.inner) {
		//    std::cout << "Inner wire" << std::endl;
		face_list.clear();

		cgal_face hole_bottom_face;
		hole_bottom_face.outer = inner;
		remove_duplicate_points_from_loop(hole_bottom_face.outer);
		face_list.push_back(hole_bottom_face);

		for (std::vector<kernel_::Point_3>::const_iterator current_vertex = inner.begin();
			current_vertex != inner.end();
			++current_vertex) {
			std::vector<kernel_::Point_3>::const_iterator next_vertex = current_vertex;
			++next_vertex;
			if (next_vertex == inner.end()) {
				next_vertex = inner.begin();
			} cgal_face hole_side_face;
			hole_side_face.outer.push_back(*next_vertex);
			hole_side_face.outer.push_back(*current_vertex);
			hole_side_face.outer.push_back(*current_vertex + height * dir);
			hole_side_face.outer.push_back(*next_vertex + height * dir);
			face_list.push_back(hole_side_face);
		}

		cgal_face hole_top_face;
		for (std::vector<kernel_::Point_3>::const_reverse_iterator vertex = inner.rbegin();
			vertex != inner.rend();
			++vertex) {
			hole_top_face.outer.push_back(*vertex + height * dir);
		} face_list.push_back(hole_top_face);

		try {
			nef_shape -= utils::create_nef_polyhedron(face_list);
		} catch (...) {
			ifcopenshell::logger::root().message(ifcopenshell::logger::LOG_ERROR, "IfcExtrudedAreaSolid: cannot subtract opening for:");
			return false;
		}
	}
	*/

	/*if (has_position) {
		// IfcSweptAreaSolid.Position (trsf) is an IfcAxis2Placement3D
		// and therefore has a unit scale factor
		nef_shape.transform(trsf);
	}*/

	/*
	try {
		nef_shape.convert_to_polyhedron(shape);
		return true;
	} catch (...) {
		ifcopenshell::logger::root().message(ifcopenshell::logger::LOG_ERROR, "IfcExtrudedAreaSolid: cannot convert Nef to polyhedron for:");
		return false;
	}
	*/
}

bool cgal_kernel::convert(const taxonomy::extrusion::ptr extrusion, cgal_polyhedron &shape) {
	const double& height = extrusion->depth;
	if (height < settings_.get<settings::Precision>().get()) {
        logger().message(ifcopenshell::logger::LOG_ERROR, "GEO", 89, "Non-positive extrusion height encountered for:", extrusion->instance);
		return false;
	}

	if (extrusion->basis->kind() == taxonomy::LOOP) {
		logger().message(ifcopenshell::logger::LOG_ERROR, "UNS", 22, "CGAL Kernel: Swept surfaces not supported at the moment", extrusion->instance);
		return false;
	}

	std::list<cgal_face> bottom_face;
	if (!convert(taxonomy::cast<taxonomy::face>(taxonomy::cast<taxonomy::face>(extrusion->basis)), bottom_face) || bottom_face.size() != 1) {
		return false;
	}

	return process_extrusion(bottom_face.front(), extrusion->direction, extrusion->depth, shape);
}

CGAL::Polyhedron_3<kernel_> ifcopenshell::geom::utils::create_cube(double d) {
	cgal_face bottom_face;
	bottom_face.outer.push_back(kernel_::Point_3(-d, -d, -d));
	bottom_face.outer.push_back(kernel_::Point_3(+d, -d, -d));
	bottom_face.outer.push_back(kernel_::Point_3(+d, +d, -d));
	bottom_face.outer.push_back(kernel_::Point_3(-d, +d, -d));

	cgal_direction dir(0, 0, 2 * d);

	std::list<cgal_face> face_list = { bottom_face };

	for (std::vector<kernel_::Point_3>::const_iterator current_vertex = bottom_face.outer.begin();
		current_vertex != bottom_face.outer.end();
		++current_vertex) {
		std::vector<kernel_::Point_3>::const_iterator next_vertex = current_vertex;
		++next_vertex;

		if (next_vertex == bottom_face.outer.end()) {
			next_vertex = bottom_face.outer.begin();
		}

		cgal_face side_face;

		side_face.outer.push_back(*next_vertex);
		side_face.outer.push_back(*current_vertex);
		side_face.outer.push_back(*current_vertex + dir);
		side_face.outer.push_back(*next_vertex + dir);

		face_list.push_back(side_face);
	}

	cgal_face top_face;

	for (std::vector<kernel_::Point_3>::const_reverse_iterator vertex = bottom_face.outer.rbegin();
		vertex != bottom_face.outer.rend();
		++vertex) {
		top_face.outer.push_back(*vertex + dir);
	}

	face_list.push_back(top_face);

	return create_polyhedron(face_list);
}


CGAL::Polyhedron_3<kernel_> ifcopenshell::geom::utils::create_cube(const kernel_::Point_3& lower, const kernel_::Point_3& upper) {
	cgal_face bottom_face;

	auto a0 = lower.cartesian(0);
	auto a1 = lower.cartesian(1);
	auto a2 = lower.cartesian(2);

	auto b0 = upper.cartesian(0);
	auto b1 = upper.cartesian(1);
	auto b2 = upper.cartesian(2);

	bottom_face.outer.push_back(kernel_::Point_3(a0, a1, a2));
	bottom_face.outer.push_back(kernel_::Point_3(b0, a1, a2));
	bottom_face.outer.push_back(kernel_::Point_3(b0, b1, a2));
	bottom_face.outer.push_back(kernel_::Point_3(a0, b1, a2));

	cgal_direction dir(0, 0, b2 - a2);

	std::list<cgal_face> face_list = { bottom_face };

	for (std::vector<kernel_::Point_3>::const_iterator current_vertex = bottom_face.outer.begin();
		current_vertex != bottom_face.outer.end();
		++current_vertex) {
		std::vector<kernel_::Point_3>::const_iterator next_vertex = current_vertex;
		++next_vertex;

		if (next_vertex == bottom_face.outer.end()) {
			next_vertex = bottom_face.outer.begin();
		}

		cgal_face side_face;

		side_face.outer.push_back(*next_vertex);
		side_face.outer.push_back(*current_vertex);
		side_face.outer.push_back(*current_vertex + dir);
		side_face.outer.push_back(*next_vertex + dir);

		face_list.push_back(side_face);
	}

	cgal_face top_face;

	for (std::vector<kernel_::Point_3>::const_reverse_iterator vertex = bottom_face.outer.rbegin();
		vertex != bottom_face.outer.rend();
		++vertex) {
		top_face.outer.push_back(*vertex + dir);
	}

	face_list.push_back(top_face);

	return create_polyhedron(face_list);
}

#ifndef IFOPSH_SIMPLE_KERNEL

bool cgal_kernel::boolean_operation(const std::list<std::pair<express::base, std::list<cgal_polyhedron>>>& original_operands,
                                    taxonomy::boolean_result::operation_type operation,
                                    cgal_polyhedron& result) {
    using boolean = taxonomy::boolean_result;
    IFOPSH_CGAL_PROFILE_SCOPE(total, logger(), "boolean.total", original_operands.empty() ? express::base() : original_operands.front().first);
    std::list<std::pair<express::base, std::list<cgal_polyhedron>>> operands;
    {
        IFOPSH_CGAL_PROFILE_SCOPE(timer, logger(), "boolean.copy_operands");
        operands = original_operands;
    }
    if (operands.empty() || operands.front().second.empty()) {
        return false;
    }

    if (operation == boolean::SUBTRACTION) {
        try {
            for (auto operand = std::next(operands.begin()); operand != operands.end(); ++operand) {
                for (auto& mesh : operand->second) {
                    if (!dilate_subtraction_operand(mesh, settings_.get<settings::Precision>().get() * 10., logger(), operand->first)) {
                        logger().message(ifcopenshell::logger::LOG_ERROR, "Could not dilate subtraction operand", operand->first);
                        return false;
                    }
                }
            }
        } catch (const std::exception& e) {
            logger().message(ifcopenshell::logger::LOG_ERROR, e.what(), operands.front().first);
            return false;
        }
    }

    // Corefinement and Nef_polyhedron_3 both need solids; Nef does not check
    // and crashes on anything else. Decide per operand what happens instead:
    //
    //                      first operand      union / intersection   subtraction
    //   solid              corefine           corefine               corefine
    //   open               Nef facet union    Nef facet union        skipped
    //   non-manifold       fail               fail                   skipped
    //   self-intersecting  fail               fail                   skipped
    //   invalid            fail               fail                   skipped
    //
    // The Nef facet union is the branch mesh_to_nef was written for: a surface
    // survives the boolean instead of being regularised away. As a subtraction
    // operand it encloses no volume, so there is nothing to subtract.
    bool corefinable = true;
    try {
        IFOPSH_CGAL_PROFILE_SCOPE(timer, logger(), "boolean.prepare_operands", operands.front().first);
        for (auto operand = operands.begin(); operand != operands.end(); ++operand) {
            const bool subtracted = operand != operands.begin() && operation == boolean::SUBTRACTION;
            for (auto mesh = operand->second.begin(); mesh != operand->second.end();) {
                logger().message(logger::LOG_DEBUG, "CGP", 2, "CGAL input vertices=" + std::to_string(mesh->size_of_vertices()) + " facets=" + std::to_string(mesh->size_of_facets()), operand->first);
                const auto state = prepare_corefinement(*mesh, logger(), operand->first);
                if (state == operand_state::solid) {
                    ++mesh;
                } else if (subtracted) {
                    logger().message(ifcopenshell::logger::LOG_WARNING, std::string("Skipping ") + describe(state) + " subtraction operand", operand->first);
                    mesh = operand->second.erase(mesh);
                } else if (state == operand_state::open) {
                    corefinable = false;
                    ++mesh;
                } else {
                    logger().message(ifcopenshell::logger::LOG_ERROR, std::string("Boolean operand is ") + describe(state), operand->first);
                    return false;
                }
            }
        }
    } catch (const std::exception& e) {
        logger().message(ifcopenshell::logger::LOG_ERROR, e.what(), operands.front().first);
        return false;
    }

    // Corefinement modifies both inputs, so work on copies and restart from the
    // original operands if any stage fails or produces a non-manifold boundary.
    if (corefinable) {
        try {
            IFOPSH_CGAL_PROFILE_SCOPE(attempt, logger(), "corefine.attempt", operands.front().first);
            cgal_polyhedron accumulated;
            bool first = true;
            bool success = true;
            for (const auto& operand : operands) {
                IFOPSH_CGAL_PROFILE_SCOPE(operand_timer, logger(), "corefine.operand", operand.first);
                logger().message(logger::LOG_DEBUG, "CGP", 2, "CGAL accumulated vertices=" + std::to_string(accumulated.size_of_vertices()) + " facets=" + std::to_string(accumulated.size_of_facets()), operand.first);
                cgal_polyhedron group;
                for (const auto& mesh : operand.second) {
                    cgal_polyhedron joined;
                    IFOPSH_CGAL_PROFILE_SCOPE(mesh_timer, logger(), "corefine.group", operand.first);
                    if (!corefine_boolean(group, mesh, boolean::UNION, joined, logger(), operand.first)) {
                        success = false;
                        break;
                    }
                    group = std::move(joined);
                }
                if (!success) {
                    break;
                }
                if (first) {
                    accumulated = std::move(group);
                    first = false;
                } else {
                    cgal_polyhedron output;
                    IFOPSH_CGAL_PROFILE_SCOPE(timer, logger(), "corefine.compute_with_copies", operand.first);
                    if (!corefine_boolean(accumulated, group, operation, output, logger(), operand.first)) {
                        logger().message(logger::LOG_DEBUG, "CGP", 2, "CGAL corefinement returned false; restarting with Nef", operand.first);
                        success = false;
                        break;
                    }
                    accumulated = std::move(output);
                }
            }
            if (success) {
                result = std::move(accumulated);
                return true;
            }
        } catch (const std::exception& e) {
            logger().message(ifcopenshell::logger::LOG_NOTICE, e.what(), operands.front().first);
        }
    }

    logger().message(ifcopenshell::logger::LOG_NOTICE, "Using Nef fallback for boolean operation", operands.front().first);
    try {
        IFOPSH_CGAL_PROFILE_SCOPE(fallback, logger(), "nef.fallback", operands.front().first);
        CGAL::Nef_polyhedron_3<kernel_> accumulated;
        bool first = true;
        for (const auto& operand : operands) {
            CGAL::Nef_nary_union_3<CGAL::Nef_polyhedron_3<kernel_>> collector;
            for (const auto& mesh : operand.second) {
                IFOPSH_CGAL_PROFILE_SCOPE(timer, logger(), "nef.mesh_to_nef", operand.first);
                CGAL::Nef_polyhedron_3<kernel_> nef;
                if (!preprocess_boolean_operand(operand.first, {}, {}, {}, mesh, nef, PP_NONE)) {
                    return false;
                }
                collector.add_polyhedron(nef);
            }
            CGAL::Nef_polyhedron_3<kernel_> group;
            {
                IFOPSH_CGAL_PROFILE_SCOPE(timer, logger(), "nef.group_union", operand.first);
                group = operand.second.empty() ? CGAL::Nef_polyhedron_3<kernel_>() : collector.get_union();
            }
            IFOPSH_CGAL_PROFILE_SCOPE(timer, logger(), "nef.accumulate", operand.first);
            if (first) {
                accumulated = group;
                first = false;
            } else if (operation == boolean::UNION) {
                accumulated += group;
            } else if (operation == boolean::INTERSECTION) {
                accumulated *= group;
            } else {
                accumulated -= group;
            }
        }
        {
            IFOPSH_CGAL_PROFILE_SCOPE(timer, logger(), "nef.extract_mesh", operands.front().first);
            nef_to_mesh(accumulated, result);
        }
        return true;
    } catch (const std::exception& e) {
        logger().message(ifcopenshell::logger::LOG_ERROR, e.what(), operands.front().first);
        return false;
    }
}

bool cgal_kernel::thin_solid(const CGAL::Nef_polyhedron_3<kernel_>& a, CGAL::Nef_polyhedron_3<kernel_>& result) {
	// @todo this should be possible as a minkowski sum of facet & cube. rather than a set of boolean ops.

	auto precision_cube_ = precision_cube();

	auto a_nonconst = a;
	auto ax = CGAL::minkowski_sum_3(a_nonconst, precision_cube_);
	auto x = ax - a;

	result = x;
	return true;

	auto yxy = CGAL::minkowski_sum_3(x, precision_cube_);
	auto y = yxy * a;
	auto zyz = CGAL::minkowski_sum_3(y, precision_cube_);
	result = yxy * zyz;

	return true;
}

bool cgal_kernel::preprocess_boolean_operand(const express::base& log_reference, const std::list<cgal_polyhedron>& first_operands, const std::list<CGAL::Nef_polyhedron_3<kernel_>>& first_operands_nef, const std::list<kernel_::Plane_3>& all_operand_planes, const cgal_polyhedron& shape_const, CGAL::Nef_polyhedron_3<kernel_>& result, boolean_operand_preprocess proc) {
	cgal_polyhedron shape = shape_const;
	if (shape.empty()) {
		result = CGAL::Nef_polyhedron_3<kernel_>();
		return true;
	}

	if (!shape.is_valid()) {
        logger().message(ifcopenshell::logger::LOG_ERROR, "GEO", 90, "Conversion to Nef will fail. Invalid geometry:", log_reference);
		return false;
	}


	bool success = false;

	try {
		success = CGAL::Polygon_mesh_processing::triangulate_faces(shape);
	} catch (CGAL::Failure_exception& e) {
        logger().notice("GEO", 91, e);
        logger().message(ifcopenshell::logger::LOG_ERROR, "GEO", 92, "Triangulation of geometry crashed:", log_reference);
		return false;
	}

	if (!success) {
        logger().message(ifcopenshell::logger::LOG_ERROR, "GEO", 93, "Triangulation of geometry failed:", log_reference);
		return false;
	}

	if (proc == PP_SNAP_POINTS_TO_FIRST_OPERAND) {
		static int NN = 0;
		typedef CGAL::AABB_face_graph_triangle_primitive<cgal_polyhedron>                aabb_face_graph_primitive;
#if CGAL_VERSION_NR >= 1060000000
	    typedef CGAL::AABB_traits_3<kernel_, aabb_face_graph_primitive>               aabb_face_graph_traits;
#else
	    typedef CGAL::AABB_traits<kernel_, aabb_face_graph_primitive>               aabb_face_graph_traits;
#endif

		CGAL::AABB_tree<aabb_face_graph_traits> tree;

		for (auto& op : first_operands) {
			auto tm = op;

			CGAL::Polygon_mesh_processing::triangulate_faces(tm);
			CGAL::Polygon_mesh_processing::build_AABB_tree(tm, tree);

			std::transform(tm.facets_begin(), tm.facets_end(), tm.planes_begin(), [](auto& f) {
				auto h = f.halfedge();
				return CGAL::Plane_3<kernel_>(h->vertex()->point(),
					h->next()->vertex()->point(),
					h->next()->next()->vertex()->point());
			});

			for (auto it = shape.vertices_begin(); it != shape.vertices_end(); ++it) {
				for (auto& x : first_operands) {
					(void)x;
					// @nb snapping_tolerance 'snaps' the barycentric coords to 0 or 1
					// so that not only the point aligns to the face, but to an edge
					// as well. Snapping only to face would cause a rotation of line b:
					//         +
					//         |
					//         |
					//         |
					//         |
					//         |
					//      o-->
					//      |  |
					//      |  |
					//      |  |
					//     b|  |
					//      |  |
					//      |  |
					//      |  |
					//      o  |
					//  +---v--+
					auto ploc = CGAL::Polygon_mesh_processing::locate_with_AABB_tree(it->point(), tree, tm, CGAL::Polygon_mesh_processing::parameters::snapping_tolerance(1.e-5));
					/*std::stringstream ss;
					ss << std::setprecision(16) << ploc.second[0] << " " << ploc.second[1] << " " << ploc.second[2] << std::endl;
					auto sss = ss.str();
					std::wcout << sss.c_str() << std::endl;*/
					auto v = ploc.first->plane().orthogonal_vector();
					auto new_point = CGAL::Polygon_mesh_processing::construct_point(ploc, tm);
					if ((v * (new_point - it->point())) > 0) {
						auto vl = std::sqrt(CGAL::to_double(v.squared_length()));
						// @nb offsetting along plane normal is still necessary even after snapping
						it->point() = new_point + (v / vl) * 1.e-5;
					}
				}
			}
		}
		auto s = std::string("debug-operand-") + std::to_string(NN++) + ".off";
		std::ofstream ofs(s.c_str());
		ofs << shape;
	}

	try {
		if (shape.is_closed() && !CGAL::Polygon_mesh_processing::does_self_intersect(shape)) {
			CGAL::Polygon_mesh_processing::orient_to_bound_a_volume(shape);
		}
		result = mesh_to_nef(shape);
	} catch (CGAL::Failure_exception& e) {
        logger().notice("GEO", 95, e);
        logger().message(ifcopenshell::logger::LOG_ERROR, "GEO", 96, "Could not convert geometry to Nef:", log_reference);
		return false;
	}

	if (proc == PP_SNAP_PLANES_TO_FIRST_OPERAND) {
		std::list<kernel_::Plane_3> planes_fixed;
		std::list<kernel_::Plane_3> temp;
		for (auto& nef : first_operands_nef) {
			// @todo eliminate this copy (= to remove const)
			auto nef_copy = nef;
			auto tree = build_halfspace_tree_decomposed(nef_copy, planes_fixed);
		}
		{
			// @nb we snap internally as well...
			// @todo we can probably eliminate an evaluate() here
			{
				// @todo is it deterministic enough so that rebuilding the same tree is identical/compatible?
				auto tree = build_halfspace_tree_decomposed(result, temp);
				auto pmap = snap_halfspaces(all_operand_planes, 1.e-5);
				result = tree->map(pmap)->evaluate();
			}
			{
				std::list<kernel_::Plane_3> planes;
				auto tree = build_halfspace_tree_decomposed(result, planes);
				auto pmap = snap_halfspaces_2(planes_fixed, planes, 1.e-5);
				result = tree->map(pmap)->evaluate();
			}
		}
	} else if (proc == PP_UNIFY_PLANES_INTERNALLY) {
		std::list<kernel_::Plane_3> planes;
		auto tree = build_halfspace_tree_decomposed(result, planes);
		auto pmap = snap_halfspaces(planes, 1.e-6);
		std::wcout << tree->dump().c_str() << std::endl;
		auto mapped = tree->map(pmap);
		std::wcout << mapped->dump().c_str() << std::endl;

		{
			static int i = 1;
			auto x = (halfspace_tree_nary_branch<kernel_>*)&*tree;
			int j = 0;
			for (auto& a : x->operands_) {
				auto A = a->evaluate();
				cgal_polyhedron p;
				A.convert_to_Polyhedron(p);
				std::string fn = "debug-orig-" + std::to_string(i) + "-" + std::to_string(j++) + ".off";
				std::ofstream(fn.c_str()) << p;
			}
			i++;
		}
		{
			static int i = 1;
			auto x = (halfspace_tree_nary_branch<kernel_>*)&*mapped;
			int j = 0;
			for (auto& a : x->operands_) {
				auto A = a->evaluate();
				cgal_polyhedron p;
				A.convert_to_Polyhedron(p);
				std::string fn = "debug-mapped-" + std::to_string(i) + "-" + std::to_string(j++) + ".off";
				std::ofstream(fn.c_str()) << p;
			}
			i++;
		}

		result = mapped->evaluate();
	}

	if (proc == PP_MINKOWSKY_DILATE && shape.is_closed()) {
		auto precision_cube_ = precision_cube();
		try {
			// @todo don't dilate in 3 dimensions but only in the XY plane, orthogonal to wall axis.
			result = CGAL::minkowski_sum_3(result, precision_cube_);
		} catch (CGAL::Failure_exception& e) {
            logger().notice("GEO", 97, e);
            logger().message(ifcopenshell::logger::LOG_ERROR, "GEO", 98, "Could not dilate boolean operand", log_reference);
			return false;
		}
	}



	/*
	{
		size_t vi = 0;
		static int i = 1;
		std::string fn = "debug-" + std::to_string(i) + "-" + std::to_string(vi) + ".off";
		auto ofs = std::make_unique<std::ofstream>(fn.c_str());
		while (write_to_obj(result, *ofs, vi++)) {
			fn = "debug-" + std::to_string(i++) + "-" + std::to_string(vi) + ".off";
			ofs = std::make_unique<std::ofstream>(fn.c_str());
		}
		i += 1;
	}
	*/

	return true;
}

#endif

bool cgal_kernel::process_as_2d_polygon(const taxonomy::boolean_result::ptr br, std::list<CGAL::Polygon_2<kernel_>>& loops, double& z0, double& z1) {
	// @todo can also be for other boolean operations, just depth/matrix operands are different
	if (br->operation != taxonomy::boolean_result::SUBTRACTION) {
		return false;
	}

	typedef std::pair<Eigen::Matrix4d*, taxonomy::extrusion::ptr> extrusion_pair;
	// @todo delete extrusion_pair.first

	auto& ops = br->children;

	std::vector<extrusion_pair> extrusions;
	std::transform(ops.begin(), ops.end(), std::back_inserter(extrusions), [](taxonomy::ptr op) {
		static std::pair<Eigen::Matrix4d*, taxonomy::extrusion::ptr> nptr = { nullptr, nullptr };
		Eigen::Matrix4d* m4 = nullptr;
		if (auto ex = taxonomy::dcast<taxonomy::extrusion>(op)) {
			return std::make_pair(m4, ex);
		}
		auto cl = taxonomy::dcast<taxonomy::collection>(op);
		if (!cl) return nptr;
		if ((cl)->children.size() != 1) return nptr;
		m4 = new Eigen::Matrix4d(cl->matrix->ccomponents());
		if (cl->children[0]->kind() == taxonomy::COLLECTION) {
			cl = taxonomy::cast<taxonomy::collection>(cl->children[0]);
			if ((cl)->children.size() != 1) {
				delete m4;
				return nptr;
			}
			(*m4) = (*m4) * cl->matrix->ccomponents();
		}
		if (cl->children[0]->kind() != taxonomy::EXTRUSION) {
			delete m4;
			return nptr;
		}
		auto ex = taxonomy::cast<taxonomy::extrusion>(cl->children[0]);
		return std::make_pair(m4, ex);
	});

	if (std::find_if(extrusions.begin(), extrusions.end(), [](extrusion_pair& p) {
		return p.second == nullptr;
	}) != extrusions.end()) {
		return false;
	}

	// op[i].matrix[2,0:3] = <0 0 1>
	Eigen::Vector3d Z(0., 0., 1.);
	if (std::find_if(extrusions.begin(), extrusions.end(), [&Z](extrusion_pair& p) {
		// @todo factor in p.first;
		auto ex = p.second;
		auto& m = ex->matrix->ccomponents();
		return std::abs(1. - std::abs(m.col(2).head<3>().dot(Z))) > 1.e-5;
	}) != extrusions.end()) {
		return false;
	}

	// | op[i].matrix[2,0:3] . op[i].direction | = 1
	if (std::find_if(extrusions.begin(), extrusions.end(), [](extrusion_pair& p) {
		auto ex = p.second;
		auto& d = ex->direction->ccomponents();
		auto& m = ex->matrix->ccomponents();
		return std::abs(1. - std::abs(m.col(2).head<3>().dot(d))) > 1.e-5;
	}) != extrusions.end()) {
		return false;
	}

	// op[0].depth <= op[i..n].depth
	const auto& op_0_depth = extrusions[0].second->depth;
	if (std::find_if(extrusions.begin() + 1, extrusions.end(), [&op_0_depth](extrusion_pair& p) {
		auto ex = p.second;
		return op_0_depth > ex->depth;
	}) != extrusions.end()) {
		return false;
	}

	const auto& op_0_matrix_2_3 = extrusions[0].second->matrix->ccomponents()(2, 3);
	if (std::find_if(extrusions.begin() + 1, extrusions.end(), [&op_0_matrix_2_3](extrusion_pair& p) {
		auto ex = p.second;
		return op_0_matrix_2_3 < ex->matrix->components()(2, 3);
	}) != extrusions.end()) {
		return false;
	}

	std::vector<cgal_wire> wires;
	try {
		std::transform(extrusions.begin(), extrusions.end(), std::back_inserter(wires), [this](extrusion_pair& p) {
			auto ex = p.second;
			auto ex_basis = taxonomy::cast<taxonomy::face>(ex->basis);
			if (ex_basis->children.size() == 1 && ex_basis->children[0]->kind() == taxonomy::LOOP) {
				auto l = (taxonomy::loop::ptr) ex_basis->children[0];
				cgal_wire w;
				cgal_placement trsf;
				convert_placement(ex->matrix, trsf);

				cgal_placement trsf2;
				if (p.first) {
					convert_placement(*p.first, trsf2);
				}

				/*
				std::array<std::array<double, 4>, 4> mat;
				for (int i = 0; i < 4; ++i) {
					for (int j = 0; j < 4; ++j) {
						mat[i][j] = CGAL::to_double(trsf.cartesian(i, j));
					}
				}
				*/

				if (convert(l, w)) {
					for (auto& pt : w) {
						// @todo figure out order.
						pt = pt.transform(trsf);
						if (p.first) {
							pt = pt.transform(trsf2);
						}
					}
					return w;
				}
			}
			throw std::runtime_error("failed to convert to polygon");
		});
	} catch (std::runtime_error&) {
		return false;
	}

	loops.clear();
	std::transform(wires.begin(), wires.end(), std::back_inserter(loops), wire_to_polygon_2);

	auto& op_0_matrix = extrusions[0].second->matrix->ccomponents();
	Eigen::Vector4d op_0_dir;
	op_0_dir << extrusions[0].second->direction->ccomponents(), 0;
	op_0_dir = op_0_matrix * op_0_dir;
	z0 = op_0_matrix_2_3;
	z1 = z0 + extrusions[0].second->depth * op_0_dir(2);

	if (z1 < z0) {
		std::swap(z0, z1);
	}

	return true;
}

#include <CGAL/Polygon_mesh_processing/measure.h>

namespace {
	bool orthogonal_edge_length(const cgal_polyhedron& shape, const cgal_direction& face_normal, std::pair<kernel_::FT, kernel_::FT>& distances) {
		static double inf = 1.e9; // std::numeric_limits<double>::infinity();

		std::vector<double> lengths;

		distances = { +inf, -inf };

		for (const auto& e : edges(shape)) {
			const auto& p0 = e.halfedge()->vertex()->point();
			const auto& p1 = e.halfedge()->next()->vertex()->point();
			auto p01 = p1 - p0;
			auto p01_length = std::sqrt(CGAL::to_double(p01.squared_length()));
			p01 /= p01_length;
			auto dot = std::abs(CGAL::to_double(p01 * face_normal));
			if (dot > 1e-5) {
				if (dot < 0.9999) {
					return false;
				} else {
					lengths.push_back(p01_length);
					auto v = (p0 - CGAL::ORIGIN) * face_normal;
					if (v < distances.first) {
						distances.first = v;
					}
					if (v > distances.second) {
						distances.second = v;
					}
					v = (p1 - CGAL::ORIGIN) * face_normal;
					if (v < distances.first) {
						distances.first = v;
					}
					if (v > distances.second) {
						distances.second = v;
					}
				}
			}
		}

		std::sort(lengths.begin(), lengths.end());
		auto edge_len_diff = lengths.back() - lengths.front();

		std::wcout << "edge_len_diff " << edge_len_diff << std::endl;

		if (edge_len_diff > 1e-5) {
			return false;
		}

		return true;
	}
}

bool cgal_kernel::process_as_2d_polygon(const std::list<std::list<std::pair<express::base, cgal_polyhedron>>>& operands, std::list<CGAL::Polygon_2<kernel_>>&, double&, double&) {
	if (operands.front().size() != 1) {
		return false;
	}
	auto& first_op = operands.front().front().second;

	cgal_polyhedron::Facet_handle largest_face;
	kernel_::FT largest_area = 0;

	for (auto& f : faces(first_op)) {
		auto area = CGAL::Polygon_mesh_processing::face_area(f, first_op);
		if (area > largest_area) {
			largest_area = area;
			largest_face = f;
		}
	}

	// @todo adapt newell() to work on facet circulator as well
	std::vector<cgal_point> f_points;
	CGAL::Polyhedron_3<kernel_>::Halfedge_around_facet_const_circulator current_halfedge = largest_face->facet_begin();
	do {
		f_points.push_back(current_halfedge->vertex()->point());
		++current_halfedge;
	} while (current_halfedge != largest_face->facet_begin());

	auto fnorm = newell(f_points);
	fnorm /= std::sqrt(CGAL::to_double(fnorm.squared_length()));

	std::pair<kernel_::FT, kernel_::FT> operand_1_distance_along_normal;

	if (!orthogonal_edge_length(first_op, fnorm, operand_1_distance_along_normal)) {
		return false;
	}

	for (auto it = ++operands.begin(); it != operands.end(); ++it) {
		for (auto jt = it->begin(); jt != it->end(); ++jt) {
			auto& nth_op = jt->second;
			std::pair<kernel_::FT, kernel_::FT> operand_n_distance_along_normal;
			if (!orthogonal_edge_length(nth_op, fnorm, operand_n_distance_along_normal)) {
				return false;
			}

			std::wcout << CGAL::to_double(operand_n_distance_along_normal.first) << std::endl;
			std::wcout << CGAL::to_double(operand_n_distance_along_normal.second) << std::endl;
			std::wcout << CGAL::to_double(operand_1_distance_along_normal.first) << std::endl;
			std::wcout << CGAL::to_double(operand_1_distance_along_normal.second) << std::endl;

			if (operand_n_distance_along_normal.first > operand_1_distance_along_normal.first ||
				operand_n_distance_along_normal.second < operand_1_distance_along_normal.second) {
				return false;
			}
		}
	}

	std::wcout << "Process as 2D!!!" << std::endl;

	return true;
}

namespace {
	template <typename It, typename Fn>
	void project_onto_plane(const taxonomy::plane& p, It i, It j, Fn fn) {
		auto mi = p.matrix->ccomponents().inverse();
		Eigen::Vector4d v;
		std::for_each(i, j, [&mi, &v, &fn](const cgal_polyhedron& shp) {
			for (auto& vv : vertices(shp)) {
				auto& p = vv->point();
				v = Eigen::Vector4d(CGAL::to_double(p.cartesian(0)),
					CGAL::to_double(p.cartesian(1)),
					CGAL::to_double(p.cartesian(2)),
					1.);
				v = mi * v;
				fn(v.head<3>());
			}
		});
	}
}

bool cgal_kernel::convert_impl(const taxonomy::boolean_result::ptr br, std::vector<conversion_result>& results) {
	double z0, z1;
	std::list<CGAL::Polygon_2<kernel_>> loops;

	if (process_as_2d_polygon(br, loops, z0, z1)) {
		taxonomy::style::ptr first_item_style = nullptr;
		{
			auto gi = br->children[0];
			while (gi) {
				if (gi->surface_style) {
					first_item_style = gi->surface_style;
					break;
				}
				auto ci = taxonomy::dcast<taxonomy::collection>(gi);
				if (ci && ci->children.size() == 1) {
					gi = ci->children[0];
				} else {
					break;
				}
			}
		}

		std::list<CGAL::Polygon_with_holes_2<kernel_>> pwhs;

		auto it = loops.begin();
		const auto& p = *it;

		CGAL::Polygon_with_holes_2<kernel_> pwh(p, ++it, loops.end());
		CGAL::Gps_segment_traits_2<kernel_> traits;
		if (!CGAL::are_holes_and_boundary_pairwise_disjoint(pwh, traits)) {
#ifdef IFOPSH_SIMPLE_KERNEL
            throw std::runtime_error("Holes are not disjoint - use a different geometry kernel");
#else
			// this is very slow.
			// the check is also slow...

			// It is enabled because in case of overlapping openings the
			// even-odd fill rule will result in incorrect results.
			// See for example the Duplex model roof.

			logger().notice("GEO", 101, "Holes are not disjoint");

			CGAL::Polygon_set_2<kernel_> result;
			auto loop_it = loops.begin();
			result.insert(*loop_it++);
			for (; loop_it != loops.end(); ++loop_it) {
				result.difference(*loop_it);
			}
			result.polygons_with_holes(std::back_inserter(pwhs));
#endif
		} else {
			pwhs.push_back(pwh);
		}

#if 0
		CGAL::Polygon_vertical_decomposition_2<kernel_> decompositor;
#else
		CGAL::Polygon_triangulation_decomposition_2<kernel_> decompositor;
#endif

		std::list<CGAL::Polygon_2<kernel_>> decom_polies;
		for (auto& polygon_with_holes : pwhs) {
			decompositor(polygon_with_holes, std::back_inserter(decom_polies));
		}

		std::transform(decom_polies.begin(), decom_polies.end(), std::back_inserter(results), [this, &br, &z0, &z1, &first_item_style](const CGAL::Polygon_2<kernel_>& p2) {
			cgal_face f;
			std::transform(
				p2.vertices_begin(),
				p2.vertices_end(),
				std::back_inserter(f.outer),
				[](const CGAL::Point_2<kernel_>& p) {
				return CGAL::Point_3<kernel_>(p.cartesian(0), p.cartesian(1), 0);
			}
			);

			cgal_polyhedron shp;
			auto d = taxonomy::make<taxonomy::direction3>(0, 0, 1);
			process_extrusion(f, d, z1 - z0, shp);

			for (auto it = shp.vertices_begin(); it != shp.vertices_end(); ++it) {
				auto p = it->point();
				it->point() = cgal_point(p.cartesian(0), p.cartesian(1), p.cartesian(2) + z0);
			}

			return conversion_result(
				br->instance.id(),
				br->matrix,
				new cgal_shape(shp),
				br->surface_style ? br->surface_style : first_item_style
			);
		});

		logger().notice("GEO", 102, "Processed boolean operation as 2d arrangement");

		return true;

	}


#ifdef IFOPSH_SIMPLE_KERNEL
	return false;
#else
	bool first = true;


	taxonomy::style::ptr first_item_style = nullptr;

	std::list<std::pair<express::base, std::list<cgal_polyhedron>>> operands;

	for (auto& c : br->children) {
		// abstract_kernel::convert(c, results);
		// continue;

		std::vector<conversion_result> cr;

		operands.emplace_back();
		operands.back().first = c->instance;

		if (c->kind() == taxonomy::SOLID && c->instance.declaration().is("IfcHalfSpaceSolid") && !first) {
			auto face = taxonomy::cast<taxonomy::solid>(c)->children[0]->children[0];

			if (face->basis == nullptr || face->basis->kind() != taxonomy::PLANE) {
				return false;
			}

			static double inf = 1.e9; //  std::numeric_limits<double>::infinity();
			static double eps = 1.e-5;

			double uvw_min[3] = { +inf, +inf, +inf };
			double uvw_max[3] = { -inf, -inf, -inf };
			auto& p = *taxonomy::cast<taxonomy::plane>(face->basis);
			project_onto_plane(p,
				operands.front().second.begin(),
				operands.front().second.end(),
				[&uvw_min, &uvw_max](const Eigen::Vector3d& p) {
				for (int i = 0; i < 3; ++i) {
					if (p(i) < uvw_min[i]) {
						uvw_min[i] = p(i);
					}
					if (p(i) > uvw_max[i]) {
						uvw_max[i] = p(i);
					}
				}
			});

			double wmin, wmax;
			if (face->orientation.value_or(false)) {
				wmin = 0.;
				wmax = uvw_max[2] + eps;
			} else {
				wmin = uvw_min[2] - eps;
				wmax = 0.;
			}

			kernel_::Point_3 lower(uvw_min[0] - eps, uvw_min[1] - eps, wmin);
			kernel_::Point_3 upper(uvw_max[0] + eps, uvw_max[1] + eps, wmax);
			cgal_polyhedron box = utils::create_cube(lower, upper);
			cgal_placement pl;
			convert_placement(p.matrix, pl);
			for (auto& v : vertices(box)) {
				v->point() = v->point().transform(pl);
			}

			if (!face->children.empty()) {
				std::list<cgal_face> fs;
				if (!convert(face, fs) || fs.size() != 1) {
					return false;
				}

				auto& w = fs.front().outer;
				CGAL::Polygon_2<kernel_> ps;
				for (auto& wire_point : w) {
					ps.push_back({ wire_point.x(), wire_point.y() });
				}
				if (!ps.is_simple()) {
                    logger().warning("GEO", 103, "Polygonal boundary not simple", face->children[0]->instance);
					continue;
				}

				// static
				auto z = taxonomy::make<taxonomy::direction3>(0, 0, 1);
				cgal_polyhedron poly;
				process_extrusion(fs.front(), z, 200, poly);
				for (auto& v : vertices(poly)) {
					v->point() = kernel_::Point_3(
						v->point().cartesian(0),
						v->point().cartesian(1),
						v->point().cartesian(2) - 100
					);
				};
				cgal_placement trsf;
				convert_placement(face->matrix, trsf);
				for (auto& v : vertices(poly)) {
					v->point() = v->point().transform(trsf);
				}
				cgal_polyhedron intersection_poly;
				if (!boolean_operation({ { c->instance, { poly } }, { c->instance, { box } } },
					taxonomy::boolean_result::INTERSECTION, intersection_poly)) {
					return false;
				}
				operands.back().second.push_back(intersection_poly);
			} else {
				operands.back().second.push_back(box);
			}

			continue;
		}

		abstract_kernel::convert(c, cr);

		if (first && br->operation == taxonomy::boolean_result::SUBTRACTION) {
			first_item_style = c->surface_style;
			if (!first_item_style && c->kind() == taxonomy::COLLECTION) {
				// @todo recursively right?
				first_item_style = taxonomy::cast<taxonomy::collection>(c)->children[0]->surface_style;
			}
		}

		for (auto it = cr.begin(); it != cr.end(); ++it) {
			cgal_polyhedron entity_shape_unlocated = *std::static_pointer_cast<cgal_shape>(it->shape());
			cgal_polyhedron entity_shape(entity_shape_unlocated);
			if (!it->placement()->is_identity()) {
				cgal_placement trsf;
				convert_placement(it->placement(), trsf);
				for (auto &vertex : vertices(entity_shape)) {
					vertex->point() = vertex->point().transform(trsf);
				}
			}
			operands.back().second.push_back(entity_shape);
		}

		first = false;
	}

	/*
	for (auto& li : operands) {
		for (auto& s : li.second) {
			results.emplace_back(conversion_result(
				br->instance.data().id(),
				br->matrix,
				new cgal_shape(s),
				br->surface_style ? br->surface_style : first_item_style
			));
		}
	}
	return true;
	*/

	/*
	// Another check in case operands are not extrusion is not fully implemented yet.
	if (process_as_2d_polygon(operands, loops, z0, z1)) {
		return true;
	}
	*/

	/*
	// debugging trick
	for (auto& p : operands) {
		for (auto& s : p.second) {
			results.emplace_back(conversion_result(
				br->instance.data().id(),
				br->matrix,
				new cgal_shape(s),
				br->surface_style ? br->surface_style : first_item_style
			));
		}
	}
	return true;
	*/

	cgal_polyhedron a_poly;
	if (!boolean_operation(operands, br->operation, a_poly)) {
		return false;
	}

	results.emplace_back(conversion_result(
		br->instance.id(),
		br->matrix,
		new cgal_shape(a_poly),
		br->surface_style ? br->surface_style : first_item_style
	));
	return true;

#endif
}

polyhedron_builder::polyhedron_builder(std::list<cgal_face>* face_list, logger& logger) : face_list(face_list), logger_(logger) {
}

#include <CGAL/Polygon_mesh_processing/orient_polygon_soup.h>
// @todo shouldn't we just always use polygon_soup_to_polygon_mesh instead of the incremental builder?
#include <CGAL/Polygon_mesh_processing/polygon_soup_to_polygon_mesh.h>

namespace {
	// orient_to_bound_a_volume() requires a triangle mesh. On polygonal faces
	// it judges the whole mesh by a single corner of one face, and turns a
	// correctly oriented mesh inside out when that corner is reflex or
	// collinear, as on the caps of an extruded concave profile. The
	// orientation is therefore decided on a triangulated copy and carried back
	// to the polygonal mesh, which keeps its faces and original edges.
	void orient_polygon_mesh_to_bound_a_volume(cgal_polyhedron& mesh) {
		namespace PMP = CGAL::Polygon_mesh_processing;
		if (CGAL::is_triangle_mesh(mesh)) {
			PMP::orient_to_bound_a_volume(mesh);
			return;
		}
		cgal_polyhedron triangulated(mesh);
		if (!PMP::triangulate_faces(triangulated)) {
			// A face that cannot be triangulated leaves no triangle mesh to decide on.
			return;
		}
		PMP::orient_to_bound_a_volume(triangulated);

		// Copying a polyhedron keeps its halfedges in order and triangulating
		// only appends new ones, so the n-th halfedge of the copy is the n-th
		// halfedge of the mesh. Reversing a face swaps the ends of its
		// halfedges, so a face whose halfedge points at the other end in the
		// copy has been reversed there. Should the halfedges not line up
		// after all, the oriented triangulated copy is the result.
		std::vector<cgal_polyhedron::Facet_handle> reversed;
		auto t = triangulated.halfedges_begin();
		for (auto h = mesh.halfedges_begin(); h != mesh.halfedges_end(); ++h, ++t) {
			if (t == triangulated.halfedges_end()) {
				mesh = triangulated;
				return;
			}
			const auto& from = h->opposite()->vertex()->point();
			const auto& to = h->vertex()->point();
			const bool same = t->vertex()->point() == to && t->opposite()->vertex()->point() == from;
			const bool swapped = t->vertex()->point() == from && t->opposite()->vertex()->point() == to;
			if (!same && !swapped) {
				mesh = triangulated;
				return;
			}
			if (swapped && !same && !h->is_border() && h->facet()->halfedge() == h) {
				reversed.push_back(h->facet());
			}
		}
		// orient_to_bound_a_volume() reverses whole connected components, so
		// these faces make up whole components of the mesh too.
		if (!reversed.empty()) {
			PMP::reverse_face_orientations(reversed, mesh);
		}
	}
}

void polyhedron_builder::operator()(CGAL::Polyhedron_3<kernel_>::HalfedgeDS &hds) {
	// std::list<kernel_::Point_3> points;
	std::map<kernel_::Point_3, size_t> points;
	std::vector<std::vector<std::size_t>> facet_vertices;
	facet_vertices.reserve(face_list->size());
	CGAL::Polyhedron_incremental_builder_3<CGAL::Polyhedron_3<kernel_>::HalfedgeDS> builder(hds, true);
	std::list<kernel_::Point_3> unique_points;

	for (auto &face : *face_list) {

		if (face.inner.empty()) {

			facet_vertices.emplace_back();

			for (auto &point : face.outer) {
				auto p = points.insert({ point, points.size() });
				if (p.second) {
					unique_points.push_back(point);
				}
				facet_vertices.back().push_back(p.first->second);
			}

		} else {

			std::map<kernel_::Point_2, size_t> points_2d;
			CGAL::Polygon_with_holes_2<kernel_> pwh;
			CGAL::Aff_transformation_3<kernel_> place;
			face_to_poly_with_holes(face, pwh, place);

			// we assume the pwh constructor leaves points in order
			// wouldn't it be nice to have the equivalent of Python's zip()
			{
				auto it = pwh.outer_boundary().vertices_begin();
				auto jt = face.outer.begin();
				for (; it != pwh.outer_boundary().vertices_end(); ++it, ++jt) {
					auto p = points.insert({ *jt, points.size() });
					if (p.second) {
						unique_points.push_back(*jt);
					}
					points_2d.insert({ *it, p.first->second });
				}
			}
			auto it = pwh.holes_begin();
			auto kt = face.inner.begin();
			for (; it != pwh.holes_end(); ++it, ++kt) {
				auto jt = it->vertices_begin();
				auto lt = kt->begin();
				for (; jt != it->vertices_end(); ++jt, ++lt) {
					auto p = points.insert({ *lt, points.size() });
					if (p.second) {
						unique_points.push_back(*lt);
					}
					points_2d.insert({ *jt, p.first->second });
				}
			}

			CGAL::Polygon_triangulation_decomposition_2<kernel_> decompositor;
			std::list<CGAL::Polygon_2<kernel_>> decom_polies;
			decompositor(pwh, std::back_inserter(decom_polies));

			for (auto& decomposed_polygon : decom_polies) {
				facet_vertices.emplace_back();
				for (auto vertex_it = decomposed_polygon.vertices_begin(); vertex_it != decomposed_polygon.vertices_end(); ++vertex_it) {
					auto pit = points_2d.find(*vertex_it);
					if (pit == points_2d.end()) {
						// Likely there are intersections in the polygonal boundaries.
						// For now let's just skip over the triangle. We can also use
						// the Aff_transformation_3 stored in place to convert the 2d
						// coords back to 3d.
						ifcopenshell::logger::root().warning("Ignoring triangulated facet with novel point likely due to self-intersections");
                        logger_.warning("GEO", 105, "Ignoring triangulated facet with novel point likely due to self-intersections");
						facet_vertices.erase(facet_vertices.end() - 1);
						break;
					}
					facet_vertices.back().push_back(pit->second);
				}
			}
		}
	}

	/*
	// We don't do this ourselves anymore, but defer this to is_polygon_soup_a_polygon_mesh()
	bool valid_orientation = true;
	std::set<std::pair<size_t, size_t>> added_edges;
	for (size_t fi = 0; fi < facet_vertices.size(); ++fi) {
		auto& f = facet_vertices[fi];
		for (size_t i = 0; i < f.size(); ++i) {
			auto p = std::pair<size_t, size_t>(f[i], f[(i + 1) % f.size()]);
			if (added_edges.find(p) != added_edges.end()) {
				valid_orientation = false;
				break;
			}
			added_edges.insert(p);
		}
		if (!valid_orientation) {
			break;
		}
	}
	*/

	// if (!valid_orientation) {
	from_soup.emplace();



	// @todo ugh
	std::vector<kernel_::Point_3> unique_points_as_vector(unique_points.begin(), unique_points.end());

	if (!CGAL::Polygon_mesh_processing::is_polygon_soup_a_polygon_mesh(facet_vertices)) {
		// @todo seems to return false now, almost always?
		// ifcopenshell::logger::root().warning("Reoriented polygonal surface");
		CGAL::Polygon_mesh_processing::orient_polygon_soup(unique_points_as_vector, facet_vertices);
	}
	CGAL::Polygon_mesh_processing::polygon_soup_to_polygon_mesh(unique_points_as_vector, facet_vertices, *from_soup);

	if (CGAL::is_closed(*from_soup)) {
		orient_polygon_mesh_to_bound_a_volume(*from_soup);
	}

	return;
	// }
/*
	std::vector<size_t> facet_indices_to_delete;
	std::set<std::pair<size_t, size_t>> added_edges;
	for (size_t fi = 0; fi < facet_vertices.size(); ++fi) {
		auto& f = facet_vertices[fi];
		bool reoriented = false, valid = true;

	check_edge_existence:
		for (size_t i = 0; i < f.size(); ++i) {
			auto p = std::pair<size_t, size_t>(f[i], f[(i + 1) % f.size()]);
			if (added_edges.find(p) != added_edges.end()) {
				if (reoriented) {
					facet_indices_to_delete.push_back(fi);
					ifcopenshell::logger::root().notice("Removed facet");
					valid = false;
					break;
				} else {
					std::reverse(f.begin(), f.end());
					ifcopenshell::logger::root().notice("Reversed facet");
					reoriented = true;
					goto check_edge_existence;
				}
			}
		}
		if (valid) {
			for (size_t i = 0; i < f.size(); ++i) {
				auto p = std::pair<size_t, size_t>(f[i], f[(i + 1) % f.size()]);
				added_edges.insert(p);
			}
		}
	}

	std::reverse(facet_indices_to_delete.begin(), facet_indices_to_delete.end());
	for (auto& fi : facet_indices_to_delete) {
		facet_vertices.erase(facet_vertices.begin() + fi);
	}
*/

/*
// We just always use polygon_soup_to_polygon_mesh() to now.
// @todo figure out the downsides of this approach.

builder.begin_surface(points.size(), facet_vertices.size()); // , 0, CGAL::Polyhedron_incremental_builder_3<CGAL::Polyhedron_3<kernel_>::HalfedgeDS>::ABSOLUTE_INDEXING);

for (auto& point : unique_points) {
	builder.add_vertex(point);
}

for (auto &facet : facet_vertices) {
	builder.begin_facet();
	//      std::cout << "Adding facet ";
	for (auto &vertex : facet) {
		//        std::cout << vertex << " ";
		builder.add_vertex_to_facet(vertex);
	}
	//      std::cout << std::endl;
	builder.end_facet();
}

builder.end_surface();
*/
}
