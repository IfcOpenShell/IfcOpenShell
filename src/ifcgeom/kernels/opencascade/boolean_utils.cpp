#include "boolean_utils.h"

#include "ub_tree.h"
#include "base_utils.h"

#include <BRepBuilderAPI_Copy.hxx>
#include <TopExp_Explorer.hxx>
#include <GProp_GProps.hxx>
#include <BRepGProp.hxx>
#include <TopExp.hxx>
#include <TopoDS.hxx>
#include <Bnd_Box.hxx>
#include <limits>
#include <BRepBndLib.hxx>
#include <Extrema_ExtPC.hxx>
#include <Geom_Plane.hxx>
#include <Geom_BSplineCurve.hxx>
#include <GeomAPI_ExtremaCurveCurve.hxx>
#include <ShapeAnalysis_Surface.hxx>
#include <BRepBuilderAPI_MakeFace.hxx>
#include <Standard_Version.hxx>
#include <BRepAlgoAPI_Fuse.hxx>
#include <BRepPrimAPI_MakePrism.hxx>
#include <BOPAlgo_PaveFiller.hxx>
#include <BOPAlgo_Alerts.hxx>
#include <ShapeFix_Shape.hxx>
#include <BRepCheck_Analyzer.hxx>
#include <BRepTools.hxx>
#include <BRepCheck.hxx>
#include <BRepTools_ReShape.hxx>
#include <NCollection_DataMap.hxx>
#include <ShapeAnalysis_Edge.hxx>
#include <Bnd_OBB.hxx>
#include <BRepAdaptor_Surface.hxx>
#include <BRepAdaptor_Curve.hxx>
#include <BRepAlgoAPI_Common.hxx>
#include <BRepAlgoAPI_Cut.hxx>
#include <BRepBndLib.hxx>
#include <BRepClass3d_SolidClassifier.hxx>

#include <vector>
#include <thread>
#include <cmath>
#include <sstream>
#include <optional>

namespace {
	// Removes the INTERNAL edges directly below a face or wire.
	bool remove_internal_edges(TopoDS_Shape parent) {
		NCollection_List<TopoDS_Shape> internals;
		for (TopoDS_Iterator it(parent); it.More(); it.Next()) {
			if (it.Value().ShapeType() == TopAbs_EDGE && it.Value().Orientation() == TopAbs_INTERNAL) {
				internals.Append(it.Value());
			}
		}
		if (internals.IsEmpty()) {
			return false;
		}
		BRep_Builder builder;
		const bool was_free = parent.Free();
		parent.Free(true);
		for (NCollection_List<TopoDS_Shape>::Iterator it(internals); it.More(); it.Next()) {
			builder.Remove(parent, it.Value());
		}
		parent.Free(was_free);
		return true;
	}

	// A subtraction that hands the first operand back untouched although a
	// tool reaches into it is not a failure in OpenCASCADE's terms: the result
	// is valid and manifold, so the fuzziness ladder would stop here. Tools
	// coincident with the operand's faces to within the fuzziness produce
	// exactly this (#380, #394). Tools that only touch the operand are left
	// alone, an unchanged volume is the correct result for them.
	bool subtraction_removed_nothing(const TopoDS_Shape& a, const NCollection_List<TopoDS_Shape>& b, const TopoDS_Shape& r, double tol) {
		Bnd_Box box_a;
		BRepBndLib::AddOptimal(a, box_a, false, false);
		if (box_a.IsVoid()) {
			return false;
		}
		double a_min[3], a_max[3];
		box_a.Get(a_min[0], a_min[1], a_min[2], a_max[0], a_max[1], a_max[2]);
		bool reaches_inside = false;
		for (NCollection_List<TopoDS_Shape>::Iterator it(b); it.More() && !reaches_inside; it.Next()) {
			Bnd_Box box_b;
			BRepBndLib::AddOptimal(it.Value(), box_b, false, false);
			if (box_b.IsVoid()) {
				continue;
			}
			double b_min[3], b_max[3];
			box_b.Get(b_min[0], b_min[1], b_min[2], b_max[0], b_max[1], b_max[2]);
			reaches_inside = true;
			for (int i = 0; i < 3; ++i) {
				reaches_inside = reaches_inside && std::min(a_max[i], b_max[i]) - std::max(a_min[i], b_min[i]) > tol;
			}
		}
		if (!reaches_inside) {
			return false;
		}
		const double va = ifcopenshell::geom::util::shape_volume(a);
		return va > 0. && std::fabs(va - ifcopenshell::geom::util::shape_volume(r)) <= va * 1.e-9;
	}

	// A tool face tangent to an argument face leaves the line of contact
	// behind as a dangling INTERNAL edge in a boundary wire of the result
	// face. Such an edge bounds nothing, but counts as a single-face edge in
	// is_manifold() and gets a correct result rejected. INTERNAL wires are
	// kept: a closed one outlines a region the operation failed to split
	// off, which is_manifold() has to keep rejecting.
	bool remove_dangling_internal_edges(const TopoDS_Shape& shape) {
		bool removed = false;
		for (TopExp_Explorer exp(shape, TopAbs_FACE); exp.More(); exp.Next()) {
			removed |= remove_internal_edges(exp.Current());
			for (TopoDS_Iterator it(exp.Current()); it.More(); it.Next()) {
				if (it.Value().ShapeType() == TopAbs_WIRE && it.Value().Orientation() != TopAbs_INTERNAL) {
					removed |= remove_internal_edges(it.Value());
				}
			}
		}
		return removed;
	}

	bool solids_share_face(const TopoDS_Shape& shape) {
		NCollection_IndexedDataMap<TopoDS_Shape, NCollection_List<TopoDS_Shape>, TopTools_ShapeMapHasher> map;
		TopExp::MapShapesAndAncestors(shape, TopAbs_FACE, TopAbs_SOLID, map);
		for (int i = 1; i <= map.Extent(); ++i) {
			if (map.FindFromIndex(i).Extent() > 1) {
				return true;
			}
		}
		return false;
	}

	// A degenerate or nearly planar solid can make AddOBB fall back to an
	// axis-aligned box. Retain the polygonal shell test in native coordinates:
	// use the support plane of the face with the largest vertex bounding box.
	std::optional<double> polyhedral_plane_deviation(const TopoDS_Shape& shape) {
		std::optional<gp_Pln> reference;
		double largest_box = -1.;
		for (TopExp_Explorer f(shape, TopAbs_FACE); f.More(); f.Next()) {
			BRepAdaptor_Surface surface(TopoDS::Face(f.Current()));
			if (surface.GetType() != GeomAbs_Plane) return std::nullopt;
			Bnd_Box box;
			for (TopExp_Explorer v(f.Current(), TopAbs_VERTEX); v.More(); v.Next()) {
				box.Add(BRep_Tool::Pnt(TopoDS::Vertex(v.Current())));
			}
			if (box.IsVoid()) return std::nullopt;
			if (box.SquareExtent() > largest_box) {
				largest_box = box.SquareExtent();
				reference = surface.Plane();
			}
		}
		if (!reference) return std::nullopt;
		for (TopExp_Explorer e(shape, TopAbs_EDGE); e.More(); e.Next()) {
			const auto edge = TopoDS::Edge(e.Current());
			if (!BRep_Tool::Degenerated(edge) && BRepAdaptor_Curve(edge).GetType() != GeomAbs_Line) return std::nullopt;
		}
		if (!ifcopenshell::geom::util::is_manifold(shape)) return std::nullopt;
		double deviation = 0.;
		for (TopExp_Explorer v(shape, TopAbs_VERTEX); v.More(); v.Next()) {
			const double distance = reference->Distance(BRep_Tool::Pnt(TopoDS::Vertex(v.Current())));
			if (!std::isfinite(distance)) return std::nullopt;
			deviation = (std::max)(deviation, distance);
		}
		return deviation;
	}

