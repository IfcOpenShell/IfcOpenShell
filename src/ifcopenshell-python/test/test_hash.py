# This file was generated with the assistance of an AI coding tool.
import gc
import re

import pytest

import ifcopenshell

MODES = ("id_sensitive", "id_agnostic")
ALGORITHMS = ("xxhash_h3_64", "xxhash_h3_128")
EXPECTED = {
    "IFC2X3": (
        ("b6d1c74020916780", "fdd49103e640bc8c3288e95d7069bb22"),
        ("1e0afe67ddf4120d", "5e7b22a03a47c8e18151e5b1faf86061"),
    ),
    "IFC4": (
        ("5f7703baf21e5828", "3ff990fde7f33a9e4eb65ebe1d18aec1"),
        ("a1835cfe6bf0bfc6", "33c22bc3a0d428de0e3c5d3cb29940d5"),
    ),
    "IFC4X3_ADD2": (
        ("e46e26d3f99f4de8", "eff039bb6b314e90dd64566b9f8546dc"),
        ("4c8ad342167653e4", "9d7d04b1c91bfde01aa3b1a98f8fffb1"),
    ),
}
SCHEMAS = [
    pytest.param(
        schema,
        marks=pytest.mark.skipif(
            schema not in ifcopenshell.ifcopenshell_wrapper.schema_names(), reason=f"{schema} not available"
        ),
    )
    for schema in EXPECTED
]


def model(schema="IFC4"):
    f = ifcopenshell.file(schema=schema)
    point = f.create_entity("IfcCartesianPoint", (1.0, 2.0, 3.0))
    line = f.create_entity("IfcPolyline", (point, point))
    representation = f.create_entity("IfcShapeRepresentation", None, "Body", "Curve3D", (line,))
    shape = f.create_entity("IfcProductDefinitionShape", None, None, (representation,))
    f.create_entity("IfcWall", GlobalId="0000000000000000000001", Name="Wall", Representation=shape)
    return f


@pytest.mark.parametrize("schema", SCHEMAS)
@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("algorithm", ALGORITHMS)
def test_precomputed_hashes(schema, mode, algorithm):
    expected = EXPECTED[schema][MODES.index(mode)][ALGORITHMS.index(algorithm)]
    assert model(schema).hash(mode, algorithm) == expected


def test_defaults_and_headers():
    f = model()
    expected = EXPECTED["IFC4"][0][1]
    assert f.hash() == expected
    f.header.file_name.name = "different filename.ifc"
    assert f.hash() == expected


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("algorithm", ALGORITHMS)
@pytest.mark.parametrize(
    "entity,attribute,value",
    (
        ("file_description", "description", ("Changed description",)),
        ("file_name", "name", "changed.ifc"),
        ("file_schema", "schema_identifiers", ("IFC4_ADD2",)),
    ),
)
def test_include_header(mode, algorithm, entity, attribute, value):
    f = model()
    without_header = f.hash(mode, algorithm)
    with_header = f.hash(mode, algorithm, include_header=True)
    assert with_header != without_header
    setattr(getattr(f.header, entity), attribute, value)
    assert f.hash(mode, algorithm, include_header=False) == without_header
    assert f.hash(mode, algorithm, include_header=True) != with_header


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("algorithm", ALGORITHMS)
def test_header_roundtrip(mode, algorithm):
    f = model()
    reloaded = ifcopenshell.file.from_string(f.to_string())
    assert f.hash(mode, algorithm, True) == reloaded.hash(mode, algorithm, True)


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("algorithm", ALGORITHMS)
def test_empty_model(mode, algorithm):
    expected = (
        ("3ec70ea4036d1f29", "25efe116b4baab96713a255449c72774"),
        ("e92def5b0b47b27d", "de87293034e7069d9779667287b796ca"),
    )
    assert ifcopenshell.file().hash(mode, algorithm) == expected[MODES.index(mode)][ALGORITHMS.index(algorithm)]


@pytest.mark.parametrize("algorithm", ALGORITHMS)
def test_minimal_renumbering(algorithm):
    f = ifcopenshell.file()
    point = f.create_entity("IfcCartesianPoint", (1.0, 2.0))
    f.create_entity("IfcPolyline", (point, point))
    # #1 -> #20 and #2 -> #10 also reverses their order when iterating by ID.
    renamed = ifcopenshell.file.from_string(
        re.sub(r"#(\d+)", lambda m: "#" + {"1": "20", "2": "10"}[m[1]], f.to_string())
    )
    assert f.hash("id_sensitive", algorithm) != renamed.hash("id_sensitive", algorithm)
    assert f.hash("id_agnostic", algorithm) == renamed.hash("id_agnostic", algorithm)


