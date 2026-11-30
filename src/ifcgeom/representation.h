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

#ifndef IFCGEOMREPRESENTATION_H
#define IFCGEOMREPRESENTATION_H

#include "../ifcgeom/conversion_settings.h"
#include "../ifcgeom/conversion_result.h"

#include <map>
#include <optional>

namespace ifcopenshell::geom {

		class IFC_GEOM_API representation {
			representation(const representation&); //N/A
			representation& operator =(const representation&); //N/A
		protected:
			const ifcopenshell::geom::settings settings_;
			const std::string entity_;
			std::string id_;
		public:
			explicit representation(const ifcopenshell::geom::settings& settings, const std::string& entity, const std::string& id)
				: settings_(settings)
				, entity_(entity)
				, id_(id)
			{}
			const ifcopenshell::geom::settings& settings() const { return settings_; }
			const std::string& entity() const {
				return entity_;
			}
			// id starts with representation id and then it may have the following dash separated elements:
			// - layerset-layerset_id
			// - material-material_id
			// - openings-opening0_id-...-openingN_id
			const std::string& id() const { return id_; }
			virtual ~representation() {}
		};

		class IFC_GEOM_API native : public representation {
		private:
			const std::vector<ifcopenshell::geom::conversion_result> shapes_;
			native(const native& other);
			native& operator=(const native& other);
		public:
			native(const ifcopenshell::geom::settings& settings, const std::string& entity, const std::string& id, const std::vector<ifcopenshell::geom::conversion_result>& shapes)
				: representation(settings, entity, id)
				, shapes_(shapes)
			{}
			virtual ~native() {}
			std::vector<ifcopenshell::geom::conversion_result>::const_iterator begin() const { return shapes_.begin(); }
			std::vector<ifcopenshell::geom::conversion_result>::const_iterator end() const { return shapes_.end(); }
			const std::vector<ifcopenshell::geom::conversion_result>& shapes() const { return shapes_; }
			ifcopenshell::geom::conversion_result_shape* as_compound(bool force_meters = false) const;

			bool calculate_volume(double&) const;
			bool calculate_surface_area(double&) const;
			bool calculate_projected_surface_area(const ifcopenshell::geom::taxonomy::matrix4::ptr& ax, double& along_x, double& along_y, double& along_z) const;

			int size() const { return (int) shapes_.size(); }
			const ifcopenshell::geom::conversion_result_shape* item(int i) const;
			int item_id(int i) const;
		};

		class IFC_GEOM_API serialization : public representation  {
		private:
			std::string brep_data_;
			std::vector<double> surface_styles_;
			std::vector<int> surface_style_ids_;
		public:
			const std::string& brep_data() const { return brep_data_; }
			const std::vector<double>& surface_styles() const { return surface_styles_; }
			const std::vector<int>& surface_style_ids() const { return surface_style_ids_; }
			serialization(const native& native_geometry);
			virtual ~serialization() {}
		private:
			serialization();
			serialization(const serialization&);
			serialization& operator=(const serialization&);
		};

		class triangulation : public representation {
		public:
			typedef std::pair<int, int> edge;
			typedef std::map<int, std::vector<int>> vertex_to_edge_map;
			typedef std::map<edge, std::vector<int>> edge_to_face_map;

		private:
			// A tuple of <item, material, x, y, z> to store as a key in a map.
			typedef typename std::tuple<int, int, double, double, double> vertex_key;
			typedef std::map<vertex_key, int> vertex_key_map;

			std::vector<double> verts_;

			// @nb only one of these is populated based on settings, we didn't want to go
			// all in with templates or subtypes because of reduced ease of use.
			std::vector<int> faces_;
			std::vector<std::vector<int>> polyhedral_faces_without_holes_;
			std::vector<std::vector<std::vector<int>>> polyhedral_faces_with_holes_;

			std::vector<int> edges_;
			std::vector<double> normals_;
			std::vector<double> uvs_;
			std::vector<int> material_ids_;
			std::vector<ifcopenshell::geom::taxonomy::style::ptr> materials_;
			std::vector<int> item_ids_;
			std::vector<int> edges_item_ids_;
			int dimensionality_;
			// Translation subtracted from every vertex by rebase_vertices_(), in the same units as verts().
			std::vector<double> rebase_offset_{0.0, 0.0, 0.0};
			size_t weld_offset_;
			vertex_key_map welds;
			mutable std::optional<vertex_to_edge_map> vertex_to_edges_;
			mutable std::optional<edge_to_face_map> edge_to_faces_;

			void rebase_vertices_();

			triangulation(const ifcopenshell::geom::settings& settings, const std::string& entity,  const std::string& id)
				: representation(settings, entity, id)
				, dimensionality_(-1)
				, weld_offset_(0)
				{}

			void invalidate_vertex_to_edges() {
				vertex_to_edges_.reset();
			}

			void invalidate_edge_to_faces() {
				edge_to_faces_.reset();
			}