	// A subtraction can leave, next to the body, a thin solid that touches it only
	// along an edge. In #347 the lateral face of an IfcPolygonalBoundedHalfSpace is
	// tilted 0.35 degrees against the slab side and 0.1 mm inside it at the cut
	// plane, so a 0.1-0.3 mm wedge of slab should remain on the body above the
	// cut. OCCT intersects the two nearly coplanar faces with a tangential
	// tolerance of about 2 * tol / sin(angle) = 3.3 mm, which merges the base of
	// the wedge onto the edge of the body: the wedge comes back as a separate
	// solid sharing that edge. Every shell on its own is manifold and BRepCheck
	// accepts the compound, but the triangulation has edges with four faces.
	// Returns the solids thinner than the bound that share an edge with a
	// thicker one; the caller reports them and, with the eliminate-slivers
	// setting, removes them as a narrow operand would have been removed
	// before the operation.
	NCollection_IndexedMap<TopoDS_Shape, TopTools_ShapeMapHasher> glued_sliver_solids(const TopoDS_Shape& shape, double max_thickness) {
		NCollection_IndexedDataMap<TopoDS_Shape, NCollection_List<TopoDS_Shape>, TopTools_ShapeMapHasher> edge_solids;
		TopExp::MapShapesAndAncestors(shape, TopAbs_EDGE, TopAbs_SOLID, edge_solids);

		NCollection_DataMap<TopoDS_Shape, double, TopTools_ShapeMapHasher> thickness;
		auto thickness_of = [&thickness](const TopoDS_Shape& solid) {
			if (!thickness.IsBound(solid)) {
				GProp_GProps volume, surface;
				BRepGProp::VolumeProperties(solid, volume);
				BRepGProp::SurfaceProperties(solid, surface);
				// Thickness of a thin plate or wedge: twice the volume over the area.
				thickness.Bind(solid, surface.Mass() > 0. ? 2. * std::abs(volume.Mass()) / surface.Mass() : 0.);
			}
			return thickness.Find(solid);
		};

		NCollection_IndexedMap<TopoDS_Shape, TopTools_ShapeMapHasher> slivers;
		for (int i = 1; i <= edge_solids.Extent(); ++i) {
			NCollection_IndexedMap<TopoDS_Shape, TopTools_ShapeMapHasher> solids;
			for (NCollection_List<TopoDS_Shape>::Iterator it(edge_solids.FindFromIndex(i)); it.More(); it.Next()) {
				solids.Add(it.Value());
			}
			if (solids.Extent() < 2) continue;
			bool glued_to_body = false;
			for (int j = 1; j <= solids.Extent(); ++j) {
				glued_to_body = glued_to_body || thickness_of(solids.FindKey(j)) >= max_thickness;
			}
			if (!glued_to_body) continue;
			for (int j = 1; j <= solids.Extent(); ++j) {
				if (thickness_of(solids.FindKey(j)) < max_thickness) {
					slivers.Add(solids.FindKey(j));
				}
			}
		}
		return slivers;
	}
}

void ifcopenshell::geom::util::copy_operand(const NCollection_List<TopoDS_Shape>& l, NCollection_List<TopoDS_Shape>& r) {
#if OCC_VERSION_HEX < 0x70000
	r.Clear();
	TopTools_ListIteratorOfListOfShape it(l);
	for (; it.More(); it.Next()) {
		r.Append(BRepBuilderAPI_Copy(it.Value()));
	}
#else
	// On OCCT 7.0 and higher BRepAlgoAPI_BuilderAlgo::SetNonDestructive(true) is
	// called. Not entirely sure on the behaviour before 7.0, so overcautiously
	// create copies.
	r.Assign(l);
#endif
}

TopoDS_Shape ifcopenshell::geom::util::copy_operand(const TopoDS_Shape & s) {
#if OCC_VERSION_HEX < 0x70000
	return BRepBuilderAPI_Copy(s);
#else
	return s;
#endif
}

double ifcopenshell::geom::util::min_edge_length(const TopoDS_Shape & a) {
	double min_edge_len = std::numeric_limits<double>::infinity();
	TopExp_Explorer exp(a, TopAbs_EDGE);
	for (; exp.More(); exp.Next()) {
		const TopoDS_Edge& e = TopoDS::Edge(exp.Current());

		TopoDS_Vertex v0, v1;
		TopExp::Vertices(e, v0, v1);
		if (!v0.IsNull() && !v1.IsNull() && v0.IsSame(v1)) {
			// Don't consider a 3d-degenerate edge (for example cone apex)
			// in calculating overall shape min edge length.
			continue;
		}

		GProp_GProps prop;
		BRepGProp::LinearProperties(e, prop);
		double l = prop.Mass();
		if (!v0.IsNull() && !v1.IsNull() && l <= BRep_Tool::Tolerance(v0) + BRep_Tool::Tolerance(v1)) {
			// Within the tolerances of its vertices the edge has no length, so it is not a feature to protect.
			continue;
		}
		if (l < min_edge_len) {
			min_edge_len = l;
		}
	}
	return min_edge_len;
}

double ifcopenshell::geom::util::min_vertex_edge_distance(const TopoDS_Shape & a, double min_search, double max_search) {
	double M = std::numeric_limits<double>::infinity();

	NCollection_IndexedMap<TopoDS_Shape, TopTools_ShapeMapHasher> vertices, edges;

	TopExp::MapShapes(a, TopAbs_VERTEX, vertices);
	TopExp::MapShapes(a, TopAbs_EDGE, edges);

	ifcopenshell::geom::impl::ub_tree<int> tree;

	// Add edges to tree
	for (int i = 1; i <= edges.Extent(); ++i) {
		tree.add(i, edges(i));
	}

	for (int j = 1; j <= vertices.Extent(); ++j) {
		const TopoDS_Vertex& v = TopoDS::Vertex(vertices(j));
		gp_Pnt p = BRep_Tool::Pnt(v);

		Bnd_Box b;
		b.Add(p);
		b.Enlarge(max_search);

		std::vector<int> edge_idxs = tree.select_box(b, false);
		std::vector<int>::const_iterator it = edge_idxs.begin();
		for (; it != edge_idxs.end(); ++it) {
			const TopoDS_Edge& e = TopoDS::Edge(edges(*it));
			TopoDS_Vertex v1, v2;
			TopExp::Vertices(e, v1, v2);

			if (v.IsSame(v1) || v.IsSame(v2)) {
				continue;
			}

			BRepAdaptor_Curve crv(e);
			Extrema_ExtPC ext(p, crv);
			if (!ext.IsDone()) {
				continue;
			}

			// Within the tolerances of the vertex and the edge the two coincide, so such a distance
			// is a modelling defect (typically a T-junction), not a feature to protect.
			const double coincident = BRep_Tool::Tolerance(v) + BRep_Tool::Tolerance(e);

			for (int i = 1; i <= ext.NbExt(); ++i) {
				const double m = sqrt(ext.SquareDistance(i));
				if (m < M && m > min_search && m > coincident) {
					M = m;
				}
			}
		}
	}

	return M;
}

bool ifcopenshell::geom::util::faces_overlap(const TopoDS_Face & f, const TopoDS_Face & g) {
	points_on_planar_face_generator pgen(f);

	BRep_Builder B;
	gp_Pnt test;
	double eps = BRep_Tool::Tolerance(f) + BRep_Tool::Tolerance(g);

	BRepExtrema_DistShapeShape x;
	x.LoadS1(g);

	while (pgen(test)) {
		TopoDS_Vertex V;
		B.MakeVertex(V, test, ::Precision::Confusion());
		x.LoadS2(V);
		x.Perform();
		if (x.IsDone() && x.NbSolution() == 1) {
			if (x.Value() > eps) {
				return false;
			}
		}
	}

	return true;
}

double ifcopenshell::geom::util::min_face_face_distance(const TopoDS_Shape & a, double max_search) {
	/*
	NB: This is currently only implemented for planar surfaces.
	*/
	double M = std::numeric_limits<double>::infinity();

	NCollection_IndexedMap<TopoDS_Shape, TopTools_ShapeMapHasher> faces;

	TopExp::MapShapes(a, TopAbs_FACE, faces);

	ifcopenshell::geom::impl::ub_tree<int> tree;

	// Add faces to tree
	for (int i = 1; i <= faces.Extent(); ++i) {
		if (BRep_Tool::Surface(TopoDS::Face(faces(i)))->DynamicType() == STANDARD_TYPE(Geom_Plane)) {
			tree.add(i, faces(i));
		}
	}

	for (int j = 1; j <= faces.Extent(); ++j) {
		const TopoDS_Face& f = TopoDS::Face(faces(j));
		const Handle(Geom_Surface)& fs = BRep_Tool::Surface(f);

		if (fs->DynamicType() != STANDARD_TYPE(Geom_Plane)) {
			continue;
		}

		points_on_planar_face_generator pgen(f);

		Bnd_Box b;
		BRepBndLib::AddClose(f, b);
		b.Enlarge(max_search);

		std::vector<int> face_idxs = tree.select_box(b, false);
		std::vector<int>::const_iterator it = face_idxs.begin();
		for (; it != face_idxs.end(); ++it) {
			if (*it == j) {
				continue;
			}

			const TopoDS_Face& g = TopoDS::Face(faces(*it));
			const Handle(Geom_Surface)& gs = BRep_Tool::Surface(g);

			auto p0 = Handle(Geom_Plane)::DownCast(fs);
			auto p1 = Handle(Geom_Plane)::DownCast(gs);

			if (p0->Position().IsCoplanar(p1->Position(), max_search, asin(max_search))) {
				pgen.reset();

				BRepTopAdaptor_FClass2d cls(g, BRep_Tool::Tolerance(g));

				gp_Pnt test;
				while (pgen(test)) {
					gp_Vec d = test.XYZ() - p1->Position().Location().XYZ();
					double u = d.Dot(p1->Position().XDirection());
					double v = d.Dot(p1->Position().YDirection());

					// nb: TopAbs_ON is explicitly not considered to prevent matching adjacent faces
					// with similar orientations.
					if (cls.Perform(gp_Pnt2d(u, v)) == TopAbs_IN) {
						gp_Pnt test2;
						p1->D0(u, v, test2);
						double w = std::abs(gp_Vec(p1->Position().Direction().XYZ()).Dot(test2.XYZ() - test.XYZ()));
						if (w < M) {
							M = w;
						}
					}
				}
			}
		}
	}

	return M;
}