@pytest.mark.parametrize("schema", SCHEMAS)
def test_rooted_renumbering(schema):
    f = model(schema)
    renamed = ifcopenshell.file.from_string(re.sub(r"#(\d+)", lambda m: f"#{100 - int(m[1])}", f.to_string()))
    assert f.hash("id_agnostic") == renamed.hash("id_agnostic")
    assert f.hash() != renamed.hash()


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("algorithm", ALGORITHMS)
@pytest.mark.parametrize("change", ("root_attribute", "forward_attribute", "orphan", "root", "sharing"))
def test_changes_affect_hash(mode, algorithm, change):
    f = model()
    before = f.hash(mode, algorithm)
    if change == "root_attribute":
        f.by_type("IfcWall")[0].Name = "Changed"
    elif change == "forward_attribute":
        f.by_type("IfcCartesianPoint")[0].Coordinates = (3.0, 2.0, 1.0)
    elif change == "orphan":
        f.create_entity("IfcCartesianPoint", (42.0, 0.0))
    elif change == "root":
        f.create_entity("IfcWall", GlobalId="0000000000000000000002")
    else:
        line = f.by_type("IfcPolyline")[0]
        line.Points = (line.Points[0], f.create_entity("IfcCartesianPoint", line.Points[0].Coordinates))
    assert f.hash(mode, algorithm) != before


@pytest.mark.parametrize("mode", MODES)
def test_inverse_attribute_change(mode):
    f = model()
    style = f.create_entity("IfcSurfaceStyle", "Style", "BOTH", ())
    styled = f.create_entity("IfcStyledItem", f.by_type("IfcCartesianPoint")[0], (style,), "Original")
    before = f.hash(mode)
    styled.Name = "Changed"
    assert f.hash(mode) != before


@pytest.mark.parametrize("schema", SCHEMAS)
@pytest.mark.parametrize("algorithm", ALGORITHMS)
def test_qualified_inverse_is_inherited(schema, algorithm):
    f = model(schema)
    style = f.create_entity("IfcSurfaceStyle", "Style", "BOTH", ())
    if schema == "IFC2X3":
        style = f.create_entity("IfcPresentationStyleAssignment", (style,))
    # StyledByItem is declared on IfcRepresentationItem, not IfcCartesianPoint.
    f.create_entity("IfcStyledItem", f.by_type("IfcCartesianPoint")[0], (style,), "Styled point")
    expected = {
        "IFC2X3": ("87b096165ea3c082", "24f522426e1e3fa0143417b25f216a86"),
        "IFC4": ("d9fc74eb0c457b45", "4802d107ba8d622fcfb6932eaa26931f"),
        "IFC4X3_ADD2": ("a2754903dee14466", "16da360ad4aed655a986f2d29797324f"),
    }
    assert f.hash("id_agnostic", algorithm) == expected[schema][ALGORITHMS.index(algorithm)]


def test_cycle_and_inline_values():
    f = model()
    placement = f.create_entity("IfcLocalPlacement")
    placement.PlacementRelTo = placement
    f.by_type("IfcWall")[0].ObjectPlacement = placement
    property = f.create_entity("IfcPropertySingleValue", "Number", None, f.create_entity("IfcInteger", 2**40), None)
    before = f.hash("id_agnostic")
    property.NominalValue = f.create_entity("IfcInteger", 2**40 + 1)
    assert f.hash("id_agnostic") != before


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("algorithm", ALGORITHMS)
def test_large_aggregate_is_streamed(mode, algorithm):
    f = ifcopenshell.file()
    points = f.create_entity("IfcCartesianPointList3D", tuple((float(i), 0.0, 0.0) for i in range(5000)))
    expected = (
        ("56940565502dff22", "9f42c4553408f01356940565502dff22"),
        ("2bcdaa3359c0efb4", "f0046b719be9d4780de75bfb94d6eb76"),
    )
    before = f.hash(mode, algorithm)
    assert before == expected[MODES.index(mode)][ALGORITHMS.index(algorithm)]
    points.CoordList = points.CoordList[:-1] + ((-1.0, 0.0, 0.0),)
    assert f.hash(mode, algorithm) != before


@pytest.mark.parametrize("mode", MODES)
def test_lazy_model_matches_eager(mode, tmp_path):
    f = model()
    path = tmp_path / "model.ifc"
    f.write(path)
    lazy = ifcopenshell.open(path, lazy=True)
    assert lazy.hash(mode) == f.hash(mode)


