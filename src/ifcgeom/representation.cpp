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

#include "representation.h"

#include <boost/graph/adjacency_list.hpp>
#include <boost/graph/connected_components.hpp>

#include <Eigen/Core>

#include <algorithm>
#include <cmath>
#include <memory>
#include <set>
#include <stdexcept>
#include <utility>

namespace {

enum class face_format {
	none,
	triangles,
	polyhedra_without_holes,
	polyhedra_with_holes
};

using triangulation = ifcopenshell::geom::triangulation;

face_format get_face_format(const triangulation& geometry) {
	const bool has_triangles = !geometry.faces().empty();
	const bool has_polyhedra_without_holes = !geometry.polyhedral_faces_without_holes().empty();
	const bool has_polyhedra_with_holes = !geometry.polyhedral_faces_with_holes().empty();
	const int populated_formats = static_cast<int>(has_triangles) + static_cast<int>(has_polyhedra_without_holes) +
		static_cast<int>(has_polyhedra_with_holes);
	if (populated_formats > 1) {
		throw std::logic_error("Triangulation contains multiple face encodings");
	}
	if (has_triangles) {
		return face_format::triangles;
	}
	if (has_polyhedra_without_holes) {
		return face_format::polyhedra_without_holes;
	}
	if (has_polyhedra_with_holes) {
		return face_format::polyhedra_with_holes;
	}
	return face_format::none;
}

std::size_t face_count(const triangulation& geometry, face_format format) {
	switch (format) {
	case face_format::triangles:
		if (geometry.faces().size() % 3 != 0) {
			throw std::logic_error("Triangulation face index array is not divisible by three");
		}
		return geometry.faces().size() / 3;
	case face_format::polyhedra_without_holes:
		return geometry.polyhedral_faces_without_holes().size();
	case face_format::polyhedra_with_holes:
		return geometry.polyhedral_faces_with_holes().size();
	default:
		return 0;
	}
}

triangulation::edge canonical_edge(int u, int v) {
	return u < v ? triangulation::edge(u, v) : triangulation::edge(v, u);
}

template <typename Fn>
void for_each_bound_edge(const std::vector<int>& bound, Fn&& fn) {
	if (bound.size() < 2) {
		return;
	}
	for (std::size_t i = 0; i < bound.size(); ++i) {
		fn(bound[i], bound[(i + 1) % bound.size()]);
	}
}

template <typename Fn>
void for_each_face_edge(const triangulation& geometry, face_format format, std::size_t face_index, Fn&& fn) {
	switch (format) {
	case face_format::triangles: {
		const auto& faces = geometry.faces();
		const std::size_t offset = face_index * 3;
		fn(faces[offset], faces[offset + 1]);
		fn(faces[offset + 1], faces[offset + 2]);
		fn(faces[offset + 2], faces[offset]);
		break;
	}
	case face_format::polyhedra_without_holes:
		for_each_bound_edge(geometry.polyhedral_faces_without_holes()[face_index], std::forward<Fn>(fn));
		break;
	case face_format::polyhedra_with_holes:
		for (const auto& bound : geometry.polyhedral_faces_with_holes()[face_index]) {
			for_each_bound_edge(bound, fn);
		}
		break;
	default:
		break;
	}
}

void check_vertex_index(const triangulation& geometry, int index) {
	const auto offset = static_cast<std::size_t>(index) * 3;
	if (index < 0 || offset + 2 >= geometry.verts().size()) {
		throw std::out_of_range("Triangulation contains an invalid vertex index");
	}
}

Eigen::Map<const Eigen::Vector3d> vertex(const triangulation& geometry, int index) {
	check_vertex_index(geometry, index);
	return Eigen::Map<const Eigen::Vector3d>(&geometry.verts()[static_cast<std::size_t>(index) * 3]);
}

Eigen::Vector3d bound_normal(const triangulation& geometry, const std::vector<int>& bound) {
	Eigen::Vector3d normal = Eigen::Vector3d::Zero();
	if (bound.size() < 3) {
		return normal;
	}
	for (std::size_t i = 0; i < bound.size(); ++i) {
		const auto current = vertex(geometry, bound[i]);
		const auto next = vertex(geometry, bound[(i + 1) % bound.size()]);
		normal.x() += (current.y() - next.y()) * (current.z() + next.z());
		normal.y() += (current.z() - next.z()) * (current.x() + next.x());
		normal.z() += (current.x() - next.x()) * (current.y() + next.y());
	}
	const double length = normal.norm();
	if (length > 0.) {
		normal /= length;
	}
	return normal;
}

Eigen::Vector3d face_normal(const triangulation& geometry, face_format format, std::size_t face_index) {
	switch (format) {
	case face_format::triangles: {
		const auto& faces = geometry.faces();
		const std::size_t offset = face_index * 3;
		return bound_normal(geometry, {faces[offset], faces[offset + 1], faces[offset + 2]});
	}
	case face_format::polyhedra_without_holes:
		return bound_normal(geometry, geometry.polyhedral_faces_without_holes()[face_index]);
	case face_format::polyhedra_with_holes: {
		const auto& bounds = geometry.polyhedral_faces_with_holes()[face_index];
		return bounds.empty() ? Eigen::Vector3d::Zero() : bound_normal(geometry, bounds.front());
	}
	default:
		return Eigen::Vector3d::Zero();
	}
}

} // namespace

