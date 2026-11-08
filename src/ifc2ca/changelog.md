# A change log of the ifc2ca files

## 08/11/26

- Breaking: elements are members in the API and the JSON (`get_members`, `parse_member`, `data["members"]`, `relating_member`, `related_members`), items where members and connections are handled together (`parse_item_loads`), and `model_id` is `structural_model_id`
- Package in `src/ifc2ca/ifc2ca` with a `pyproject.toml`; templates renamed to `.jinja`
- Add a command line interface: `python -m ifc2ca`
- Accept an open IFC file (`Ifc2CA(ifc_file=...)`), `get_model` by GlobalId and `set_salome_path`
- Export each entity's full attributes, all pset properties, a material set table and the products assigned to members
- Read structural results from IFC (`parse_model_results`, `get_mesh_results`) and write them per load case and combination, in result groups typed as internal force or displacement
- Run Code_Aster without Docker or in a given Docker image; one export file per run
- Fix point loads, which failed on unset projection coefficients
- Read topology outside a `GRAPH_VIEW` subcontext, as older exports write it
- Read mapped `Vertex` and `Edge` topology, with the mapping applied
- Skip, with a warning, actions that are in no load group
- Solve the static analysis with `MULT_FRONT`
- Log warnings, and raise `Ifc2CAError` for unsupported representations

## 01/03/21

- Add salome and code_aster script files for a "bonded" case, meaning all connections between elements are considered fixed. This allows to consider exported ifc files from commercial software that do not include connections between surface elements (see building_02 example)

## 14/10/20

- Add curve connections between elements and as supports according to the defined orientation - stiffness is not yet considered

## 17/08/20

- Add rigid links for point connection to elements

## 14/07/20

- Add internal springs for point connection to elements according to the defined orientation
- Add external springs for point connections according to the defined orientation

## 27/05/20

- Add orientation for point, curve and surface geometries
- Calculate final geometry and orientation based on object placement transformation
- Add warnings in the json file to show any corrections considered while parsing the ifc file from ETABS with a model with rigid links
- Reduce file size by adding material and profile db in the json file and referencing them in the element objects
- Implement internal releases for curve-to-point connections with any arbitrary orientation

## 22/03/20

- Calculation of section properties for I symmetric profile if not provided (assuming fillet radius is zero)
- Added geometry of planar structural surface members
- Refactored the ifc2ca.py script
- Added support for rigid links
- Added advanced meshing script to correctly simulate connections and independent meshing of structural elements (no common nodes)

##### 26/02/20

- Changed section to profile and added I profile
- Modified material and profile schema with mechanical and common properties
- Added geometry identification for point connection from representation
- Added connections along with supports based on the number of elements a connection is applied to

##### 09/02/20

- First implementation for straight structural curve elements and point connections
