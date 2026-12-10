#include "opencascade_kernel.h"
#include "base_utils.h"
#include "wire_builder.h"

#include <Geom_Line.hxx>
#include <Geom_Circle.hxx>
#include <Geom_Ellipse.hxx>
#include <BRepAdaptor_CompCurve.hxx>
#include <Approx_Curve3d.hxx>
#include <ShapeFix_ShapeTolerance.hxx>
#include <BRepBuilderAPI_MakeWire.hxx>
#include <GeomAPI_ProjectPointOnCurve.hxx>

#include <sstream>
#include <BRepBuilderAPI_MakeFace.hxx>
#include <BRepOffsetAPI_MakeOffset.hxx>
#include <gp_Pln.hxx>
#include <gp_Pnt.hxx>
#include <Geom_BSplineCurve.hxx>

#include <TopExp.hxx>
#include <BRep_Tool.hxx>

#include <Standard_Macro.hxx>
#include <TopoDS_Shape.hxx>
#include <NCollection_List.hxx>

#include <BRepTools_WireExplorer.hxx>
#include <BRepBuilderAPI_Transform.hxx>

#include <Standard_Version.hxx>
#if OCC_VERSION_HEX < 0x70600
#include <BRepAdaptor_HCompCurve.hxx>
#endif

using namespace ifcopenshell::geom;
using namespace ifcopenshell::geom::kernels;
using namespace ifcopenshell::geom::util;

namespace {
	// The same edges in the opposite order and direction.
	TopoDS_Wire reverse_wire(const TopoDS_Wire& wire) {
		std::vector<TopoDS_Edge> edges;
		for (BRepTools_WireExplorer exp(wire); exp.More(); exp.Next()) {
			edges.push_back(exp.Current());
		}
		BRepBuilderAPI_MakeWire mw;
		for (auto it = edges.rbegin(); it != edges.rend(); ++it) {
			mw.Add(TopoDS::Edge(it->Reversed()));
		}
		return mw.Wire();
	}

	struct curve_creation_visitor {
		open_cascade_kernel* kernel;
		open_cascade_kernel::curve_creation_visitor_result_type result;

		open_cascade_kernel::curve_creation_visitor_result_type operator()(const taxonomy::bspline_curve::ptr& bc) {

			const bool is_rational = !!bc->weights;

			NCollection_Array1<gp_Pnt> Poles(0, (int)bc->control_points.size() - 1);
			NCollection_Array1<double> Weights(0, (int)bc->control_points.size() - 1);
			NCollection_Array1<double> Knots(0, (int)bc->knots.size() - 1);
			NCollection_Array1<int> Mults(0, (int)bc->knots.size() - 1);
			int        Degree = bc->degree;
			bool        Periodic = false;
			// @tfk: it appears to be wrong to expect a period curve when the curve is closed, see #586
			// Standard_Boolean     Periodic = l->ClosedCurve();

			int i;

			if (is_rational) {
				i = 0;
				for (auto it = bc->weights->begin(); it != bc->weights->end(); ++it, ++i) {
					Weights(i) = *it;
				}
			}

			i = 0;
			for (auto it = bc->control_points.begin(); it != bc->control_points.end(); ++it, ++i) {
				Poles(i) = open_cascade_kernel::convert_xyz<gp_Pnt>(**it);
			}

			i = 0;
			for (auto it = bc->multiplicities.begin(); it != bc->multiplicities.end(); ++it, ++i) {
				Mults(i) = *it;
			}

			i = 0;
			for (auto it = bc->knots.begin(); it != bc->knots.end(); ++it, ++i) {
				Knots(i) = *it;
			}

			if (is_rational) {
				return result = Handle(Geom_Curve)(new Geom_BSplineCurve(Poles, Weights, Knots, Mults, Degree, Periodic));
			} else {
				return result = Handle(Geom_Curve)(new Geom_BSplineCurve(Poles, Knots, Mults, Degree, Periodic));
			}
		}