ifcopenshell::geom::serialization::serialization(const native& native_geometry)
	: representation(native_geometry.settings(), native_geometry.entity(), native_geometry.id())
{
	for (auto it = native_geometry.begin(); it != native_geometry.end(); ++it) {
		int sid = -1;

		if (it->hasStyle()) {
            const auto& clr = it->style().get_color().ccomponents();
			surface_styles_.push_back(clr(0));
			surface_styles_.push_back(clr(1));
			surface_styles_.push_back(clr(2));

			sid = it->style().instance ? it->style().instance.id() : -1;
		} else {
			surface_styles_.push_back(-1.);
			surface_styles_.push_back(-1.);
			surface_styles_.push_back(-1.);
		}

		if (it->hasStyle() && it->style().has_transparency()) {
			surface_styles_.push_back(1. - it->style().transparency);
		} else {
			surface_styles_.push_back(1.);
		}

		surface_style_ids_.push_back(sid);
	}

	ifcopenshell::geom::taxonomy::matrix4 identity;
	auto* comp = native_geometry.as_compound();
	comp->serialize(identity, brep_data_);
	delete comp;
}

ifcopenshell::geom::conversion_result_shape* ifcopenshell::geom::native::as_compound(bool force_meters) const {
	conversion_result_shape* accum = nullptr;

	for (auto it = begin(); it != end(); ++it) {
		double unit_scale = 1.0;
		if (!force_meters && settings().get<ifcopenshell::geom::settings::ConvertBackUnits>().get()) {
			unit_scale = 1.0 / settings().get<ifcopenshell::geom::settings::LengthUnit>().get();
		}
		auto s = it->apply_transform(unit_scale);
		if (accum) {
			auto n = accum->concat(s);
			delete s;
			delete accum;
			accum = n;
		} else {
			accum = s->wrap_in_compound();
		}
	}

	return accum;
}

bool ifcopenshell::geom::native::calculate_surface_area(double& area) const {
	std::unique_ptr<conversion_result_shape> s(as_compound());
	if (!s) {
		area = 0.;
		return false;
	}
	area = s->area().to_double();
	return true;
}

bool ifcopenshell::geom::native::calculate_volume(double& volume) const {
	std::unique_ptr<conversion_result_shape> s(as_compound());
	if (!s) {
		volume = 0.;
		return false;
	}
	volume = s->volume().to_double();
	return true;
}

bool ifcopenshell::geom::native::calculate_projected_surface_area(const ifcopenshell::geom::taxonomy::matrix4::ptr& place, double& along_x, double& along_y, double& along_z) const {
	along_x = along_y = along_z = 0.;

	for (std::vector<ifcopenshell::geom::conversion_result>::const_iterator it = begin(); it != end(); ++it) {
		double x, y, z;
		it->shape()->surface_area_along_direction(settings().get<ifcopenshell::geom::settings::MesherLinearDeflection>().get(), place, x, y, z);

		if (it->shape()->is_manifold()) {
			x /= 2.;
			y /= 2.;
			z /= 2.;
		}

		along_x += x;
		along_y += y;
		along_z += z;
	}

	return true;
}