int ifcopenshell::geom::util::bounding_box_overlap(double p, const TopoDS_Shape & a, const NCollection_List<TopoDS_Shape> & b, NCollection_List<TopoDS_Shape> & c) {
	int N = 0;

	Bnd_Box A;
	BRepBndLib::Add(a, A);

	if (A.IsVoid()) {
		return 0;
	}

	NCollection_List<TopoDS_Shape>::Iterator it(b);
	for (; it.More(); it.Next()) {
		Bnd_Box B;
		BRepBndLib::Add(it.Value(), B);

		if (B.IsVoid()) {
			continue;
		}

		if (A.Distance(B) < p) {
			c.Append(it.Value());
		} else {
			++N;
		}
	}

	return N;
}

bool ifcopenshell::geom::util::get_edge_axis(const TopoDS_Edge & e, gp_Ax1 & ax) {
	double _, __;

	auto crv = BRep_Tool::Curve(e, _, __);
	auto line = opencascade::handle<Geom_Line>::DownCast(crv);
	auto bsple = opencascade::handle<Geom_BSplineCurve>::DownCast(crv);

	if (line) {
		ax = line->Position();
		return true;
	} else if (bsple) {
		if (bsple->NbPoles() == 2 && bsple->Degree() == 1) {
			gp_Dir V(bsple->Poles().Last().XYZ() - bsple->Poles().First().XYZ());
			ax = gp_Ax1(bsple->Poles().First(), V);
			return true;
		}
	}

	return false;
}

bool ifcopenshell::geom::util::is_subset(const NCollection_IndexedMap<TopoDS_Shape, TopTools_ShapeMapHasher>& lhs, const NCollection_IndexedMap<TopoDS_Shape, TopTools_ShapeMapHasher>& rhs) {
	if (rhs.Extent() < lhs.Extent()) {
		return false;
	}
	for (int i = 1; i < lhs.Extent(); ++i) {
		auto& s = lhs.FindKey(i);
		if (!rhs.Contains(s)) {
			return false;
		}
	}
	return true;
}

bool ifcopenshell::geom::util::is_extrusion(const gp_Vec & v, const TopoDS_Shape & s, TopoDS_Face & base, std::pair<double, double>& interval) {
	// This assumes UnifySameDomain has been processed on s, so that
	// the extrusion top and bottom are a single face.

	NCollection_IndexedDataMap<TopoDS_Shape, NCollection_List<TopoDS_Shape>, TopTools_ShapeMapHasher> mapping;
	TopExp::MapShapesAndAncestors(s, TopAbs_EDGE, TopAbs_FACE, mapping);
	TopExp::MapShapesAndAncestors(s, TopAbs_VERTEX, TopAbs_FACE, mapping);

	NCollection_List<TopoDS_Shape> parallel;
	NCollection_IndexedMap<TopoDS_Shape, TopTools_ShapeMapHasher> curved_orthogonal;
	gp_Ax1 ax;
	gp_Ax1 V(gp::Origin(), v);

	// Segment edges in parallel to extrusion direction, and orthogonal or curved,
	// where the latter two categories have to make the edges part of the base or
	// top face. When neither of these categories the shape is not a extrusion
	// or the extrusion direction is not orthogonal to its basis.
	for (int i = 1; i < mapping.Extent(); ++i) {
		auto& shape = mapping.FindKey(i);
		if (shape.ShapeType() != TopAbs_EDGE) {
			continue;
		}

		// @todo use a linear tolernace and the face extrimities, see #2218
		const TopoDS_Edge& e = TopoDS::Edge(shape);
		if (!get_edge_axis(e, ax)) {
			// curved
			curved_orthogonal.Add(e);
		} else if (ax.IsParallel(V, 1.e-7)) {
			parallel.Append(e);
		} else if (ax.IsNormal(V, 1.e-7)) {
			// ortho
			curved_orthogonal.Add(e);
		} else {
			return false;
		}
	}

	// Select the two faces for which their edges are subsets
	// of the ortho/curved edges
	NCollection_IndexedMap<TopoDS_Shape, TopTools_ShapeMapHasher> ortho_faces;
	for (TopExp_Explorer exp(s, TopAbs_FACE); exp.More(); exp.Next()) {
		NCollection_IndexedMap<TopoDS_Shape, TopTools_ShapeMapHasher> face_edges;
		TopExp::MapShapes(exp.Current(), TopAbs_EDGE, face_edges);
		if (is_subset(face_edges, curved_orthogonal)) {
			ortho_faces.Add(exp.Current());
		}
	}

	// There should be a basis and top face
	if (ortho_faces.Extent() != 2) {
		return false;
	}

	// For the parallel edges assert that its two vertices are part
	// of both the basis and the top face.
	for (NCollection_List<TopoDS_Shape>::Iterator it(parallel);
		it.More(); it.Next()) {
		TopoDS_Vertex v01[2];
		TopExp::Vertices(TopoDS::Edge(it.Value()), v01[0], v01[1]);

		NCollection_IndexedMap<TopoDS_Shape, TopTools_ShapeMapHasher> v_ortho_faces;
		int nb_ortho_faces[2] = { 0,0 };

		for (int i = 0; i < 2; ++i) {
			auto& faces = mapping.FindFromKey(v01[i]);

			for (NCollection_List<TopoDS_Shape>::Iterator jt(faces);
				jt.More(); jt.Next()) {
				if (ortho_faces.Contains(jt.Value())) {
					nb_ortho_faces[i] ++;
					v_ortho_faces.Add(jt.Value());
				}
			}
		}

		bool sets_equal = v_ortho_faces.Size() == ortho_faces.Size() && is_subset(v_ortho_faces, ortho_faces);
		if (!sets_equal) {
			return false;
		}
	}

	// Assert the base/top faces are planar and get the interval
	// (dot products along axis) for which the extrusion is defined
	// If necessary swap the two faces so that the basis face has
	// the smallest dot product along the axis.
	auto f0 = TopoDS::Face(ortho_faces.FindKey(1));
	auto f1 = TopoDS::Face(ortho_faces.FindKey(2));

	const Handle(Geom_Surface)& f0_s = BRep_Tool::Surface(f0);
	const Handle(Geom_Surface)& f1_s = BRep_Tool::Surface(f1);

	auto p0 = Handle(Geom_Plane)::DownCast(f0_s);
	auto p1 = Handle(Geom_Plane)::DownCast(f1_s);

	if (p0.IsNull() || p1.IsNull()) {
		return false;
	}

	auto dot0 = p0->Location().XYZ().Dot(v.XYZ());
	auto dot1 = p1->Location().XYZ().Dot(v.XYZ());

	if (dot0 > dot1) {
		std::swap(dot0, dot1);
		std::swap(f0, f1);
	}

	base = f0;
	interval = { dot0, dot1 };

	return true;
}

int ifcopenshell::geom::util::eliminate_narrow_operands(double prec, const NCollection_List<TopoDS_Shape>& bs, NCollection_List<TopoDS_Shape> & c, ifcopenshell::logger& logger) {
	int N = 0;
	NCollection_List<TopoDS_Shape>::Iterator it(bs);
	for (int index = 0; it.More(); it.Next(), ++index) {

		Bnd_OBB box;
		BRepBndLib::AddOBB(it.Value(), box, false, false, false);
		if (box.IsVoid()) {
			c.Append(it.Value());
			continue;
		}

		auto min_dimension = box.XHSize() < box.YHSize() ? box.XHSize() : box.YHSize();
		min_dimension = min_dimension < box.ZHSize() ? min_dimension : box.ZHSize();

		const auto plane_deviation = polyhedral_plane_deviation(it.Value());
		bool is_narrow = min_dimension < prec || (plane_deviation && *plane_deviation <= prec);

		std::ostringstream message;
		message << "operand " << index << ": minimum OBB half-size=" << min_dimension
			<< " m, narrow-operand tolerance=" << prec << " m";
		if (plane_deviation) message << ", maximum point-to-plane distance=" << *plane_deviation << " m";
		logger.message(ifcopenshell::logger::LOG_DEBUG, "GEO", 122, "Subtraction " + message.str());

		if (!is_narrow) {
			c.Append(it.Value());
		} else {
			++N;
			logger.notice("GEO", 405, "Eliminating narrow subtraction " + message.str());
		}
	}
	return N;
}