		open_cascade_kernel::curve_creation_visitor_result_type operator()(const taxonomy::line::ptr& l) {
			const auto& m = l->matrix->ccomponents();
			return result = Handle(Geom_Curve)(new Geom_Line(open_cascade_kernel::convert_xyz2<gp_Pnt>(m.col(3)), open_cascade_kernel::convert_xyz2<gp_Dir>(m.col(2))));
		}

		open_cascade_kernel::curve_creation_visitor_result_type operator()(const taxonomy::circle::ptr& c) {
			const auto& m = c->matrix->ccomponents();
			return result = Handle(Geom_Curve)(new Geom_Circle(gp_Ax2(open_cascade_kernel::convert_xyz2<gp_Pnt>(m.col(3)), open_cascade_kernel::convert_xyz2<gp_Dir>(m.col(2)), open_cascade_kernel::convert_xyz2<gp_Dir>(m.col(0))), c->radius));
		}

		open_cascade_kernel::curve_creation_visitor_result_type operator()(const taxonomy::ellipse::ptr& e) {
			const auto& m = e->matrix->ccomponents();
			return result = Handle(Geom_Curve)(new Geom_Ellipse(gp_Ax2(open_cascade_kernel::convert_xyz2<gp_Pnt>(m.col(3)), open_cascade_kernel::convert_xyz2<gp_Dir>(m.col(2)), open_cascade_kernel::convert_xyz2<gp_Dir>(m.col(0))), e->radius, e->radius2));
		}

		open_cascade_kernel::curve_creation_visitor_result_type operator()(const taxonomy::loop::ptr& l) {
			TopoDS_Wire wire;
			if (!kernel->convert(l, wire)) {
				throw std::runtime_error("Failed to convert loop to wire");
			}
			return result = wire;
		}