ifcopenshell::geom::triangulation::triangulation(const native& shape_model)
	: representation(shape_model.settings(), shape_model.entity(), shape_model.id())
	, dimensionality_(-1)
	, weld_offset_(0)
{
	for (std::vector<ifcopenshell::geom::conversion_result>::const_iterator iit = shape_model.begin(); iit != shape_model.end(); ++iit) {

		// Don't weld vertices that belong to different items to prevent non-manifold situations.
		resetWelds();

		int surface_style_id = -1;
		if (iit->hasStyle()) {
			auto jt = std::find(materials_.begin(), materials_.end(), iit->style_ptr());
			if (jt == materials_.end()) {
				surface_style_id = (int)materials_.size();
				materials_.push_back(iit->style_ptr());
			} else {
				surface_style_id = (int)(jt - materials_.begin());
			}
		}

		if (settings().get<ifcopenshell::geom::settings::ApplyDefaultMaterials>().get() && surface_style_id == -1) {
			const auto& material = ifcopenshell::geom::get_default_style(shape_model.entity());
			auto mit = std::find(materials_.begin(), materials_.end(), material);
			if (mit == materials_.end()) {
				surface_style_id = (int)materials_.size();
				materials_.push_back(material);
			} else {
				surface_style_id = (int)(mit - materials_.begin());
			}
		}

		iit->shape()->triangulate(settings(), *iit->placement(), this, iit->ItemId(), surface_style_id);
	}
	rebase_vertices_();
}

void ifcopenshell::geom::triangulation::rebase_vertices_() {
	const double distance = settings().get<ifcopenshell::geom::settings::VertexRebaseDistance>().get();
	if (distance <= 0.0 || verts_.size() < 3) {
		return;
	}
	// The threshold is in meters; verts are in file units when ConvertBackUnits is set.
	const double to_meters = settings().get<ifcopenshell::geom::settings::ConvertBackUnits>().get()
		? settings().get<ifcopenshell::geom::settings::LengthUnit>().get()
		: 1.0;
	Eigen::Map<Eigen::Matrix<double, 3, Eigen::Dynamic>> verts(verts_.data(), 3, verts_.size() / 3);
	if (verts.cwiseAbs().maxCoeff() * to_meters <= distance) {
		return;
	}
	// Pivot on the bounding box centre so the shifted vertices are as small as they can be.
	const Eigen::Vector3d pivot = (verts.rowwise().minCoeff() + verts.rowwise().maxCoeff()) / 2.0;
	verts.colwise() -= pivot;
	rebase_offset_ = { pivot.x(), pivot.y(), pivot.z() };
}

/// Generates UVs for a single mesh using box projection.
/// @todo Very simple impl. Assumes that input vertices and normals match 1:1.

std::vector<double> ifcopenshell::geom::triangulation::box_project_uvs(const std::vector<double>& vertices, const std::vector<double>& normals)
{
	std::vector<double> uvs;
	uvs.resize(vertices.size() / 3 * 2);
	for (size_t uv_idx = 0, v_idx = 0;
		uv_idx < uvs.size() && v_idx < vertices.size() && v_idx < normals.size();
		uv_idx += 2, v_idx += 3) {

		double n_x = normals[v_idx], n_y = normals[v_idx + 1], n_z = normals[v_idx + 2];
		double v_x = vertices[v_idx], v_y = vertices[v_idx + 1], v_z = vertices[v_idx + 2];

		if (std::abs(n_x) > std::abs(n_y) && std::abs(n_x) > std::abs(n_z)) {
			uvs[uv_idx] = v_z;
			uvs[uv_idx + 1] = v_y;
		}
		if (std::abs(n_y) > std::abs(n_x) && std::abs(n_y) > std::abs(n_z)) {
			uvs[uv_idx] = v_x;
			uvs[uv_idx + 1] = v_z;
		}
		if (std::abs(n_z) > std::abs(n_x) && std::abs(n_z) > std::abs(n_y)) {
			uvs[uv_idx] = v_x;
			uvs[uv_idx + 1] = v_y;
		}
	}

	return uvs;
}