@pytest.mark.parametrize("options", ({"algo": "invalid"}, {"hash_algo": "invalid"}))
def test_invalid_options(options):
    with pytest.raises(ValueError):
        model().hash(**options)


@pytest.mark.skipif(not hasattr(ifcopenshell.ifcopenshell_wrapper, "RocksDbSerializer"), reason="RocksDB unavailable")
@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("algorithm", ALGORITHMS)
@pytest.mark.parametrize("include_header", (False, True))
def test_rocksdb_hash_matches_memory(mode, algorithm, include_header, tmp_path):
    f = model()
    # Orphans exercise forward-tree hashing of fetched vectors and inline values.
    f.create_entity("IfcCartesianPointList3D", tuple((float(i), 0.0, 0.0) for i in range(100)))
    f.create_entity("IfcPropertySingleValue", "Number", None, f.create_entity("IfcInteger", 2**40), None)
    source = tmp_path / "model.ifc"
    f.write(source)
    path = tmp_path / "model.rocksdb"
    ifcopenshell.convert_path_to_rocksdb(source, path)
    database = ifcopenshell.open(path)
    try:
        expected = f.hash(mode, algorithm, include_header)
        assert database.hash(mode, algorithm, include_header) == expected
        database.by_type("IfcWall")[0].Name = "Changed"
        assert database.hash(mode, algorithm, include_header) != expected
    finally:
        del database
        gc.collect()


@pytest.mark.parametrize("backend", ("memory", "rocksdb"))
def test_deferred_inverse_comparison_with_shared_prefix(backend, tmp_path):
    if backend == "rocksdb" and not hasattr(ifcopenshell.ifcopenshell_wrapper, "RocksDbSerializer"):
        pytest.skip("RocksDB unavailable")
    f = model()
    line = f.by_type("IfcPolyline")[0]
    for identifier in ("B", "A"):
        f.create_entity("IfcPresentationLayerAssignment", Name="Same", AssignedItems=(line,), Identifier=identifier)
    renamed = ifcopenshell.file.from_string(re.sub(r"#(\d+)", lambda m: f"#{1000 - int(m[1])}", f.to_string()))
    if backend == "rocksdb":
        loaded = []
        for i, original in enumerate((f, renamed)):
            source, database = tmp_path / f"model{i}.ifc", tmp_path / f"model{i}.rocksdb"
            original.write(source)
            ifcopenshell.convert_path_to_rocksdb(source, database)
            loaded.append(ifcopenshell.open(database))
        f, renamed = loaded
    # The inverse keys differ only after an aggregate of references with an identical prefix.
    assert f.hash("id_agnostic") == renamed.hash("id_agnostic")
    del f, renamed
    if backend == "rocksdb":
        loaded.clear()
    gc.collect()


@pytest.mark.parametrize(
    "type_name,values,expected",
    (
        ("IfcInteger", (256, -1, 2), "5316e2f46bebb6f749e6d443e04a08e4"),
        ("IfcReal", (256.0, -1.0, 2.0), "4fd078241aa625cdebd10973021dcdae"),
        ("IfcLabel", ("Z", "AA", ""), "fa8cec5198017f2e301d28e531b21ee3"),
    ),
)
def test_inverse_sort_uses_natural_values(type_name, values, expected):
    f = ifcopenshell.file()
    root = f.create_entity("IfcPropertySingleValue", "Root", None, None, None)
    f.create_entity("IfcPropertySet", GlobalId="0000000000000000000001", HasProperties=(root,))
    # Identical prefixes force comparison to reach the inline numeric/string value.
    # Signed numbers sort numerically; strings compare contents before lengths.
    for value in values:
        leaf = f.create_entity("IfcPropertySingleValue", "Leaf", None, f.create_entity(type_name, value), None)
        f.create_entity("IfcPropertyDependencyRelationship", DependingProperty=root, DependantProperty=leaf)
    assert f.hash("id_agnostic") == expected
    renamed = ifcopenshell.file.from_string(re.sub(r"#(\d+)", lambda m: f"#{1000 - int(m[1])}", f.to_string()))
    assert renamed.hash("id_agnostic") == expected


@pytest.mark.parametrize("mode", MODES)
def test_signed_zero_is_canonical(mode):
    f = ifcopenshell.file()
    point = f.create_entity("IfcCartesianPoint", (-0.0, 1.0))
    negative = f.hash(mode)
    point.Coordinates = (0.0, 1.0)
    assert f.hash(mode) == negative