		open_cascade_kernel::curve_creation_visitor_result_type operator()(const taxonomy::edge::ptr& e) {
			// @todo for polyloops/-lines we should probably construct edges based on correct oriented TopoDS_Vertex instead.

			if (e->start.index() != e->end.index()) {
				throw std::runtime_error("Different trim types not supported");
			}

			const bool reversed = !e->orientation.value_or(true);

			TopoDS_Edge E;
			auto e_basis = e->basis;
			if (e_basis) {
				while (e_basis->kind() == taxonomy::EDGE && e_basis->instance && e_basis->instance.declaration().name() == "IfcTrimmedCurve") {
					// @todo we still might have something to wrt orientation on periodic curves
					// to make sure we select the correct arc later on.
					e_basis = taxonomy::cast<taxonomy::edge>(e_basis)->basis;
				}
				auto crv_or_wire = kernel->convert_curve(e_basis);
				if (e_basis->kind() == taxonomy::OFFSET_CURVE && crv_or_wire.index() == 2) {
					// The offset of a wire is a wire. The edge spans the whole of it, so only its direction applies.
					TopoDS_Wire W = std::get<TopoDS_Wire>(crv_or_wire);
					bool backwards = reversed;
					if (e->start.index() == 2 && std::get<double>(e->start) > std::get<double>(e->end)) {
						backwards = !backwards;
					}
					if (backwards) {
						W = reverse_wire(W);
					}
					if (e->matrix && !e->matrix->is_identity()) {
						W = TopoDS::Wire(util::apply_transformation(W, *e->matrix));
					}
					return result = W;
				}

				Handle(Geom_Curve) curve;
				if (crv_or_wire.index() == 0) {
					// raise exception
					return result;
				} else if (crv_or_wire.index() == 1) {
					curve = std::get<Handle(Geom_Curve)>(crv_or_wire);
				} else {
					// @todo
					auto precision_ = kernel->settings().get<settings::Precision>().get();
					ifcopenshell::logger::root().warning("GEO", 180, "Approximating BasisCurve due to possible discontinuities", e->instance);
					const auto& w = std::get<TopoDS_Wire>(crv_or_wire);
#if OCC_VERSION_HEX < 0x70600
					BRepAdaptor_CompCurve cc(w, true);
					Handle(Adaptor3d_HCurve) hcc = Handle(Adaptor3d_HCurve)(new BRepAdaptor_HCompCurve(cc));
#else
					auto hcc = new BRepAdaptor_CompCurve(w, true);
#endif
					// @todo, arbitrary numbers here, note they cannot be too high as contiguous memory is allocated based on them.
                    Approx_Curve3d approx(hcc, precision_, GeomAbs_C0, 10, 10);
					curve = approx.Curve();
				}

				const bool is_conic = e_basis->kind() == taxonomy::ELLIPSE || e_basis->kind() == taxonomy::CIRCLE;

				auto e_start = e->start;
				auto e_end = e->end;

				if (!e->curve_sense.value_or(true)) {
					std::swap(e_start, e_end);
				}

				// @todo, copy over logic from previous IfcTrimmedCurve handling
				if (e_start.index() == 0) {
					E = BRepBuilderAPI_MakeEdge(curve).Edge();
				} else if (e_start.index() == 1) {
					auto p1 = open_cascade_kernel::convert_xyz<gp_Pnt>(*std::get<taxonomy::point3::ptr>(e_start));
					auto p2 = open_cascade_kernel::convert_xyz<gp_Pnt>(*std::get<taxonomy::point3::ptr>(e_end));

					if (curve->IsClosed() && p1.Distance(p2) <= kernel->settings().get<settings::Precision>().get()) {
						E = BRepBuilderAPI_MakeEdge(curve).Edge();
					} else {
						BRepBuilderAPI_MakeEdge me(curve, p1, p2);
						if (!me.IsDone()) {
							// The informal proposition on IfcTrimmedCurve requires a Cartesian trim to lie
							// on the basis curve. Say how far off it is before the edge creation throws.
							double off = -1.;
							for (const gp_Pnt& p : {p1, p2}) {
								GeomAPI_ProjectPointOnCurve proj(p, curve);
								if (proj.NbPoints()) {
									off = (std::max)(off, proj.LowerDistance());
								}
							}
							std::ostringstream msg;
							msg << "Trim point lies " << off << " off the basis curve, precision " << kernel->settings().get<settings::Precision>().get() << ":";
							ifcopenshell::logger::root().error("GEO", 417, msg.str(), e->instance);
						}
						E = me.Edge();
						// On an open curve BRepBuilderAPI_MakeEdge orders the vertices by
						// parameter without reversing the edge, so a segment whose first trim
						// lies beyond the second along the basis curve would run from p2 to p1.
						if (BRep_Tool::Pnt(TopExp::FirstVertex(E, true)).Distance(p1) > BRep_Tool::Pnt(TopExp::LastVertex(E, true)).Distance(p1)) {
							ifcopenshell::logger::root().warning("GEO", 416, "Trim1 lies beyond Trim2 along the basis curve, segment reversed to run from Trim1 to Trim2:", e->instance);
							E.Reverse();
						}
					}
				} else if (e_start.index() == 2) {
					auto v1 = std::get<double>(e_start);
					auto v2 = std::get<double>(e_end);

					// A trim spanning a full turn within 1e-5 rad (a float32 2*pi is 4.5e-6 rad long) is the closed curve.
					if (is_conic && std::abs(std::remainder(v2 - v1, M_PI * 2.)) < 1e-5) {
						E = BRepBuilderAPI_MakeEdge(curve).Edge();
					} else {
						E = BRepBuilderAPI_MakeEdge(curve, v1, v2).Edge();
					}
				}

				// When SenseAgreement == .F. the vertices above have been reversed to
				// comply with the direction of conical curves. The ordering of the
				// vertices then still needs to be reversed in order to have begin and
				// end vertex consistent with IFC.
				if (!e->curve_sense.value_or(true)) {
					E.Reverse();
				}
			} else {
				if (e->start.index() != 1) {
					throw std::runtime_error("Non-cartesian trim on edge without curve");
				}
				auto p1 = open_cascade_kernel::convert_xyz<gp_Pnt>(*std::get<taxonomy::point3::ptr>(e->start));
				auto p2 = open_cascade_kernel::convert_xyz<gp_Pnt>(*std::get<taxonomy::point3::ptr>(e->end));

				E = BRepBuilderAPI_MakeEdge(p1, p2).Edge();
			}

			if (reversed) {
				E.Reverse();
			}

#ifdef IFOPSH_DEBUG
			std::ostringstream oss;
			e->print(oss);
			TopoDS_Vertex v0, v1;
			TopExp::Vertices(E, v0, v1, true);
			BRep_Tool::Pnt(v0).DumpJson(oss);
			BRep_Tool::Pnt(v1).DumpJson(oss);
			auto osss = oss.str();
			std::wcout << osss.c_str() << std::endl;
#endif

			BRep_Builder B;
			TopoDS_Wire W;
			B.MakeWire(W);
			B.Add(W, E);
			if (e->matrix && !e->matrix->is_identity()) {
				W = TopoDS::Wire(util::apply_transformation(W, *e->matrix));
			}
			return result = W;
		}