int ifcopenshell::geom::util::eliminate_touching_operands(double prec, const TopoDS_Shape & a, const NCollection_List<TopoDS_Shape> & bs, NCollection_List<TopoDS_Shape> & c) {
    NCollection_IndexedMap<TopoDS_Shape, TopTools_ShapeMapHasher> a_faces;
	TopExp::MapShapes(a, TopAbs_FACE, a_faces);

	// Check if any of the faces in a are non-planar, which is
	// not supported by this quick check.
	for (int i = 1; i <= a_faces.Extent(); ++i) {
		auto surf = BRep_Tool::Surface(TopoDS::Face(a_faces(i)));
		if (surf->DynamicType() != STANDARD_TYPE(Geom_Plane)) {
			return 0;
		}
	}

	NCollection_IndexedMap<TopoDS_Shape, TopTools_ShapeMapHasher> a_vertices;
	TopExp::MapShapes(a, TopAbs_VERTEX, a_vertices);

	ifcopenshell::geom::impl::ub_tree<int> tree;

	// Add faces to tree
	for (int i = 1; i <= a_faces.Extent(); ++i) {
		tree.add(i, a_faces(i));
	}

	int N = 0;

	NCollection_List<TopoDS_Shape>::Iterator it(bs);
	for (; it.More(); it.Next()) {
		bool is_touching = false;

		auto& b = it.Value();

		NCollection_IndexedMap<TopoDS_Shape, TopTools_ShapeMapHasher> b_faces;
		TopExp::MapShapes(b, TopAbs_FACE, b_faces);

		// Check if any of the faces in b are non-planar, which is
		// not supported by this quick check.
		bool non_planar = false;
		for (int i = 1; i <= b_faces.Extent(); ++i) {
			auto surf = BRep_Tool::Surface(TopoDS::Face(b_faces(i)));
			if (surf->DynamicType() != STANDARD_TYPE(Geom_Plane)) {
				non_planar = true;
				break;
			}
		}

		if (non_planar) {
			continue;
		}

		NCollection_IndexedMap<TopoDS_Shape, TopTools_ShapeMapHasher> b_vertices;
		TopExp::MapShapes(b, TopAbs_VERTEX, b_vertices);

		for (int k = 1; k <= b_faces.Extent(); ++k) {
			const TopoDS_Face& f_b = TopoDS::Face(b_faces(k));
			Bnd_Box B;
			BRepBndLib::Add(f_b, B);

			// Query tree using b_face bounding box
			for (auto& i : tree.select_box(B, false)) {
				const TopoDS_Face& f_a = TopoDS::Face(a_faces(i));

				NCollection_IndexedMap<TopoDS_Shape, TopTools_ShapeMapHasher> f_a_vertices;
				TopExp::MapShapes(f_a, TopAbs_VERTEX, f_a_vertices);

				BRepGProp_Face prop_a(f_a);
				BRepGProp_Face prop_b(f_b);

				gp_Pnt p_a, p_b;
				gp_Vec v_a, v_b;

				double u0, u1, v0, v1;
				prop_a.Bounds(u0, u1, v0, v1);
				prop_a.Normal((u0 + u1) / 2., (v0 + v1) / 2., p_a, v_a);

				prop_b.Bounds(u0, u1, v0, v1);
				prop_b.Normal((u0 + u1) / 2., (v0 + v1) / 2., p_b, v_b);

				bool all_vertices_behind_f_a = true;

				// Check if all 'other' vertices in a are pointing
				// away from the face in a, so that there is no geometry
				// from a in front of the face that could participate
				// in the boolean subtraction.
				for (int j = 1; j <= a_vertices.Extent(); ++j) {
					if (!f_a_vertices.Contains(a_vertices(j))) {
						auto p = BRep_Tool::Pnt(TopoDS::Vertex(a_vertices(j)));
						if ((p.XYZ() - p_a.XYZ()).Dot(v_a.XYZ()) > prec) {
							all_vertices_behind_f_a = false;
							break;
						}
					}
				}

				if (!all_vertices_behind_f_a) {
					continue;
				}

				// Check if surface normals are opposite
				if (v_a.IsOpposite(v_b, 1.e-5)) {
					// Check if faces are co-planar
					if (std::abs((p_b.XYZ() - p_a.XYZ()).Dot(v_a.XYZ())) <= prec) {

						NCollection_IndexedMap<TopoDS_Shape, TopTools_ShapeMapHasher> f_b_vertices;
						TopExp::MapShapes(f_b, TopAbs_VERTEX, f_b_vertices);

						bool all_vertices_behind_f_b = true;

						// Check if all 'other' vertices in b are pointing
						// away from the face in a. So that a boolean subtraction
						// would not alter a.
						for (int j = 1; j <= b_vertices.Extent(); ++j) {
							if (!f_b_vertices.Contains(b_vertices(j))) {
								auto p = BRep_Tool::Pnt(TopoDS::Vertex(b_vertices(j)));
								if ((p.XYZ() - p_a.XYZ()).Dot(v_a.XYZ()) < prec * 10.) {
									all_vertices_behind_f_b = false;
									break;
								}
							}
						}

						if (all_vertices_behind_f_b) {
							is_touching = true;
							break;
						}

					}
				}
			}

			if (is_touching) {
				break;
			}
		}

		if (!is_touching) {
			c.Append(it.Value());
		} else {
			++N;
		}
	}

	return N;
}