int ifcopenshell::geom::triangulation::addVertex(int item_id, int material_index, double pX, double pY, double pZ) {
	const bool convert = settings().get<ifcopenshell::geom::settings::ConvertBackUnits>().get();
	auto unit_magnitude = settings().get<ifcopenshell::geom::settings::LengthUnit>().get();
	const double X = convert ? (pX /unit_magnitude) : pX;
	const double Y = convert ? (pY /unit_magnitude) : pY;
	const double Z = convert ? (pZ /unit_magnitude) : pZ;
	int i = (int)verts_.size() / 3;
	if (settings().get<ifcopenshell::geom::settings::WeldVertices>().get()) {
		const vertex_key key = std::make_tuple(item_id, material_index, X, Y, Z);
		typename vertex_key_map::const_iterator it = welds.find(key);
		if (it != welds.end()) {
			// Return index for previously encountered point
			return it->second;
		}
		i = (int)(welds.size() + weld_offset_);
		welds[key] = i;
	}
	verts_.push_back(X);
	verts_.push_back(Y);
	verts_.push_back(Z);
	if (dimensionality_ < 0) {
		dimensionality_ = 0;
	}
	return i;
}

const ifcopenshell::geom::triangulation::vertex_to_edge_map& ifcopenshell::geom::triangulation::vertex_to_edges() const {
	if (!vertex_to_edges_) {
		if (verts_.size() % 3 != 0) {
			throw std::logic_error("Triangulation vertex coordinate array is not divisible by three");
		}
		if (edges_.size() % 2 != 0) {
			throw std::logic_error("Triangulation edge index array is not divisible by two");
		}
		const auto vertex_count = verts_.size() / 3;
		vertex_to_edge_map result;
		for (std::size_t edge_index = 0; edge_index < edges_.size() / 2; ++edge_index) {
			const int u = edges_[edge_index * 2];
			const int v = edges_[edge_index * 2 + 1];
			if (u < 0 || v < 0 || static_cast<std::size_t>(u) >= vertex_count || static_cast<std::size_t>(v) >= vertex_count) {
				throw std::out_of_range("Triangulation contains an invalid edge vertex index");
			}
			result[u].push_back(static_cast<int>(edge_index));
			if (u != v) {
				result[v].push_back(static_cast<int>(edge_index));
			}
		}
		vertex_to_edges_ = std::move(result);
	}
	return *vertex_to_edges_;
}

const ifcopenshell::geom::triangulation::edge_to_face_map& ifcopenshell::geom::triangulation::edge_to_faces() const {
	if (!edge_to_faces_) {
		if (verts_.size() % 3 != 0) {
			throw std::logic_error("Triangulation vertex coordinate array is not divisible by three");
		}
		const auto vertex_count = verts_.size() / 3;
		const face_format format = get_face_format(*this);
		const std::size_t count = face_count(*this, format);
		edge_to_face_map result;
		for (std::size_t face_index = 0; face_index < count; ++face_index) {
			for_each_face_edge(*this, format, face_index, [&](int u, int v) {
				if (u < 0 || v < 0 || static_cast<std::size_t>(u) >= vertex_count || static_cast<std::size_t>(v) >= vertex_count) {
					throw std::out_of_range("Triangulation contains an invalid face vertex index");
				}
				auto& incident_faces = result[canonical_edge(u, v)];
				if (incident_faces.empty() || incident_faces.back() != static_cast<int>(face_index)) {
					incident_faces.push_back(static_cast<int>(face_index));
				}
			});
		}
		edge_to_faces_ = std::move(result);
	}
	return *edge_to_faces_;
}