		open_cascade_kernel::curve_creation_visitor_result_type operator()(const taxonomy::offset_curve::ptr& oc) {
			if (!oc->reference) {
				throw std::runtime_error("Offset curve without reference direction");
			}
			auto crv_or_wire = kernel->convert_curve(oc->basis);
			if (crv_or_wire.index() != 2) {
				throw std::runtime_error("Offset of an unbounded curve not supported");
			}
			const TopoDS_Wire& spine = std::get<TopoDS_Wire>(crv_or_wire);
			// The spine of a straight line does not define a plane, so the plane of
			// the reference direction is given explicitly. Intersection joins keep
			// the distance to the spine constant, as the offset in the taxonomy does.
			TopoDS_Face plane = BRepBuilderAPI_MakeFace(gp_Pln(gp::Origin(), open_cascade_kernel::convert_xyz<gp_Dir>(*oc->reference)));
			BRepOffsetAPI_MakeOffset offset(plane, GeomAbs_Intersection, true);
			// OpenCASCADE offsets an open wire to its left whatever the sign of the
			// distance. The taxonomy offsets towards reference x tangent, which is
			// the left as well, so a negative offset runs along the spine backwards.
			const bool negative = oc->offset < 0.;
			offset.AddWire(negative ? reverse_wire(spine) : spine);
			offset.Perform(std::abs(oc->offset));
			if (!offset.IsDone()) {
				throw std::runtime_error("Offset curve construction failed");
			}
			TopExp_Explorer exp(offset.Shape(), TopAbs_WIRE);
			if (!exp.More()) {
				throw std::runtime_error("Offset curve construction produced no wire");
			}
			TopoDS_Wire wire = TopoDS::Wire(exp.Current());
			exp.Next();
			if (exp.More()) {
				throw std::runtime_error("Offset curve construction produced more than one wire");
			}
			return result = negative ? reverse_wire(wire) : wire;
		}
	};

}

open_cascade_kernel::curve_creation_visitor_result_type open_cascade_kernel::convert_curve(const taxonomy::ptr curve) {
	curve_creation_visitor v{ this, {} };
	if (dispatch_curve_creation<curve_creation_visitor, 0>::dispatch(curve, v)) {
		return v.result;
	} else {
		throw std::runtime_error("No curve created");
	}
}

#include "../../../ifcparse/file.h"

