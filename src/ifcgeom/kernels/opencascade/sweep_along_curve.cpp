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

#include "opencascade_kernel.h"
#include "base_utils.h"
#include "wire_utils.h"

#include <algorithm>

#include <BRepOffsetAPI_MakePipeShell.hxx>
#include <Geom_Plane.hxx>
#include <ShapeAnalysis_Surface.hxx>
#include <BRepBuilderAPI_Transform.hxx>
#include <ShapeFix_Edge.hxx>
#include <BRepBuilderAPI_MakeFace.hxx>
#include <TopExp.hxx>
#include <Geom_Circle.hxx>
#include <BRepBuilderAPI_MakeSolid.hxx>
#include <BRepBuilderAPI_MakePolygon.hxx>

using namespace ifcopenshell::geom;
using namespace ifcopenshell::geom::kernels;
using namespace ifcopenshell::geom::util;

namespace {
	bool wire_is_c1_continuous(const TopoDS_Wire& w, double tol) {
		// NB Note that c0 continuity is NOT checked!

		NCollection_IndexedDataMap<TopoDS_Shape, NCollection_List<TopoDS_Shape>, TopTools_ShapeMapHasher> map;
		TopExp::MapShapesAndAncestors(w, TopAbs_VERTEX, TopAbs_EDGE, map);
		for (int i = 1; i <= map.Extent(); ++i) {
			const auto& li = map.FindFromIndex(i);
			if (li.Extent() == 2) {
				const TopoDS_Vertex& v = TopoDS::Vertex(map.FindKey(i));

				const TopoDS_Edge& e0 = TopoDS::Edge(li.First());
				const TopoDS_Edge& e1 = TopoDS::Edge(li.Last());

				double u0 = BRep_Tool::Parameter(v, e0);
				double u1 = BRep_Tool::Parameter(v, e1);

				double _, __;
				Handle(Geom_Curve) c0 = BRep_Tool::Curve(e0, _, __);
				Handle(Geom_Curve) c1 = BRep_Tool::Curve(e1, _, __);

				gp_Pnt p;
				gp_Vec v0, v1;
				c0->D1(u0, p, v0);
				c1->D1(u1, p, v1);

				if (std::acos(std::min(1., std::abs(v0.Normalized().Dot(v1.Normalized())))) > tol) {
					return false;
				}
			}
		}
		return true;
	}

	// Straight directrix segments meeting below this angle polygonise a curve rather than
	// turn a corner. BRepFill_PipeShell mitres every kink and on chords of a few
	// millimetres the trims fail (#435), so such a directrix is swept as a polyhedron.
	const double tessellation_kink = 0.1;

	bool has_tessellation_kinks(const taxonomy::loop::ptr& loop) {
		auto straight = [](const taxonomy::edge::ptr& e) {
			return !e->basis || e->basis->kind() == taxonomy::LINE;
		};
		auto tangent = [](const taxonomy::edge::ptr& e, Eigen::Vector3d& t) {
			auto a = std::get_if<taxonomy::point3::ptr>(&e->start);
			auto b = std::get_if<taxonomy::point3::ptr>(&e->end);
			if (!a || !b) {
				return false;
			}
			t = (*b)->ccomponents() - (*a)->ccomponents();
			return t.norm() > 0.;
		};
		const auto& edges = loop->children;
		const size_t corners = edges.size() - (loop->closed.value_or(false) ? 0 : 1);
		for (size_t k = 0; k < corners; ++k) {
			const auto& e0 = edges[k];
			const auto& e1 = edges[(k + 1) % edges.size()];
			Eigen::Vector3d t0, t1;
			if (!straight(e0) || !straight(e1) || !tangent(e0, t0) || !tangent(e1, t1)) {
				continue;
			}
			const double angle = std::acos(std::clamp(t0.normalized().dot(t1.normalized()), -1., 1.));
			if (angle > 1.e-9 && angle < tessellation_kink) {
				return true;
			}
		}
		return false;
	}

	bool contains_circular_segments(const TopoDS_Wire& w) {
		for (TopoDS_Iterator it(w); it.More(); it.Next()) {
			const auto& e = TopoDS::Edge(it.Value());
			double _, __;
			auto crv = BRep_Tool::Curve(e, _, __);
			if (crv && crv->DynamicType() == STANDARD_TYPE(Geom_Circle)) {
				return true;
			}
		}
		return false;
	}

}

