from pathlib import Path

import pytest
import tabulate

import ifcopenshell.express.rule_executor
import ifcopenshell.validate

from .fixture_generate import FailObj, Result, parse_result


def pytest_generate_tests(metafunc: pytest.Metafunc) -> None:
    if "filepath" not in metafunc.fixturenames:
        return
    rule = metafunc.config.getoption("--rule")
    filepaths = [fp for fp in (Path(__file__).parent / "fixtures/rules").glob("*.ifc") if not rule or rule in fp.name]
    metafunc.parametrize(
        "filepath,expected_result",
        [(fp, parse_result(fp)) for fp in filepaths],
        ids=[fp.name for fp in filepaths],
    )


def test_file(filepath: Path, expected_result: Result):
    file = ifcopenshell.open(filepath)
    logger = ifcopenshell.validate.json_logger()
    ifcopenshell.express.rule_executor.run(file, logger)
    results = logger.statements

    print()
    print(filepath.name)
    print()
    print(f"{len(results)} errors")

    if results:
        print(
            tabulate.tabulate(
                [[c or "" for c in r.values()] for r in results],
                maxcolwidths=[20, 100, 20],
                tablefmt="simple_grid",
                headers=results[0].keys(),
            )
        )

    match expected_result:
        case FailObj(expected_count=expected_count):
            assert len(results) == expected_count
        case "pass":
            assert len(results) == 0


@pytest.mark.parametrize(
    "schema, same_surface, has_common_surface",
    [
        ("IFC4", False, True),  # IFC4 reads Segments[1] on every iteration.
        ("IFC4X3_ADD2", True, True),
        ("IFC4X3_ADD2", False, False),
    ],
)
def test_composite_curve_basis_surface(schema, same_surface, has_common_surface):
    model = ifcopenshell.file(schema=schema)
    surface = model.createIfcPlane()
    other = surface if same_surface else model.createIfcPlane()
    segments = [
        model.createIfcCompositeCurveSegment(ParentCurve=model.createIfcPcurve(plane)) for plane in (surface, other)
    ]
    curve = model.createIfcCompositeCurveOnSurface(segments)
    assert curve.BasisSurface == ({surface} if has_common_surface else set())


def test_composite_curve_basis_surface_deduplicates_associated_surfaces():
    model = ifcopenshell.file(schema="IFC4")
    surface = model.createIfcPlane()
    pcurves = [model.createIfcPcurve(surface) for _ in range(2)]
    parent = model.createIfcSurfaceCurve(AssociatedGeometry=pcurves)
    curve = model.createIfcCompositeCurveOnSurface([model.createIfcCompositeCurveSegment(ParentCurve=parent)])
    assert curve.BasisSurface == {surface}


def test_composite_curve_basis_surface_with_missing_surface():
    from ifcopenshell.express.rules import IFC4

    model = ifcopenshell.file(schema="IFC4")
    pcurve = model.createIfcPcurve()
    segments = [model.createIfcCompositeCurveSegment(ParentCurve=pcurve) for _ in range(2)]
    curve = model.createIfcCompositeCurveOnSurface(segments)
    (surface,) = curve.BasisSurface
    assert surface is IFC4.INDETERMINATE


if __name__ == "__main__":
    pytest.main(["-sx", __file__, "--import-mode=importlib"])