bool open_cascade_kernel::convert(const taxonomy::loop::ptr loop, TopoDS_Wire& wire) {
    NCollection_List<TopoDS_Shape> converted_segments;

	/*
	if (loop->tags) {
        std::wcout << "Tags:";
		for (const auto& t : *loop->tags) {
            std::wcout << " \"" << t.c_str() << "\"";
        }
        std::wcout << std::endl;
	}*/

	for (auto& segment : loop->children) {

		/*{
            std::ostringstream oss;
            segment->print(oss);
            auto s = oss.str();
            std::wcout << s.c_str() << std::endl;
        }*/

		TopoDS_Wire segment_wire;
		try {
			segment_wire = std::get<TopoDS_Wire>(convert_curve(segment));
		} catch (...) {
			// @todo we should do some better logging here and catch specific exceptions
			// but most notably we just want to continue processing when there are
			// duplicate vertices in our loop (or remove them earlier in the mapping?).
			continue;
		}

#ifdef IFOPSH_DEBUG
		std::ostringstream o;
		segment->print(o);
		TopoDS_Vertex v0, v1;
		TopExp::Vertices(segment_wire, v0, v1);
		gp_Pnt p0 = BRep_Tool::Pnt(v0);
		gp_Pnt p1 = BRep_Tool::Pnt(v1);
		o << "p0 " << p0.X() << " " << p0.Y() << " " << p0.Z() << std::endl;
		o << "p1 " << p1.X() << " " << p1.Y() << " " << p1.Z() << std::endl;
		auto o_str = o.str();
		std::wcout << o_str.c_str() << std::endl;
#endif

		ShapeFix_ShapeTolerance FTol;
		FTol.SetTolerance(segment_wire, settings_.get<settings::Precision>().get(), TopAbs_WIRE);

		converted_segments.Append(segment_wire);
	}

	if (converted_segments.Extent() == 0) {
		ifcopenshell::logger::root().message(ifcopenshell::logger::LOG_ERROR, "GEO", 181, "No segment successfully converted:", loop->instance);
		return false;
	}

	BRepBuilderAPI_MakeWire w;
	TopoDS_Vertex wire_first_vertex, wire_last_vertex, edge_first_vertex, edge_last_vertex;

	NCollection_List<TopoDS_Shape>::Iterator it(converted_segments);

	bool force_close = false;
	bool is_profile = false;
	if (loop->instance && loop->instance.as<express::entity>()) {
		auto inst = loop->instance.as<express::entity>();
		auto file = loop->instance.as<express::entity>().file();
		auto profile = file->get_inverse(inst.id(), file->schema()->declaration_by_name("IfcProfileDef"), -1);
		is_profile = profile.size() > 0;
		force_close = is_profile && loop->closed.value_or(true);
	}

	// Profiles become faces for prisms, which need their end points on the edges. Directrices keep
	// the vertex-only adjustment: the sweep code reacts to rebuilt edges (test files 382, 424, 468).
	wire_builder bld(settings_.get<settings::Precision>().get(), loop->instance ? loop->instance.as<express::entity>() : express::base{}, is_profile);
	shape_pair_enumerate(it, bld, force_close);
	wire = bld.wire();

	NCollection_IndexedDataMap<TopoDS_Shape, NCollection_List<TopoDS_Shape>, TopTools_ShapeMapHasher> map;
	TopExp::MapShapesAndAncestors(wire, TopAbs_VERTEX, TopAbs_EDGE, map);

	NCollection_IndexedMap<TopoDS_Shape, TopTools_ShapeMapHasher> edges_to_tesselate;

	for (int i = 1; i <= map.Extent(); ++i) {
		auto& edges = map.FindFromIndex(i);
		auto& vertex = TopoDS::Vertex(map.FindKey(i));

		if (edges.Extent() == 2) {
			double u0, v0, u1, v1;

			auto crv1 = BRep_Tool::Curve(TopoDS::Edge(edges.First()), u0, v0);
			auto crv2 = BRep_Tool::Curve(TopoDS::Edge(edges.Last()), u1, v1);

			auto has_circle = crv1->DynamicType() == STANDARD_TYPE(Geom_Circle) || crv2->DynamicType() == STANDARD_TYPE(Geom_Circle);
			auto has_line = crv1->DynamicType() == STANDARD_TYPE(Geom_Line) || crv2->DynamicType() == STANDARD_TYPE(Geom_Line);

			if (has_circle && has_line) {
				auto param1 = BRep_Tool::Parameter(vertex, TopoDS::Edge(edges.First()));
				auto param2 = BRep_Tool::Parameter(vertex, TopoDS::Edge(edges.Last()));

				gp_Pnt P1, P2;
				gp_Vec V1, V2;

				crv1->D1(param1, P1, V1);
				crv2->D1(param2, P2, V2);

				V1.Normalize();
				V2.Normalize();

				V2.Reverse();

				if (edges.First().Orientation() == TopAbs_REVERSED) {
					V1.Reverse();
				}
				if (edges.Last().Orientation() == TopAbs_REVERSED) {
					V2.Reverse();
				}

				auto ang = std::acos(V1.Dot(V2));

				if (ang < 0.0314) {
					edges_to_tesselate.Add(crv1->DynamicType() == STANDARD_TYPE(Geom_Circle) ? edges.First() : edges.Last());
					ifcopenshell::logger::root().notice("GEO", 182, "Sharp circular corner detecting, substituting with linear approximation");
				}
			}
		}
	}

	if (edges_to_tesselate.Extent()) {
		BRepBuilderAPI_MakeWire mw;

		BRepTools_WireExplorer exp(wire);
		for (; exp.More(); exp.Next()) {
			if (edges_to_tesselate.Contains(exp.Current())) {
				BRepAdaptor_Curve crv(TopoDS::Edge(exp.Current()));
				GCPnts_QuasiUniformDeflection tessellater(crv, 0.01);
				int n = tessellater.NbPoints();
				if (exp.Current().Orientation() == TopAbs_REVERSED) {
					for (int i = n-1; i >= 1; --i) {
						mw.Add(BRepBuilderAPI_MakeEdge(tessellater.Value(i + 1), tessellater.Value(i)).Edge());
					}
				} else {
					for (int i = 2; i <= n; ++i) {
						mw.Add(BRepBuilderAPI_MakeEdge(tessellater.Value(i - 1), tessellater.Value(i)).Edge());
					}
				}
			} else {
				mw.Add(exp.Current());
			}
		}

		wire = mw.Wire();
	}

	if (loop->matrix && !loop->matrix->is_identity()) {
		const auto& m = loop->matrix->ccomponents();
		gp_Trsf tr;
		tr.SetValues(
			m(0, 0), m(0, 1), m(0, 2), m(0, 3),
			m(1, 0), m(1, 1), m(1, 2), m(1, 3),
			m(2, 0), m(2, 1), m(2, 2), m(2, 3)
		);
		wire = TopoDS::Wire(BRepBuilderAPI_Transform(wire, tr).Shape());
	}

	return true;
}

bool open_cascade_kernel::convert_impl(const taxonomy::loop::ptr loop, std::vector<ifcopenshell::geom::conversion_result>& results) {
	TopoDS_Wire shape;
	if (!convert(loop, shape)) {
		return false;
	}

	results.emplace_back(conversion_result(
		loop->instance.id(),
		new open_cascade_shape(shape),
		loop->surface_style
	));
	return true;
}

bool open_cascade_kernel::convert_impl(const taxonomy::edge::ptr edge, std::vector<ifcopenshell::geom::conversion_result>& results) {
	TopoDS_Wire shape = std::get<TopoDS_Wire>(convert_curve(edge));

	results.emplace_back(conversion_result(
		edge->instance.id(),
		new open_cascade_shape(shape),
		edge->surface_style
	));
	return true;
}