ifcopenshell::geom::triangulation* ifcopenshell::geom::triangulation::extract(
	int dimensionality,
	const std::vector<int>& indices) const
{
	if (dimensionality < 0 || dimensionality > 2) {
		throw std::invalid_argument("Triangulation dimensionality must be 0, 1, or 2");
	}
	if (verts_.size() % 3 != 0) {
		throw std::logic_error("Triangulation vertex coordinate array is not divisible by three");
	}

	std::unique_ptr<triangulation> result(new triangulation(settings(), entity(), id()));
	result->dimensionality_ = dimensionality;
	result->materials_ = materials_;

	const std::size_t source_vertex_count = verts_.size() / 3;
	const bool copy_normals = normals_.size() == verts_.size();
	const bool copy_uvs = uvs_.size() == source_vertex_count * 2;
	std::map<int, int> vertex_remapping;
	auto remap_vertex = [&](int source_index) {
		if (source_index < 0 || static_cast<std::size_t>(source_index) >= source_vertex_count) {
			throw std::out_of_range("Triangulation contains an invalid vertex index");
		}
		const auto existing = vertex_remapping.find(source_index);
		if (existing != vertex_remapping.end()) {
			return existing->second;
		}
		const int result_index = static_cast<int>(result->verts_.size() / 3);
		const std::size_t source_offset = static_cast<std::size_t>(source_index) * 3;
		result->verts_.insert(
			result->verts_.end(),
			verts_.begin() + source_offset,
			verts_.begin() + source_offset + 3);
		if (copy_normals) {
			result->normals_.insert(
				result->normals_.end(),
				normals_.begin() + source_offset,
				normals_.begin() + source_offset + 3);
		}
		if (copy_uvs) {
			const std::size_t uv_offset = static_cast<std::size_t>(source_index) * 2;
			result->uvs_.insert(result->uvs_.end(), uvs_.begin() + uv_offset, uvs_.begin() + uv_offset + 2);
		}
		vertex_remapping.emplace(source_index, result_index);
		return result_index;
	};

	if (dimensionality == 0) {
		for (const int vertex_index : indices) {
			remap_vertex(vertex_index);
		}
	} else if (dimensionality == 1) {
		if (edges_.size() % 2 != 0) {
			throw std::logic_error("Triangulation edge index array is not divisible by two");
		}
		const std::size_t edge_count = edges_.size() / 2;
		const bool copy_item_ids = edges_item_ids_.size() == edge_count;
		const bool has_faces = !faces_.empty() || !polyhedral_faces_without_holes_.empty() ||
			!polyhedral_faces_with_holes_.empty();
		const bool copy_material_ids = !has_faces && material_ids_.size() == edge_count;
		for (const int edge_index : indices) {
			if (edge_index < 0 || static_cast<std::size_t>(edge_index) >= edge_count) {
				throw std::out_of_range("Triangulation edge index is out of range");
			}
			const std::size_t offset = static_cast<std::size_t>(edge_index) * 2;
			result->edges_.push_back(remap_vertex(edges_[offset]));
			result->edges_.push_back(remap_vertex(edges_[offset + 1]));
			if (copy_item_ids) {
				result->edges_item_ids_.push_back(edges_item_ids_[edge_index]);
			}
			if (copy_material_ids) {
				result->material_ids_.push_back(material_ids_[edge_index]);
			}
		}
	} else {
		const face_format format = get_face_format(*this);
		const std::size_t count = face_count(*this, format);
		const bool copy_item_ids = item_ids_.size() == count;
		const bool copy_material_ids = material_ids_.size() == count;
		for (const int face_index : indices) {
			if (face_index < 0 || static_cast<std::size_t>(face_index) >= count) {
				throw std::out_of_range("Triangulation face index is out of range");
			}
			const auto source_index = static_cast<std::size_t>(face_index);
			switch (format) {
			case face_format::triangles: {
				const std::size_t offset = source_index * 3;
				result->faces_.push_back(remap_vertex(faces_[offset]));
				result->faces_.push_back(remap_vertex(faces_[offset + 1]));
				result->faces_.push_back(remap_vertex(faces_[offset + 2]));
				break;
			}
			case face_format::polyhedra_without_holes: {
				std::vector<int> bound;
				bound.reserve(polyhedral_faces_without_holes_[source_index].size());
				for (const int vertex_index : polyhedral_faces_without_holes_[source_index]) {
					bound.push_back(remap_vertex(vertex_index));
				}
				result->polyhedral_faces_without_holes_.push_back(std::move(bound));
				break;
			}
			case face_format::polyhedra_with_holes: {
				std::vector<std::vector<int>> bounds;
				bounds.reserve(polyhedral_faces_with_holes_[source_index].size());
				for (const auto& source_bound : polyhedral_faces_with_holes_[source_index]) {
					std::vector<int> bound;
					bound.reserve(source_bound.size());
					for (const int vertex_index : source_bound) {
						bound.push_back(remap_vertex(vertex_index));
					}
					bounds.push_back(std::move(bound));
				}
				result->polyhedral_faces_with_holes_.push_back(std::move(bounds));
				break;
			}
			default:
				throw std::logic_error("Triangulation contains no faces");
			}
			if (copy_item_ids) {
				result->item_ids_.push_back(item_ids_[source_index]);
			}
			if (copy_material_ids) {
				result->material_ids_.push_back(material_ids_[source_index]);
			}
		}
	}

	result->weld_offset_ = result->verts_.size() / 3;
	return result.release();
}