bool open_cascade_kernel::convert(const taxonomy::sweep_along_curve::ptr scs, TopoDS_Shape& result) {
    using namespace ifcopenshell::geom;

	bool applied_temporary_offset = false;
	Eigen::Vector3d mean;

	auto curve = scs->curve;

	if (auto directrix = std::dynamic_pointer_cast<taxonomy::loop>(curve); directrix && has_tessellation_kinks(directrix)) {
		try {
			auto shell = scs->to_polyhedron(settings_);
			logger_.warning("GEO", 259, "Sweeping a tessellated directrix as a polyhedron", scs->instance);
			return convert(shell, result);
		} catch (const std::exception& e) {
			logger_.warning("GEO", 260, std::string("Tessellated directrix not swept as a polyhedron: ") + e.what(), scs->instance);
		}
	}

	// Apply temporary offset if the geometry is far away from origin
	// Re: https://github.com/IfcOpenShell/IfcOpenShell/issues/7408
	// The norm2 that used as a treshold is actually really small though
    // is this a coincedence that it solves the problem in this one test case?
	if (curve->kind() == taxonomy::LOOP && std::dynamic_pointer_cast<taxonomy::loop>(curve)->is_polyhedron()) {
        Eigen::Vector3d sum = Eigen::Vector3d::Zero();
        size_t count = 0;

        visit_2<taxonomy::point3, taxonomy::loop>(std::dynamic_pointer_cast<taxonomy::loop>(curve), [&](const taxonomy::point3::ptr& p) {
            const Eigen::Vector3d& coords = p->ccomponents();

            sum += coords;
            ++count;
        });

        mean = (count > 0) ? (sum / static_cast<double>(count)).eval() : Eigen::Vector3d::Zero().eval();

        if (mean.norm() > 1.e2) {
            curve = taxonomy::loop::ptr((taxonomy::loop*)scs->curve->clone_());
            applied_temporary_offset = true;
            std::set<taxonomy::point3::ptr> unique_points;
            for (auto& e : std::dynamic_pointer_cast<taxonomy::loop>(curve)->children) {
                auto* a = std::get_if<taxonomy::point3::ptr>(&e->start);
                auto* b = std::get_if<taxonomy::point3::ptr>(&e->end);
                if (a) {
                    unique_points.insert(*a);
                }
                if (b) {
                    unique_points.insert(*b);
                }
            }
            for (auto& p : unique_points) {
                p->components() -= mean;
            }
        }
    }

	// Build the wire from curve, which is the directrix offset toward the origin
	// when applied_temporary_offset is set. Using scs->curve here left the wire
	// far from the origin yet still translated the result back by +mean, which
	// misplaced sweeps far from the origin (#4848). When no offset is applied
	// curve aliases scs->curve, so near-origin geometry is unaffected.
	auto w = convert_curve(curve);
	if (w.index() != 2) {
		logger_.error("UNS", 9, "Unsupported directrix");
		return false;
	}
	TopoDS_Shape face_;
	convert(taxonomy::cast<taxonomy::face>(scs->basis), face_);
	TopoDS_Face face;
	if (face_.ShapeType() == TopAbs_FACE) {
		face = TopoDS::Face(face_);
	} else if (face_.ShapeType() == TopAbs_WIRE) {
		wire_tolerance_settings settings{
			!settings_.get<settings::NoWireIntersectionCheck>().get(),
			!settings_.get<settings::NoWireIntersectionTolerance>().get(),
			0.,
			settings_.get<settings::Precision>().get()
		};
		if (!ifcopenshell::geom::util::convert_wire_to_face(TopoDS::Wire(face_), face, settings)) {
			return false;
		}
	} else {
		return false;
	}

	Handle(Geom_Surface) surface;
	if (scs->surface) {
		surface = convert_surface(scs->surface);
	}

	gp_Trsf directrix;
	TopoDS_Wire wire = std::get<TopoDS_Wire>(w);
	const bool has_circular_segments = contains_circular_segments(wire);
	const bool is_c1_continuous = wire_is_c1_continuous(wire, 1.e-2);
	// BRepOffsetAPI_MakePipeShell in RightCorner mode mitres two cylinders
	// exactly, but trimming a torus against a cylinder goes through a numeric
	// surface intersection that can fail silently, leaving the swept faces
	// extended past the corner and untrimmed. Sweeping the tessellated
	// directrix instead turns every corner into a cylinder-cylinder corner.
	if (has_circular_segments && !is_c1_continuous) {
		if (auto l = std::dynamic_pointer_cast<taxonomy::loop>(curve)) {
			auto polygon = l->to_polygon(settings_);
			const bool closed = polygon.size() > 2 && (polygon.front().ccomponents() - polygon.back().ccomponents()).norm() < settings_.get<settings::Precision>().get();
			if (closed) {
				polygon.pop_back();
			}
			BRepBuilderAPI_MakePolygon mp;
			for (const auto& p : polygon) {
				mp.Add(convert_xyz<gp_Pnt>(p));
			}
			if (closed) {
				mp.Close();
			}
			if (mp.IsDone()) {
				wire = mp.Wire();
				logger_.message(ifcopenshell::logger::LOG_NOTICE, "GEO", 328, "Directrix with circular segments is not tangent continuous, circular segments approximated by chords", scs->instance);
			}
		}
	}
    TopoDS_Vertex first_vertex, last_vertex;
    TopExp::Vertices(wire, first_vertex, last_vertex);
    const bool closed_directrix = !first_vertex.IsNull() && first_vertex.IsSame(last_vertex);

	const bool is_plane = surface && surface->DynamicType() == STANDARD_TYPE(Geom_Plane);

	gp_Pln pln;
	gp_Pnt directrix_origin;
	gp_Vec directrix_tangent;
	bool directrix_on_plane = is_plane;

	if (is_plane) {
		pln = Handle(Geom_Plane)::DownCast(surface)->Pln();
		// As per Informal propositions 2: The Directrix shall lie on the ReferenceSurface.
		// This is not always the case with the test files in the repository. I am not sure
		// how to deal with this and whether my interpretation of the propositions is
		// correct. However, if it has been asserted that the vertices of the directrix do
		// not conform to the ReferenceSurface, the ReferenceSurface is ignored.
		{
			for (TopExp_Explorer exp(wire, TopAbs_VERTEX); exp.More(); exp.Next()) {
				if (pln.Distance(BRep_Tool::Pnt(TopoDS::Vertex(exp.Current()))) > ALMOST_ZERO) {
					directrix_on_plane = false;
					logger_.message(ifcopenshell::logger::LOG_WARNING, "GEO", 202, "The Directrix does not lie on the ReferenceSurface", scs->instance);
					break;
				}
			}
		}
	}

	{
		TopoDS_Vertex v0, v1;
		TopExp::Vertices(wire, v0, v1);
        NCollection_IndexedDataMap<TopoDS_Shape, NCollection_List<TopoDS_Shape>, TopTools_ShapeMapHasher> m;
		TopExp::MapShapesAndAncestors(wire, TopAbs_VERTEX, TopAbs_EDGE, m);
		const TopoDS_Edge& edge = TopoDS::Edge(m.FindFromKey(v0).First());
		double u0, u1;
		Handle(Geom_Curve) crv = BRep_Tool::Curve(edge, u0, u1);
        const bool reversed = edge.Orientation() == TopAbs_REVERSED;
        crv->D1(reversed ? u1 : u0, directrix_origin, directrix_tangent);
        if (reversed) {
            directrix_tangent.Reverse();
        }
	}

	if (is_plane && pln.Axis().Direction().IsNormal(directrix_tangent, 1.e-5) && directrix_on_plane) {
		directrix.SetTransformation(gp_Ax3(directrix_origin, directrix_tangent, pln.Axis().Direction()), gp::XOY());
	} else if (!is_plane && surface) {
		ShapeAnalysis_Surface sas(surface);
		auto pnt2d = sas.ValueOfUV(directrix_origin, settings_.get<settings::Precision>().get());
		// @todo should we revisit this pre 0.7 code wrt orientation?
		/*
		BRepGProp_Face prop(surface_face);
		gp_Pnt _;
		gp_Vec surface_normal;
		prop.Normal(pnt2d.X(), pnt2d.Y(), _, surface_normal);
		*/
		gp_Pnt _;
		gp_Vec surface_normal_u, surface_normal_v;
		surface->D1(pnt2d.X(), pnt2d.Y(), _, surface_normal_u, surface_normal_v);
		// @todo check order
		auto surface_normal = surface_normal_u.Crossed(surface_normal_v);
		directrix.SetTransformation(gp_Ax3(directrix_origin, directrix_tangent, surface_normal), gp::XOY());
	} else {
		directrix.SetTransformation(gp_Ax3(directrix_origin, directrix_tangent), gp::XOY());
	}
	face = TopoDS::Face(BRepBuilderAPI_Transform(face, directrix));

	TopoDS_Face surface_face;
	if (surface) {
		surface_face = BRepBuilderAPI_MakeFace(surface, settings_.get<settings::Precision>().get()).Face();
	}

	if (!is_plane && surface) {
		TopExp_Explorer exp(wire, TopAbs_EDGE);
		for (; exp.More(); exp.Next()) {
			ShapeFix_Edge sfe;
			sfe.FixAddPCurve(TopoDS::Edge(exp.Current()), surface_face, false, settings_.get<settings::Precision>().get());
		}
	}

	BRep_Builder BB;
	TopoDS_Shell comp;
	BB.MakeShell(comp);

	// NB: Note that StartParam and EndParam param are ignored and the assumption is
	// made that the parametric range over which to be swept matches the IfcCurve in
	// its entirety.

	// BRepOffsetAPI_MakePipeShell does not support FACE, so we need to manually iterate
	// over the wires, first processing the outer, then inner. Where the cap face is
	// constructed using MakeFace.

	auto outer = BRepTools::OuterWire(face);
	std::unique_ptr<BRepBuilderAPI_MakeFace> mf0, mf1;
	TopoDS_Face f0, f1;

	for (int i = 0; i < 2; ++i) {
		for (TopExp_Explorer exp(face, TopAbs_WIRE); exp.More(); exp.Next()) {
			const auto& section = TopoDS::Wire(exp.Current());
			if (section.IsSame(outer) != (i == 0)) {
				continue;
			}

			BRepOffsetAPI_MakePipeShell builder(wire);
			builder.Add(section);
            builder.SetTransitionMode(has_circular_segments && is_c1_continuous ? BRepBuilderAPI_Transformed : BRepBuilderAPI_RightCorner);
			if (directrix_on_plane) {
				builder.SetMode(pln.Axis().Direction());
			} else if (!is_plane) {
				builder.SetMode(surface_face);
			}
			builder.Build();
			if (!builder.IsDone()) {
				return false;
			}
            // A closed directrix has no end boundary. Adding caps here creates
            // coincident internal faces at the seam of the swept shell.
            if (!closed_directrix) {
                auto w0 = TopoDS::Wire(builder.FirstShape());
                auto w1 = TopoDS::Wire(builder.LastShape());
                if (mf0) {
                    mf0->Add(w0);
                    mf1->Add(w1);
                } else {
                    f0 = BRepBuilderAPI_MakeFace(w0).Face();
                    f1 = BRepBuilderAPI_MakeFace(w1).Face();
                    if (f0.IsNull() || f1.IsNull()) {
                        return false;
                    }
                    mf0.reset(new BRepBuilderAPI_MakeFace(f0));
                    mf1.reset(new BRepBuilderAPI_MakeFace(f1));
                }
            }

			for (TopExp_Explorer exp2(builder.Shape(), TopAbs_FACE); exp2.More(); exp2.Next()) {
				BB.Add(comp, exp2.Current());
			}
		}
	}

    if (!closed_directrix) {
        if (mf0->IsDone() && mf1->IsDone()) {
            BB.Add(comp, TopoDS::Face(mf0->Face().Reversed()));
            BB.Add(comp, mf1->Face());
        } else {
            BB.Add(comp, TopoDS::Face(f0.Reversed()));
            BB.Add(comp, f1);
        }
    }

	result = BRepBuilderAPI_MakeSolid(comp).Solid();

	if (applied_temporary_offset) {
        gp_Trsf trsf;
        // Restore original position: add back the mean subtracted from the
        // directrix points above. Previously negated, which placed the swept
        // solid at -mean instead of its original location for geometry far
        // from the origin.
        trsf.SetTranslation(gp_Vec(mean.x(), mean.y(), mean.z()));
        result.Move(trsf);
    }

	return true;
}