		public:
			const std::vector<double>& verts() const { return verts_; }
			const std::vector<int>& faces() const { return faces_; }
			const std::vector<std::vector<int>>& polyhedral_faces_without_holes() const { return polyhedral_faces_without_holes_; }
			const std::vector<std::vector<std::vector<int>>>& polyhedral_faces_with_holes() const { return polyhedral_faces_with_holes_; }
			const std::vector<int>& edges() const { return edges_; }
			const std::vector<double>& normals() const { return normals_; }
			const std::vector<double>& uvs() const { return uvs_; }
			std::vector<double>& uvs_ref() { return uvs_; }
			const std::vector<int>& material_ids() const { return material_ids_; }
			const std::vector<ifcopenshell::geom::taxonomy::style::ptr>& materials() const { return materials_; }
			const std::vector<int>& item_ids() const { return item_ids_; }
			const std::vector<int>& edges_item_ids() const { return edges_item_ids_; }
			int dimensionality() const { return dimensionality_; }
			const vertex_to_edge_map& vertex_to_edges() const;
			const edge_to_face_map& edge_to_faces() const;
			const std::vector<double>& rebase_offset() const { return rebase_offset_; }

			triangulation(const native& shape_model);

			triangulation(
                const ifcopenshell::geom::settings& settings,
                const std::string& entity,
                const std::string& id,
                const std::vector<double>& verts,
                const std::vector<int>& faces,
                const std::vector<int>& edges,
                const std::vector<double>& normals,
                const std::vector<double>& uvs,
                const std::vector<int>& material_ids,
                const std::vector<ifcopenshell::geom::taxonomy::style::ptr>& materials,
                const std::vector<int>& item_ids,
                const std::vector<int>& edges_item_ids)
                : representation(settings, entity, id), verts_(verts), faces_(faces), edges_(edges),
					normals_(normals), uvs_(uvs), material_ids_(material_ids), materials_(materials),
					item_ids_(item_ids), edges_item_ids_(edges_item_ids),
					dimensionality_(!faces.empty() ? 2 : (!edges.empty() ? 1 : (!verts.empty() ? 0 : -1))),
					weld_offset_(verts.size() / 3)
			{}

			virtual ~triangulation() {}

            /// Generates UVs for a single mesh using box projection.
            /// @todo Very simple impl. Assumes that input vertices and normals match 1:1.
			static std::vector<double> box_project_uvs(const std::vector<double> &vertices, const std::vector<double> &normals);

			static triangulation* empty(const ifcopenshell::geom::settings& settings) { return new triangulation(settings, "", ""); }

			/// Welds vertices that belong to different faces
			int addVertex(int item_index, int material_index, double X, double Y, double Z);

			/// Extracts and remaps primitives of the requested topological dimension. The caller owns the result.
			triangulation* extract(int dimensionality, const std::vector<int>& indices) const;

			/// Decomposes edges or faces into angularly connected components. The caller owns the results.
			std::vector<triangulation*> angular_decomposition(double max_angle_d = 10.) const;

			/// Extracts all edges incident to exactly one face. The caller owns the result.
			triangulation* face_boundary() const;

			void addNormal(double X, double Y, double Z) {
				normals_.push_back(X);
				normals_.push_back(Y);
				normals_.push_back(Z);
			}

			void addFace(int item_id, int style, int i0, int i1, int i2) {
				dimensionality_ = 2;
				invalidate_edge_to_faces();
				faces_.push_back(i0);
				faces_.push_back(i1);
				faces_.push_back(i2);

				item_ids_.push_back(item_id);
				material_ids_.push_back(style);
			}

			void addFace(int item_id, int style, const std::vector<int>& outer_bound) {
				dimensionality_ = 2;
				invalidate_edge_to_faces();
				polyhedral_faces_without_holes_.push_back(outer_bound);

				item_ids_.push_back(item_id);
				material_ids_.push_back(style);
			}

			void addFace(int item_id, int style, const std::vector<std::vector<int>>& bounds) {
				dimensionality_ = 2;
				invalidate_edge_to_faces();
				polyhedral_faces_with_holes_.push_back(bounds);

				item_ids_.push_back(item_id);
				material_ids_.push_back(style);
			}

			void addEdge(int item_id, int style, int i0, int i1) {
				if (dimensionality_ < 1) {
					dimensionality_ = 1;
				}
				invalidate_vertex_to_edges();
				edges_.push_back(i0);
				edges_.push_back(i1);

				material_ids_.push_back(style);
				edges_item_ids_.push_back(item_id);
			}

			void registerEdge(int item_id, int i0, int i1) {
				if (dimensionality_ < 1) {
					dimensionality_ = 1;
				}
				invalidate_vertex_to_edges();
				edges_.push_back(i0);
				edges_.push_back(i1);
				edges_item_ids_.push_back(item_id);
			}

			void registerEdgeCount(int n1, int n2, std::map<std::pair<int, int>, int>& edgecount);

			void resetWelds() {
				weld_offset_ += welds.size();
				welds.clear();
			}

		private:
			triangulation();
			triangulation(const triangulation&);
			triangulation& operator=(const triangulation&);
		};

}

#endif