std::vector<ifcopenshell::geom::triangulation*> ifcopenshell::geom::triangulation::angular_decomposition(
	double max_angle_d) const
{
	if (!std::isfinite(max_angle_d) || max_angle_d < 0. || max_angle_d > 180.) {
		throw std::invalid_argument("Maximum angle must be between 0 and 180 degrees");
	}

	face_format format = face_format::none;
	std::size_t primitive_count = 0;
	if (dimensionality_ == 0) {
		if (verts_.size() % 3 != 0) {
			throw std::logic_error("Triangulation vertex coordinate array is not divisible by three");
		}
		primitive_count = verts_.size() / 3;
	} else if (dimensionality_ == 1) {
		if (edges_.size() % 2 != 0) {
			throw std::logic_error("Triangulation edge index array is not divisible by two");
		}
		primitive_count = edges_.size() / 2;
	} else if (dimensionality_ == 2) {
		format = get_face_format(*this);
		primitive_count = face_count(*this, format);
	} else if (dimensionality_ == -1) {
		return {};
	} else {
		throw std::logic_error("Triangulation contains an invalid dimensionality");
	}

	if (primitive_count == 0) {
		return {};
	}

	using dual_graph = boost::adjacency_list<boost::vecS, boost::vecS, boost::undirectedS>;
	dual_graph graph(primitive_count);
	const double cosine_threshold = std::cos(max_angle_d * std::acos(-1.) / 180.);

	if (dimensionality_ == 1) {
		for (const auto& [vertex_index, incident_edges] : vertex_to_edges()) {
			(void)vertex_index;
			for (std::size_t i = 0; i < incident_edges.size(); ++i) {
				const int first_edge = incident_edges[i];
				const std::size_t first_offset = static_cast<std::size_t>(first_edge) * 2;
				Eigen::Vector3d first_direction =
					vertex(*this, edges_[first_offset + 1]) - vertex(*this, edges_[first_offset]);
				const double first_length = first_direction.norm();
				if (first_length == 0.) {
					continue;
				}
				first_direction /= first_length;
				for (std::size_t j = i + 1; j < incident_edges.size(); ++j) {
					const int second_edge = incident_edges[j];
					const std::size_t second_offset = static_cast<std::size_t>(second_edge) * 2;
					Eigen::Vector3d second_direction =
						vertex(*this, edges_[second_offset + 1]) - vertex(*this, edges_[second_offset]);
					const double second_length = second_direction.norm();
					if (second_length == 0.) {
						continue;
					}
					second_direction /= second_length;
					const double cosine = std::clamp(first_direction.dot(second_direction), -1., 1.);
					if (cosine >= cosine_threshold) {
						boost::add_edge(first_edge, second_edge, graph);
					}
				}
			}
		}
	} else if (dimensionality_ == 2) {
		std::vector<Eigen::Vector3d> normals;
		normals.reserve(primitive_count);
		for (std::size_t face_index = 0; face_index < primitive_count; ++face_index) {
			normals.push_back(face_normal(*this, format, face_index));
		}
		for (const auto& [edge, incident_faces] : edge_to_faces()) {
			(void)edge;
			for (std::size_t i = 0; i < incident_faces.size(); ++i) {
				const int first_face = incident_faces[i];
				if (normals[first_face].squaredNorm() == 0.) {
					continue;
				}
				for (std::size_t j = i + 1; j < incident_faces.size(); ++j) {
					const int second_face = incident_faces[j];
					if (normals[second_face].squaredNorm() == 0.) {
						continue;
					}
					const double cosine = std::clamp(normals[first_face].dot(normals[second_face]), -1., 1.);
					if (cosine >= cosine_threshold) {
						boost::add_edge(first_face, second_face, graph);
					}
				}
			}
		}
	}

	std::vector<int> component_by_primitive(primitive_count);
	const int component_count = boost::connected_components(graph, component_by_primitive.data());
	std::vector<std::vector<int>> component_indices(component_count);
	for (std::size_t primitive_index = 0; primitive_index < primitive_count; ++primitive_index) {
		component_indices[component_by_primitive[primitive_index]].push_back(static_cast<int>(primitive_index));
	}

	std::vector<std::unique_ptr<triangulation>> owned_components;
	owned_components.reserve(component_indices.size());
	for (const auto& indices : component_indices) {
		owned_components.emplace_back(extract(dimensionality_, indices));
	}
	std::vector<triangulation*> components;
	components.reserve(owned_components.size());
	for (auto& component : owned_components) {
		components.push_back(component.release());
	}
	return components;
}