bool ifcopenshell::geom::util::boolean_subtraction_2d_using_builder(const TopoDS_Shape & a_input, const NCollection_List<TopoDS_Shape> & b_input, TopoDS_Shape & result, double eps, ifcopenshell::logger& logger) {
	ifcopenshell::geom::impl::ub_tree<int> edge_tree;

	NCollection_List<TopoDS_Shape> ab_input = b_input;
	ab_input.Prepend(a_input);

	NCollection_List<TopoDS_Shape>::Iterator it(ab_input);
	int shape_index = 0;
	int edge_index = 0;
	std::map<int, int> edge_index_to_shape_index;

	std::vector<TopoDS_Shape> shapes;
	std::vector<std::pair<int, TopoDS_Edge>> edges;
	// First is the outer wire
	std::vector<TopoDS_Wire> wires;

	for (; it.More(); it.Next(), ++shape_index) {
		if (it.Value().ShapeType() != TopAbs_FACE) {
			return false;
		}

		const TopoDS_Face& f = TopoDS::Face(it.Value());
		TopoDS_Wire outer_wire;

		if (shape_index == 0) {
			outer_wire = BRepTools::OuterWire(f);
			wires.push_back(outer_wire);
		}

		size_t num_wires = 0;
		TopoDS_Iterator it2(it.Value());
		for (; it2.More(); it2.Next()) {
			++num_wires;

			if (outer_wire.IsNull() || !it2.Value().IsSame(outer_wire)) {
				wires.push_back(TopoDS::Wire(it2.Value()));

				if (shape_index == 0 && num_wires > 0) {
					// An inner wire on the first operand face: reverse, because
					// MakeFace expects inner boundaries to be added as bounded
					// areas.
					wires.back().Reverse();
				}
			}
		}

		if (num_wires > 1 && shape_index != 0) {
			// The first operand can have inner wires, but the others
			// can't because a inner wire would result in an additional
			// outer wire for the result.
			return false;
		}

		shapes.push_back(it.Value());
		TopExp_Explorer exp(it.Value(), TopAbs_EDGE);
		for (; exp.More(); exp.Next(), ++edge_index) {
			edge_tree.add(edge_index, exp.Current());
			edge_index_to_shape_index[edge_index] = shape_index;
			edges.push_back({ shape_index, TopoDS::Edge(exp.Current()) });
		}
	}

	shape_index = 0;
	edge_index = 0;

	it.Initialize(ab_input);
	for (; it.More(); it.Next(), ++shape_index) {
		TopExp_Explorer exp(it.Value(), TopAbs_EDGE);
		for (; exp.More(); exp.Next(), ++edge_index) {
			Bnd_Box b;
			BRepBndLib::Add(exp.Current(), b);
			b.Enlarge(eps);

			for (auto& candidate_index : edge_tree.select_box(b)) {
				if (candidate_index == edge_index) {
					// Skip self-selection
					continue;
				}

				if (edges[candidate_index].first == shape_index) {
					// Skip edges of the same operand
					continue;
				}

				const TopoDS_Edge& e0 = TopoDS::Edge(exp.Current());
				const TopoDS_Edge& e1 = edges[candidate_index].second;

				double u11, u12, u21, u22, U1, U2;

				GeomAPI_ExtremaCurveCurve ecc(
					BRep_Tool::Curve(e0, u11, u12),
					BRep_Tool::Curve(e1, u21, u22)
				);

				if (!ecc.Extrema().IsParallel() && ecc.NbExtrema() >= 1) {
					// @todo: extend this to work in case of multiple extrema and curved segments.

					for (int extrema_index = 1; extrema_index <= ecc.NbExtrema(); ++extrema_index) {
						gp_Pnt p1, p2;
						ecc.Points(extrema_index, p1, p2);

						// #3616 Only take into account orthogonal distance between closest points on curve
						// to see whether inside tolerance. Current DY is hardcoded. The sensible default
						// for walls.
						gp_Vec vec(p1, p2);
						double d = vec.Dot(gp::DY());
						gp_Vec projected = d * gp::DY();
						gp_Vec ortho_remainder = vec - projected;
						double ortho_distance = ortho_remainder.Magnitude();

						const bool unbounded_intersects = ortho_distance < eps;
						if (unbounded_intersects) {
							ecc.Parameters(extrema_index, U1, U2);

							if (u11 > u12) {
								std::swap(u11, u12);
							}
							if (u21 > u22) {
								std::swap(u21, u22);
							}

							/// @todo: tfk: probably need different thresholds on non-linear curves
							u11 -= eps;
							u12 += eps;
							u21 -= eps;
							u22 += eps;

							if (u11 < U1 && U1 < u12 && u21 < U2 && U2 < u22) {
								// Edge curves belonging to different operands intersect, don't process
								// using builder.
								logger.notice("GEO", 123, "Intersecting boundaries");
								return false;
							}
						}
					}
				}
			}
		}
	}

	// Only inner wires are considered that are directly contained in the outer wire
	// Redundant subtractions are eliminated.

	std::vector<bool> redundant(wires.size(), false);

	std::vector<TopoDS_Face> wire_faces;
	wire_faces.reserve(wires.size());

	std::vector<std::unique_ptr<BRepTopAdaptor_FClass2d>> wire_clss;
    wire_clss.reserve(wires.size());

	std::vector<std::unique_ptr<ShapeAnalysis_Surface>> sass;
	sass.reserve(wires.size());

	for (auto& w : wires) {
		wire_faces.push_back(BRepBuilderAPI_MakeFace(w).Face());
		wire_clss.emplace_back(std::make_unique<BRepTopAdaptor_FClass2d>(wire_faces.back(), eps));
		sass.push_back(std::make_unique<ShapeAnalysis_Surface>(BRep_Tool::Surface(wire_faces.back())));
	}

	// First check for containment in outer wire
	for (auto wire_it = ++wires.begin(); wire_it != wires.end(); ++wire_it) {
		// Considering a single vertex is sufficient because we have already
		// guaranteed that the edges of different operands do not cross.
		TopoDS_Iterator it_ed(*wire_it);
		auto& ed = it_ed.Value();

		TopoDS_Iterator it_v(ed);
		auto& v = TopoDS::Vertex(it_v.Value());

		auto pnt = BRep_Tool::Pnt(v);
		auto p2d = sass[0]->ValueOfUV(pnt, eps);
		if (wire_clss[0]->Perform(p2d) != TopAbs_IN) {
			// A wire is not contained in the outer wire, it's a subtraction without
			// any effect and marked as redundant. Feeding it to the builder algo
			// will likely cause problems.
		redundant[std::distance(wires.begin(), wire_it)] = true;
			logger.notice("GEO", 124, "Subtraction operand outside of outer bound");
		}
	}

	// Now build a tree to find inner wires contained in other inner wires
	// NB first wire is *not* in this tree
	ifcopenshell::geom::impl::ub_tree<int> wire_tree;
	for (size_t wire_index = 1; wire_index < wires.size(); ++wire_index) {
		wire_tree.add(static_cast<int>(wire_index), wires[wire_index]);
	}

	for (size_t wire_index = 1; wire_index < wires.size(); ++wire_index) {
		Bnd_Box b;
		BRepBndLib::Add(wires[wire_index], b);
		b.Enlarge(eps);

		// We're only selecting operands completely within b because we
		// have already guaranteed they do not intersect. So they are
		// either fully in or out. Selecting with complete_within=true
		// will filter out some unnecessary cases. It also means we need
		// that due this asymmetry we need to process all pairs of wire
		// indices and not just the pairs where the first element is less
		// than the second element.
		for (auto& other_index : wire_tree.select_box(b, true)) {
			// other_index is fully contained in wire_index
			if (wire_index == static_cast<size_t>(other_index)) {
				continue;
			}

			TopoDS_Iterator it_ed(wires[other_index]);
			auto& ed = it_ed.Value();

			TopoDS_Iterator it_v(ed);
			auto& v = TopoDS::Vertex(it_v.Value());

			auto pnt = BRep_Tool::Pnt(v);
			auto p2d = sass[wire_index]->ValueOfUV(pnt, eps);
			if (wire_clss[wire_index]->Perform(p2d) == TopAbs_IN) {
				// A wire is contained within another operand
				redundant[other_index] = true;
				logger.notice("GEO", 125, "Subtraction operand contained in other");
			}
		}
	}

	BRepBuilderAPI_MakeFace mf(wire_faces[0]);
	for (size_t wire_index = 1; wire_index < wires.size(); ++wire_index) {
		if (!redundant[wire_index]) {
			mf.Add(TopoDS::Wire(wires[wire_index].Reversed()));
		}
	}
	result = mf.Face();

	return true;
}

void ifcopenshell::geom::util::points_on_planar_face_generator::reset() {
	i = j = (int)inset_;
}

bool ifcopenshell::geom::util::points_on_planar_face_generator::operator()(gp_Pnt& p) {
	while (j < N) {
		double u = u0 + (u1 - u0) * i / N;
		double v = v0 + (v1 - v0) * j / N;

		i++;
		if (i == N) {
			i = 0;
			j++;
		}

		// Specifically does not consider ON
		if (cls_.Perform(gp_Pnt2d(u, v)) == TopAbs_IN) {
			plane_->D0(u, v, p);
			return true;
		}
	}

	return false;
}


namespace {
	struct planar_face {
		gp_Pln pln;
		Bnd_Box box;
	};

	std::vector<planar_face> planar_faces(const TopoDS_Shape& s) {
		std::vector<planar_face> fs;
		for (TopExp_Explorer exp(s, TopAbs_FACE); exp.More(); exp.Next()) {
			const TopoDS_Face& f = TopoDS::Face(exp.Current());
			auto plane = Handle(Geom_Plane)::DownCast(BRep_Tool::Surface(f));
			if (plane.IsNull()) {
				continue;
			}
			planar_face pf;
			pf.pln = plane->Pln();
			BRepBndLib::Add(f, pf.box, false);
			fs.push_back(pf);
		}
		return fs;
	}
}

bool ifcopenshell::geom::util::drifting_contact(const TopoDS_Shape& a, const TopoDS_Shape& b, double prec, gp_Pln& face_a, gp_Pln& face_b, double& drift) {
	// A tool face that touches an operand face along a line and drifts away from it at a
	// small angle (an export rounding the plane normal) is coincident within prec on one
	// part of the contact and crossing on the rest, which OpenCASCADE's face/face
	// intersection does not reconcile (#349). Report the pair with the largest drift so
	// the caller can turn the tool onto the operand face.
	const double cos_parallel = std::cos(0.01);
	const auto fas = planar_faces(a);
	const auto fbs = planar_faces(b);
	drift = 0.;
	for (const auto& fa : fas) {
		for (const auto& fb : fbs) {
			if (std::abs(fa.pln.Axis().Direction().Dot(fb.pln.Axis().Direction())) < cos_parallel) {
				continue;
			}
			// The gap between two planes is linear, so over the shared extent of the
			// two faces its extremes are at the corners of the overlap of their boxes.
			double lo[2][3], hi[2][3];
			fa.box.Get(lo[0][0], lo[0][1], lo[0][2], hi[0][0], hi[0][1], hi[0][2]);
			fb.box.Get(lo[1][0], lo[1][1], lo[1][2], hi[1][0], hi[1][1], hi[1][2]);
			double o0[3], o1[3];
			bool apart = false;
			for (int k = 0; k < 3; ++k) {
				o0[k] = (std::max)(lo[0][k], lo[1][k]);
				o1[k] = (std::min)(hi[0][k], hi[1][k]);
				if (o0[k] > o1[k] + prec) {
					apart = true;
				}
			}
			if (apart) {
				continue;
			}
			const gp_Dir& na = fa.pln.Axis().Direction();
			double dmin = std::numeric_limits<double>::infinity(), dmax = 0.;
			for (int i = 0; i < 8; ++i) {
				gp_Pnt p(i & 1 ? o1[0] : o0[0], i & 2 ? o1[1] : o0[1], i & 4 ? o1[2] : o0[2]);
				// Project the corner onto the first plane before measuring to the second.
				const double h = gp_Vec(fa.pln.Location(), p).Dot(na);
				p.Translate(gp_Vec(na) * -h);
				const double d = fb.pln.Distance(p);
				dmin = (std::min)(dmin, d);
				dmax = (std::max)(dmax, d);
			}
			if (dmin < prec && dmax > drift) {
				drift = dmax;
				face_a = fa.pln;
				face_b = fb.pln;
			}
		}
	}
	return drift > prec;
}