bool open_cascade_kernel::convert_impl(const taxonomy::sweep_along_curve::ptr scs, std::vector<ifcopenshell::geom::conversion_result>& results) {
    return handle_occt_exception([&]() -> bool {

	TopoDS_Shape shape;
	// For tiny radii occt will fail building the sweep, in which case we enlarge the inputs to occt, and add a scale matrix to the output
	bool enlarged = false;
	static double enlarge_factor = 1000.;
	if (scs->basis->kind() == taxonomy::FACE) {
		auto w = std::static_pointer_cast<taxonomy::face>(scs->basis)->children[0];
		if (w->children.size() == 1 && w->children[0]->basis && w->children[0]->basis->kind() == taxonomy::CIRCLE) {
			auto circ = std::static_pointer_cast<taxonomy::circle>(w->children[0]->basis);
			enlarged = circ->radius < 1.e-4;
			if (enlarged) {
				// @todo immutability
				circ->radius *= enlarge_factor;
				auto crv = std::static_pointer_cast<taxonomy::geom_item>(scs->curve);
				if (crv->matrix) {
					crv->matrix = taxonomy::make<taxonomy::matrix4>(
						Eigen::Scaling(enlarge_factor) *
						crv->matrix->ccomponents()
					);
				} else {
					crv->matrix = taxonomy::make<taxonomy::matrix4>();
					crv->matrix->components().topLeftCorner<3, 3>() = Eigen::Scaling(enlarge_factor, enlarge_factor, enlarge_factor).toDenseMatrix();
				}
			}
		}
	}
	if (!convert(scs, shape)) {
		return false;
	}
	taxonomy::matrix4::ptr m;
	if (enlarged) {
		m = taxonomy::make<taxonomy::matrix4>(
			Eigen::Scaling(1. / enlarge_factor) *
			scs->matrix->ccomponents()
		);
	} else {
		m = scs->matrix;
	}
	results.emplace_back(conversion_result(
        scs->instance.id(),
		m,
		new open_cascade_shape(shape),
		scs->surface_style
	));
	return true;

	});
}