ifcopenshell::geom::triangulation* ifcopenshell::geom::triangulation::face_boundary() const {
	if (dimensionality_ != 2) {
		throw std::logic_error("Boundary extraction requires a face triangulation");
	}

	const face_format format = get_face_format(*this);
	const std::size_t count = face_count(*this, format);
	const auto& incidence = edge_to_faces();
	std::unique_ptr<triangulation> result(new triangulation(settings(), entity(), id()));
	result->dimensionality_ = 1;
	result->materials_ = materials_;

	const bool copy_item_ids = item_ids_.size() == count;
	const bool copy_material_ids = material_ids_.size() == count;
	const std::size_t source_vertex_count = verts_.size() / 3;
	const bool copy_normals = normals_.size() == verts_.size();
	const bool copy_uvs = uvs_.size() == source_vertex_count * 2;
	std::map<int, int> vertex_remapping;
	auto remap_vertex = [&](int source_index) {
		const auto existing = vertex_remapping.find(source_index);
		if (existing != vertex_remapping.end()) {
			return existing->second;
		}
		check_vertex_index(*this, source_index);
		const int result_index = static_cast<int>(result->verts_.size() / 3);
		const std::size_t source_offset = static_cast<std::size_t>(source_index) * 3;
		result->verts_.insert(
			result->verts_.end(),
			verts_.begin() + source_offset,
			verts_.begin() + source_offset + 3);
		if (copy_normals) {
			result->normals_.insert(
				result->normals_.end(),
				normals_.begin() + source_offset,
				normals_.begin() + source_offset + 3);
		}
		if (copy_uvs) {
			const std::size_t uv_offset = static_cast<std::size_t>(source_index) * 2;
			result->uvs_.insert(result->uvs_.end(), uvs_.begin() + uv_offset, uvs_.begin() + uv_offset + 2);
		}
		vertex_remapping.emplace(source_index, result_index);
		return result_index;
	};

	std::set<edge> emitted;
	for (std::size_t face_index = 0; face_index < count; ++face_index) {
		for_each_face_edge(*this, format, face_index, [&](int u, int v) {
			const edge canonical = canonical_edge(u, v);
			const auto found = incidence.find(canonical);
			if (found != incidence.end() && found->second.size() == 1 && emitted.insert(canonical).second) {
				result->edges_.push_back(remap_vertex(u));
				result->edges_.push_back(remap_vertex(v));
				if (copy_item_ids) {
					result->edges_item_ids_.push_back(item_ids_[face_index]);
				}
				if (copy_material_ids) {
					result->material_ids_.push_back(material_ids_[face_index]);
				}
			}
		});
	}

	result->weld_offset_ = result->verts_.size() / 3;
	return result.release();
}

void ifcopenshell::geom::triangulation::registerEdgeCount(int n1, int n2, std::map<std::pair<int, int>, int>& edgecount) {
	const edge e = edge((std::min)(n1, n2), (std::max)(n1, n2));
	edgecount[e] ++;
}

const ifcopenshell::geom::conversion_result_shape* ifcopenshell::geom::native::item(int i) const {
	if (i >= 0 && static_cast<std::size_t>(i) < shapes_.size()) {
		return shapes_[i].shape()->moved(shapes_[i].placement());
	} else {
		return nullptr;
	}
}

int ifcopenshell::geom::native::item_id(int i) const {
	if (i >= 0 && static_cast<std::size_t>(i) < shapes_.size()) {
		return shapes_[i].ItemId();
	} else {
		return 0;
	}
}