bool ifcopenshell::geom::util::boolean_operation(const boolean_settings& settings, const TopoDS_Shape& a_input, const NCollection_List<TopoDS_Shape>& b_input, BOPAlgo_Operation op, TopoDS_Shape& result, double fuzziness) {
	using namespace std::string_literals;

	const bool do_unify = true;
	const bool do_subtraction_eliminate_disjoint_bbox = true;
	const bool do_subtraction_eliminate_touching = true;
	const bool do_subtraction_eliminate_narrow = true;
	const bool do_attempt_2d_boolean = settings.attempt_2d;
	const bool debug = settings.debug;

	std::string debug_identifier;
	if (debug) {
		static thread_local size_t operation_counter_ = 0;
		std::stringstream ss;
		ss << "bool-" << std::this_thread::get_id() << "-" << (operation_counter_++);
		debug_identifier = ss.str();
		settings.log().notice("GEO", 126, "Boolean debug identifier: " + debug_identifier);
	}

	if (fuzziness < 0.) {
		fuzziness = settings.precision / 100.;
	}

	/*
	{
		TopoDS_Compound C;
		BRep_Builder BB;
		BB.MakeCompound(C);

		BB.Add(C, a_input);

		TopTools_ListIteratorOfListOfShape it(b_input);
		for (; it.More(); it.Next()) {
			BB.Add(C, it.Value());
		}

		result = C;
	}

	return true;
	*/

	// @todo, it does seem a bit odd, we first triangulate non-planar faces
	// to later unify them again. Can we make this a bit more intelligent?
	TopoDS_Shape a;
    NCollection_List<TopoDS_Shape> b;

	if (do_unify) {
		PERF("boolean operation: unifying operands", settings.log());

		a = unify(a_input, fuzziness * 1000.);

		settings.log().message(
			ifcopenshell::logger::LOG_DEBUG, "GEO", 127,
			"Simplified operand A from "s +
			std::to_string(count(a_input, TopAbs_FACE)) +
			" to "s +
			std::to_string(count(a, TopAbs_FACE))
		);

		{
			NCollection_List<TopoDS_Shape>::Iterator it(b_input);
			for (; it.More(); it.Next()) {
				b.Append(unify(it.Value(), fuzziness));
				settings.log().message(
					ifcopenshell::logger::LOG_DEBUG, "GEO", 128,
					"Simplified operand B from "s +
					std::to_string(count(it.Value(), TopAbs_FACE)) +
					" to "s +
					std::to_string(count(b.Last(), TopAbs_FACE))
				);
			}
		}
	} else {
		a = a_input;
		b = b_input;
	}

	bool is_2d = count(a, TopAbs_FACE) > 0 && count(a, TopAbs_SHELL) == 0;

	bool success = false;
	std::unique_ptr<BRepAlgoAPI_BooleanOperation> builder;
	NCollection_List<TopoDS_Shape> b_tmp;

	if (op == BOPAlgo_CUT) {
		builder.reset(new BRepAlgoAPI_Cut());

		if (do_subtraction_eliminate_disjoint_bbox) {
			PERF("boolean subtraction: eliminate disjoint bbox", settings.log());

			auto N = bounding_box_overlap(fuzziness, a, b, b_tmp);
			if (N) {
				settings.log().notice("GEO", 129, "Eliminated " + std::to_string(N) + " disjoint operands");
				std::swap(b, b_tmp);
			}
		}

		if (!is_2d && do_subtraction_eliminate_touching) {
			PERF("boolean subtraction: eliminate touching", settings.log());

			b_tmp.Clear();
			auto N = eliminate_touching_operands(fuzziness, a, b, b_tmp);
			if (N) {
				settings.log().notice("GEO", 130, "Eliminated " + std::to_string(N) + " touching operands");
				std::swap(b, b_tmp);
			}
		}

		if (!is_2d && do_subtraction_eliminate_narrow) {
			PERF("boolean subtraction: eliminate narrow", settings.log());

			b_tmp.Clear();
			// Boolean fuzziness starts at precision / 100. Start the geometric
			// sliver threshold at model precision and increase both tenfold on
			// every retry. Filter before computing the remaining feature limit.
			auto N = eliminate_narrow_operands(fuzziness * 100., b, b_tmp, settings.log());
			if (N) {
				settings.log().notice("GEO", 131, "Eliminated " + std::to_string(N) + " narrow operands");
				std::swap(b, b_tmp);
			}
		}

	} else if (op == BOPAlgo_COMMON) {
		builder.reset(new BRepAlgoAPI_Common());
	} else if (op == BOPAlgo_FUSE) {
		builder.reset(new BRepAlgoAPI_Fuse());
	} else {
		return false;
	}

	if (b.Extent() == 0) {
		settings.log().warning("GEO", 132, "No other operands remaining, using first operand");
		result = a;
		return true;
	}

	if (!is_2d && ifcopenshell::logger::LOG_NOTICE >= settings.log().verbosity()) {
		PERF("preliminary manifoldness check", settings.log());

		if (!a.IsNull()) {
			settings.log().notice("GEO", 133, "Operand A is " + (is_manifold(a) ? ""s : "non-"s) + "manifold");
		}

		NCollection_List<TopoDS_Shape>::Iterator it(b);
		for (int i = 0; it.More(); it.Next(), ++i) {
			settings.log().notice("GEO", 134, "Operand B " + std::to_string(i) + " is " + (is_manifold(it.Value()) ? ""s : "non-"s) + "manifold");
		}
	}

	// Find a sensible value for the fuzziness, based on precision
	// and limited by edge lengths and vertex-edge distances.
	double min_length_orig;

	{
		PERF("boolean operation: min edge length", settings.log());

		min_length_orig = min_edge_length(a);
		NCollection_List<TopoDS_Shape>::Iterator it(b);
		for (; it.More(); it.Next()) {
			double d = min_edge_length(it.Value());
			if (d < min_length_orig) {
				min_length_orig = d;
			}
		}
	}

	{
		PERF("boolean operation: min vertex-edge dist", settings.log());

		double d = min_vertex_edge_distance(a, settings.precision, min_length_orig);
		if (d < min_length_orig) {
			min_length_orig = d;
		}

		NCollection_List<TopoDS_Shape>::Iterator it(b);
		for (; it.More(); it.Next()) {
			d = min_vertex_edge_distance(it.Value(), settings.precision, min_length_orig);
			if (d < min_length_orig) {
				min_length_orig = d;
			}
		}
	}

	const double fuzz = (std::min)(min_length_orig / 3., fuzziness);

	{
		std::ostringstream message;
		message << "Used fuzziness: " << fuzz << ", requested fuzziness=" << fuzziness
			<< ", minimum operand feature=" << min_length_orig;
		settings.log().notice("GEO", 135, message.str());
	}

	const double new_fuzziness = fuzziness * 10.;
	const bool allow_retry = new_fuzziness - 1e-15 <= settings.precision * 10000. && new_fuzziness < min_length_orig;

	NCollection_List<TopoDS_Shape> s1s;
	s1s.Append(copy_operand(a));

	if (debug) {
        NCollection_List<TopoDS_Shape>* lists[2] = {&s1s, &b};
		static std::string operand_names[2] = { "a", "b" };
		for (int i = 0; i < 2; ++i) {
            NCollection_List<TopoDS_Shape>::Iterator it(*lists[i]);
			for (int j = 0; it.More(); it.Next(), ++j) {
				std::string fn = debug_identifier + "-" + operand_names[i] + "-" + std::to_string(j) + ".brep";
				BRepTools::Write(it.Value(), fn.c_str());
			}
		}
	}

	if (op == BOPAlgo_CUT) {
		TopoDS_Face a_face;
		std::pair<double, double> a_interval;

		NCollection_List<TopoDS_Shape> b_faces, b_remainder_3d;

		bool is_extrusion_a = false;
		if (do_attempt_2d_boolean) {
			PERF("boolean subtraction: extrusion check", settings.log());

			is_extrusion_a = is_extrusion(gp::DY(), a, a_face, a_interval);
		}

		if (is_extrusion_a) {
			settings.log().notice("GEO", 136, "Operand A 1/1 is an extrusion");

			NCollection_List<TopoDS_Shape>::Iterator it(b);
			for (int nb = 1; it.More(); it.Next(), ++nb) {
				bool process_2d = false;
				TopoDS_Face b_face;
				std::pair<double, double> b_interval;

				bool is_extrusion_b;
				{
					PERF("boolean subtraction: extrusion check", settings.log());

					is_extrusion_b = is_extrusion(gp::DY(), it.Value(), b_face, b_interval);
				}

				if (is_extrusion_b) {
					settings.log().notice("GEO", 137, "Operand B " + std::to_string(nb) + "/" + std::to_string(b.Extent()) + " is an extrusion");

					if (b_interval.first < a_interval.first + (fuzz * 100.) && b_interval.second > a_interval.second - (fuzz * 100.)) {
						settings.log().notice("GEO", 138, "Operand B creates a through hole");

						// Align b with a operand
						gp_Trsf trsf;
						trsf.SetTranslation(gp_Vec(gp::DY()) * (a_interval.first - b_interval.first));

						b_faces.Append(b_face.Moved(trsf));
						process_2d = true;
					}
				}

				if (!process_2d) {
					b_remainder_3d.Append(it.Value());
				}
			}

			if (b_faces.Extent()) {
				TopoDS_Shape face_result;

				bool boolean_op_2d_success;
				{
					PERF("boolean operation: 2d builder", settings.log());
					// First try using face builder

					boolean_op_2d_success = boolean_subtraction_2d_using_builder(a_face, b_faces, face_result, fuzziness, settings.log());
				}

				if (!boolean_op_2d_success) {
					PERF("boolean operation: 2d", settings.log());
					// Retry using generic 2d using boolean algo on faces

					boolean_op_2d_success = boolean_operation(settings, a_face, b_faces, op, face_result, fuzziness);
				}

				if (boolean_op_2d_success) {
					PERF("boolean operation: 2d to 3d", settings.log());

					BRepPrimAPI_MakePrism mp(face_result, gp_Vec(gp::DY()) * (a_interval.second - a_interval.first));
					if (mp.IsDone()) {
						if (b_remainder_3d.Extent()) {
							settings.log().notice("GEO", 139, std::to_string(b_remainder_3d.Extent()) + " operands remaining to process in 3D");
							b = b_remainder_3d;
							s1s.Clear();
							s1s.Append(mp.Shape());
						} else {
							settings.log().notice("GEO", 140, "Processed fully in 2D");
							result = mp.Shape();
							return true;
						}
					} else {
						settings.log().notice("GEO", 141, "Failed to extrude 2D boolean result. Retrying in 3D.");
					}
				} else {
					settings.log().notice("GEO", 142, "Failed to perform 2D boolean operation. Retrying in 3D.");
				}
			} else {
				settings.log().notice("GEO", 143, "No second operands can be processed as 2D inner bounds. Retrying in 3D.");
			}
		}
	}

#if OCC_VERSION_HEX >= 0x70000
	builder->SetNonDestructive(true);
#endif
	builder->SetFuzzyValue(fuzz);
	builder->SetArguments(s1s);
	// We use our own multi-threading in ifcopenshell on a per-product basis
    builder->SetRunParallel(false);
	copy_operand(b, b_tmp);
	std::swap(b, b_tmp);
	builder->SetTools(b);
	{
		PERF("boolean operation: build", settings.log());

		builder->Build();
	}
	if (builder->IsDone()) {
		if (builder->DSFiller()->HasWarning(STANDARD_TYPE(BOPAlgo_AlertBadPositioning)) && !TopoDS_Iterator(*builder).More()) {
			settings.log().notice("GEO", 145, "Builder reports bad positioning and result is empty");
			success = false;
		} else {
			TopoDS_Shape r = *builder;
			bool dropped_internal_edges = false;

			{
				PERF("boolean operation: shape healing", settings.log());

				dropped_internal_edges = remove_dangling_internal_edges(r);

				ShapeFix_Shape fix(r);
				try {
					fix.SetMaxTolerance(fuzz);
					fix.Perform();
					r = fix.Shape();
				} catch (...) {
					settings.log().error("GEO", 146, "Shape healing failed on boolean result");
				}
			}

			{
				PERF("boolean operation: shape analysis", settings.log());

				BRepCheck_Analyzer ana(r);
				success = ana.IsValid() != 0;

				if (!success) {
					settings.log().notice("GEO", 147, "Boolean operation yields invalid result");

					std::stringstream str;
					bool any_emitted = false;

					std::function<void(const TopoDS_Shape&)> dump;
					dump = [&ana, &str, &dump, &any_emitted](const TopoDS_Shape& s) {
						if (!ana.Result(s).IsNull()) {
                            NCollection_List<BRepCheck_Status>::Iterator itl;
							itl.Initialize(ana.Result(s)->Status());
							for (; itl.More(); itl.Next()) {
								if (itl.Value() != BRepCheck_NoError) {
									if (any_emitted) {
										str << ", ";
									}
									BRepCheck::Print(itl.Value(), str);
									str.seekp(str.tellp() - (std::streamoff)1);
									str << " on ";
									TopAbs::Print(s.ShapeType(), str);
									any_emitted = true;
								}
							}
						}
						for (TopoDS_Iterator it(s); it.More(); it.Next()) {
							dump(it.Value());
						}
					};

					dump(r);

					settings.log().notice("GEO", 148, str.str());
				}
			}

			if (success && op == BOPAlgo_CUT && count(r, TopAbs_SOLID) > count(a, TopAbs_SOLID)) {
				PERF("boolean operation: glued sliver solid check", settings.log());

				// The merged wedge is thinner than the tolerance OCCT applied to the
				// section, which is orders of magnitude above the precision; the
				// face-face interference check below distrusts distances under ten
				// times the default precision, use the same bound for the thickness.
				const double max_thickness = settings.precision * 10.;
				const auto slivers = glued_sliver_solids(r, max_thickness);
				if (!slivers.IsEmpty()) {
					std::ostringstream message;
					message << "Boolean result has " << slivers.Extent() << " solid(s) thinner than " << max_thickness
						<< " m glued to a thicker solid along an edge; the manifoldness check does not see edges shared between shells";
					settings.log().notice("GEO", 155, message.str());
					if (settings.eliminate_slivers) {
						BRepTools_ReShape reshape;
						for (int i = 1; i <= slivers.Extent(); ++i) {
							reshape.Remove(slivers.FindKey(i));
						}
						r = reshape.Apply(r);
						settings.log().notice("GEO", 177, "Removed " + std::to_string(slivers.Extent()) + " glued sliver solid(s) from the boolean result (eliminate-slivers)");
					}
				}
			}

			if (success) {

				{
					PERF("boolean operation: manifoldness check", settings.log());

					success = !is_manifold(a) || is_manifold(r);
				}

				if (!success) {
					PERF("boolean operation: manifoldness check exemption", settings.log());

					// An exemption for the requirement to be manifold: When the cut operands have overlapping edge belonging to faces that do not overlap.
					bool operands_nonmanifold = false;
					if (op == BOPAlgo_CUT) {
                        NCollection_IndexedMap<TopoDS_Shape, TopTools_ShapeMapHasher> edges;
                        NCollection_IndexedDataMap<TopoDS_Shape, NCollection_List<TopoDS_Shape>, TopTools_ShapeMapHasher> map;
                        for (NCollection_List<TopoDS_Shape>::Iterator it2(b); it2.More(); it2.Next()) {
							auto& bb = it2.Value();
							TopExp::MapShapes(bb, TopAbs_EDGE, edges);
							TopExp::MapShapesAndAncestors(bb, TopAbs_EDGE, TopAbs_FACE, map);
						}
						ifcopenshell::geom::impl::ub_tree<int> tree;
						for (int i = 1; i <= edges.Extent(); ++i) {
							tree.add(i, edges.FindKey(i));
						}
						for (int i = 1; i <= edges.Extent(); ++i) {
							const TopoDS_Edge& ei = TopoDS::Edge(edges.FindKey(i));
							Bnd_Box bb;
							BRepBndLib::Add(ei, bb);
							bb.Enlarge(fuzziness);
							auto ii = tree.select_box(bb, false);
							for (int j : ii) {
								if (j != i) {
									const TopoDS_Edge& ej = TopoDS::Edge(edges.FindKey(j));
									ShapeAnalysis_Edge sae;
									double f = fuzziness;
									bool edges_overlapping = sae.CheckOverlapping(ei, ej, f, 0.) ||
										sae.CheckOverlapping(ej, ei, f, 0.);

									if (edges_overlapping) {
										auto faces_i = map.FindFromKey(edges.FindKey(i));
										auto faces_j = map.FindFromKey(edges.FindKey(j));
										bool overlap = false;
										for (NCollection_List<TopoDS_Shape>::Iterator it4(faces_i); it4.More(); it4.Next()) {
											auto& fi = it4.Value();
											for (NCollection_List<TopoDS_Shape>::Iterator it2(faces_j); it2.More(); it2.Next()) {
												auto& fj = it2.Value();
												if (faces_overlap(TopoDS::Face(fi), TopoDS::Face(fj))) {
													overlap = true;
												}
											}
											if (overlap) {
												break;
											}
										}
										operands_nonmanifold = !overlap;
										break;
									}
								}
							}
							if (operands_nonmanifold) {
								break;
							}
						}
					}
					success = operands_nonmanifold;
					if (success) {
						settings.log().notice("GEO", 414,
							"Accepting non-manifold boolean result under the overlapping-input-edges exemption");
					}
				}

				if (success) {

					bool all_faces_included_in_result = true;
					bool has_open_shells = false;

					if (op == BOPAlgo_CUT) {
						PERF("boolean operation: open shell face addition check", settings.log());

						for (TopExp_Explorer exp(a, TopAbs_SHELL); exp.More(); exp.Next()) {
							if (!exp.Current().Closed()) {
								// This 'face addition check' is only done when the first operand
								// contains open shells (which was initially the aim of this check
								// see #1472).
								// Later in #1914 we found that the logic to apply openings in groups
								// of similar edge lengths can create a situation of inner voids, which
								// trigger a false positive in this check. This could have also been
								// solved below by checking whether the opening(s) are included as a
								// unmodified (interior) shell within a solid of multiple shells.
								// Checking for open shells in first operand was quicker and more
								// straightforward. The question still is whether in cases like #1472
								// we need to first try the boolean union as solid/solid interference
								// to trigger this case or whether we can immediately proceed to a face/
								// solid operation.
								has_open_shells = true;
								break;
							}
						}

						if (has_open_shells) {
                            NCollection_IndexedMap<TopoDS_Shape, TopTools_ShapeMapHasher> faces;
							TopExp::MapShapes(r, TopAbs_FACE, faces);
							for (TopExp_Explorer exp(a, TopAbs_FACE); exp.More(); exp.Next()) {
								auto& f = TopoDS::Face(exp.Current());
								if (!faces.Contains(f)) {
									all_faces_included_in_result = false;
									break;
								}
							}
						} else {
							all_faces_included_in_result = false;
						}
					}

					int result_n_faces = count(r, TopAbs_FACE);
					int first_op_n_faces = count(a, TopAbs_FACE);

					if (op == BOPAlgo_CUT && subtraction_removed_nothing(a, b, r, settings.precision)) {
						success = false;
						settings.log().notice("GEO", 144, "Boolean subtraction left the first operand unchanged while a tool reaches into it");
					} else if (dropped_internal_edges && solids_share_face(r)) {
						// Without the dangling edges this result would have been accepted
						// although the first operand was split along a tool face with
						// nothing removed. A higher fuzziness resolves the coincidence.
						success = false;
						settings.log().notice("GEO", 155, "Boolean result discarded because its solids share a face");
					} else if (op == BOPAlgo_CUT && has_open_shells && all_faces_included_in_result && result_n_faces > first_op_n_faces) {
						success = false;
						settings.log().notice("GEO", 149, "Boolean result discarded because subtractions results in only the addition of faces");
					} else {
						// when there are edges or vertex-edge distances close to the used fuzziness, the
						// output is not trusted and the operation is attempted with a higher fuzziness.
						int reason = 0;
						double v;

						{
							PERF("boolean operation: result min edge length check", settings.log());

							if ((v = min_edge_length(r)) < fuzziness * 3.) {
								reason = 0;
								success = false;

								goto skip_further_checks;
							}
						}

						{
							PERF("boolean operation: result min vertex-edge dist check", settings.log());

							if ((v = min_vertex_edge_distance(r, settings.precision, fuzziness * 3.)) < fuzziness * 3.) {
								reason = 1;
								success = false;

								goto skip_further_checks;
							}
						}

						{
							PERF("boolean operation: result min face-face dist check", settings.log());

							if ((v = min_face_face_distance(r, 1.e-4)) < 1.e-4) {
								// #2095 Check if this distance wasn't already realized in the input first operand.
								if (v < min_face_face_distance(a, 1.e-4)) {
									reason = 2;
									success = false;
								}
							}
						}

					skip_further_checks:
						if (!success) {
							static const char* const reason_strings[] = { "edge length", "vertex-edge", "face-face" };
							std::stringstream str;
							str << "Boolean operation result failing " << reason_strings[reason] << " interference check, with fuzziness " << fuzziness << " with length " << v;
							settings.log().notice("GEO", 150, str.str());
						}
					}

					if (success) {
						result = r;
					}

				} else {
					settings.log().notice("GEO", 151, "Boolean operation yields non-manifold result");
					if (debug) BRepTools::Write(r, (debug_identifier + "-nonmanifold-result.brep").c_str());
				}
			}
		}
	} else {
		std::stringstream str;

#if OCC_VERSION_HEX >= 0x70200

		if (builder->HasError(STANDARD_TYPE(BOPAlgo_AlertBOPNotAllowed))) {
			settings.log().error("GEO", 152, "Invalid operands. Using first operand");
			result = a;
			success = true;
		}
#endif

#if OCC_VERSION_HEX >= 0x70000
		builder->DumpErrors(str);
#else
		str << "Error code: " << builder->ErrorStatus();
#endif
		std::string str_str = str.str();
		if (str_str.size()) {
			settings.log().notice("GEO", 153, str_str);
		}
	}
	if (!success) {
		if (allow_retry) {
			// Restart with all operands, `b` is assigned b_remainder_3d when processing (partially in 2d)
			return boolean_operation(settings, a_input, b_input, op, result, new_fuzziness);
		} else {
			std::ostringstream message;
			message << "No longer attempting boolean operation with higher fuzziness: next fuzziness=" << new_fuzziness
				<< ", precision limit=" << settings.precision * 10000. << ", minimum operand feature=" << min_length_orig;
			settings.log().notice("GEO", 154, message.str());
		}
	}
	if (debug && success && !result.IsNull()) BRepTools::Write(result, (debug_identifier + "-result.brep").c_str());
	return success && !result.IsNull();
}

bool ifcopenshell::geom::util::boolean_operation(const boolean_settings& settings, const TopoDS_Shape& a, const TopoDS_Shape& b, BOPAlgo_Operation op, TopoDS_Shape& result, double fuzziness) {
	NCollection_List<TopoDS_Shape> bs;
	bs.Append(b);
	return boolean_operation(settings, a, bs, op, result, fuzziness);
}

TopoDS_Shape ifcopenshell::geom::util::ensure_fit_for_subtraction(const TopoDS_Shape& shape, double tol) {
	const bool is_comp = is_compound_of_faces(shape);
	if (!is_comp) {
		return shape;
	}

    // An IFC advanced/faceted BRep with voids results into a compound of compounds, each representing a shell.
    bool has_nested_compounds = true;
    for (TopoDS_Iterator it(shape); it.More(); it.Next()) {
        has_nested_compounds &= it.Value().ShapeType() == TopAbs_COMPOUND;
    }
    if (has_nested_compounds) {
        std::vector<TopoDS_Shape> children;
        for (TopoDS_Iterator it(shape); it.More(); it.Next()) {
            if (!is_compound_of_faces(it.Value())) {
                return shape;
            }
            auto child = ensure_fit_for_subtraction(it.Value(), tol);
            if (!TopExp_Explorer(child, TopAbs_SHELL).More()) {
                return shape;
            }
            children.push_back(child);
        }
        // The taxonomy maps the external shell first. Define this macro to infer it
        // instead from the child whose bounding box extends furthest along +X.
        std::size_t exterior = 0;
#ifdef IFCOPENSHELL_BREP_VOID_EXTERIOR_BY_MAX_X
        double maximum_x = -std::numeric_limits<double>::infinity();
        for (std::size_t i = 0; i < children.size(); ++i) {
            Bnd_Box box;
            BRepBndLib::Add(children[i], box);
            if (box.IsVoid() || box.IsOpenXmax()) {
                return shape;
            }
            const double x = box.CornerMax().X();
            if (x > maximum_x) {
                maximum_x = x;
                exterior = i;
            }
        }
#endif
        BRep_Builder builder;
        TopoDS_Solid solid;
        builder.MakeSolid(solid);
        for (std::size_t i = 0; i < children.size(); ++i) {
            auto& child = children[i];
            BRepClass3d_SolidClassifier classifier(child);
            classifier.PerformInfinitePoint(tol);
            const auto expected = i == exterior ? TopAbs_OUT : TopAbs_IN;
            if (classifier.State() != TopAbs_OUT && classifier.State() != TopAbs_IN) {
                return shape;
            }
            if (classifier.State() != expected) {
                child.Reverse();
            }
            for (TopExp_Explorer shells(child, TopAbs_SHELL); shells.More(); shells.Next()) {
                builder.Add(solid, shells.Current());
            }
        }
        return BRepCheck_Analyzer(solid).IsValid() ? solid : shape;
    }

    TopoDS_Shape solid_or_compound_of_solids;
	if (!create_solid_from_compound(shape, solid_or_compound_of_solids, tol)) {
		return shape;
	}

	return solid_or_compound_of_solids;
}
