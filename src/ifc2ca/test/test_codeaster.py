# Ifc2CA - IFC Code_Aster utility
# Copyright (C) 2026 Ioannis P. Christovasilis <ipc@aethereng.com>
#
# This file is part of Ifc2CA.
#
# Ifc2CA is free software: you can redistribute it and/or modify
# it under the terms of the GNU Lesser General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# Ifc2CA is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU Lesser General Public License for more details.
#
# You should have received a copy of the GNU Lesser General Public License
# along with Ifc2CA.  If not, see <http://www.gnu.org/licenses/>.

# This file was generated with the assistance of an AI coding tool.

"""Models meshed with Salome and analysed with Code_Aster through ifc2ca, against reference values.

These tests need Salome and a container image with Code_Aster, and are skipped without them:
    IFC2CA_SALOME        the Salome launcher, for example C:/SALOME-9.13.0/salome, or
    IFC2CA_SALOME_IMAGE  a container image with Salome, for example docker.io/simvia/salome:9.16.0
    IFC2CA_IMAGE         a container image with Code_Aster, for example docker.io/simvia/code_aster:17.4.22
    IFC2CA_LAUNCHER      the launcher in the image, run_aster (the default) or as_run
Select them with -m codeaster, or leave them out with -m "not codeaster". Each takes from a few seconds to a
minute.

Each analysis checks that Code_Aster runs and that the reactions balance the applied loads: the reactions are
read with Ifc2CA.read_results, support point by support point, and summed. The references are named with each test. The box's values were measured with
Salome 9.13.0 and Code_Aster 17.3.2 on the same meshes; Code_Aster 17.4.22 gives them to within 1e-8. Another
Salome may mesh differently and move them.
"""

import json
import math
import os
from pathlib import Path

import h5py
import meshlane
import numpy as np
import pytest

from ifc2ca import Ifc2CA, ca2ifc, results
from ifc2ca.internal_forces import CURVE_FORCES
from ifc2ca.scriptCodeAster import CommandFileConstructor
from ifc2ca.units import column_unit

SALOME = os.environ.get("IFC2CA_SALOME")
SALOME_IMAGE = os.environ.get("IFC2CA_SALOME_IMAGE")
IMAGE = os.environ.get("IFC2CA_IMAGE")
LAUNCHER = os.environ.get("IFC2CA_LAUNCHER", "run_aster")

pytestmark = [
    pytest.mark.codeaster,
    pytest.mark.skipif(
        not ((SALOME or SALOME_IMAGE) and IMAGE),
        reason="needs Salome (IFC2CA_SALOME or IFC2CA_SALOME_IMAGE) and Code_Aster (IFC2CA_IMAGE)",
    ),
]


class Analysis:
    def __init__(self, data, rmed_path, rows):
        self.data = data
        result = meshlane.read(rmed_path, "med")
        self.points = result.points
        self.point_sets = result.point_sets
        keys = ca2ifc.field_labels(result, "MODEL_DISP", len(data["load_cases"]))
        self.displacements = [np.asarray(result.point_data[k]) for k in keys]
        self.rows = rows
        sums = results.totals(rows)
        self.reactions = [sums[case["Name"]] for case in data["load_cases"]]

    def largest(self, case, component):
        """The displacement component of largest magnitude over all nodes, with its sign."""
        values = self.displacements[case][:, component]
        return float(values[np.argmax(np.abs(values))])

    def nodes(self, group):
        return np.asarray(self.point_sets[group])

    def group(self, member, connection):
        """The node group of a member along a connection, by their names."""
        names = {item["Name"]: item["ref_id"] for item in self.data["members"] + self.data["connections"]}
        constructor = CommandFileConstructor({})
        return constructor.getGroupName(names[member]) + "_1DC_" + constructor.getGroupName(names[connection])


def _project(ifc_file, folder, name):
    """An Ifc2CA project of the file, written to the folder, set to mesh with the Salome these tests are given."""
    path = folder / f"{name}.ifc"
    ifc_file.write(str(path))
    project = Ifc2CA(path)
    if SALOME_IMAGE:
        project.set_salome_image(SALOME_IMAGE)
    else:
        project.set_salome_path(SALOME)
    return project


def _analysis(project, model, mesh_size):
    """Mesh the model at the size, run Code_Aster on the mesh and read the results."""
    mesh = project.create_mesh(model, {"mesh_size": mesh_size})
    assert Path(mesh["med_path"]).exists(), "Salome wrote no mesh"
    paths = project.run_code_aster(mesh, "LoadCase", with_docker=True, docker_image=IMAGE, launcher=LAUNCHER)
    data = json.loads((project.folder_path / f"Model_{model.id()}.json").read_text())
    rows = project.read_results(
        mesh, "LoadCase", ["Reactions", "Displacements", "SolutionEquilibrium", "LoadConversion"]
    )
    analysis = Analysis(data, project.folder_path / f"{mesh['name']}_LC.rmed", rows)
    analysis.project, analysis.mesh, analysis.comm = project, mesh, Path(paths["comm_path"])
    assert len(analysis.reactions) == len(data["load_cases"])
    return analysis


@pytest.fixture
def analyse(tmp_path):
    def run(ifc_file, name, mesh_size):
        project = _project(ifc_file, tmp_path, name)
        return _analysis(project, project.get_models()[0], mesh_size)

    return run


def assert_balanced(analysis, applied):
    """The reactions are opposite to the applied loads, case by case, to a millionth of the load. The run's two
    checks agree: the IFC's own load totals are the applied loads and Code_Aster received them (load conversion),
    and its residual is within a millionth (solution equilibrium)."""
    equilibrium = [row for row in analysis.rows if row["result"] == "SolutionEquilibrium"]
    conversion = [row for row in analysis.rows if row["result"] == "LoadConversion"]
    assert len(equilibrium) == len(conversion) == len(applied)
    for reaction, load, row, converted in zip(analysis.reactions, applied, equilibrium, conversion):
        load = np.array(load, dtype=float)
        assert reaction == pytest.approx(-load, abs=1e-6 * np.linalg.norm(load))
        assert [row[f"applied_{k}"] for k in ("FX", "FY", "FZ")] == pytest.approx(load, abs=1e-6 * np.linalg.norm(load))
        assert row["relative_force"] < 1e-6 and row["relative_moment"] < 1e-6
        assert [converted[f"ifc_{k}"] for k in ("FX", "FY", "FZ")] == pytest.approx(
            load, abs=1e-9 * np.linalg.norm(load)
        )
        assert converted["relative_force"] < 1e-6 and converted["relative_moment"] < 1e-6


# Regression snapshots of the box at a 0.5 m mesh (Salome 9.13.0, Code_Aster 17.3.2): the largest roof deflection
# under LC1 (DZ) and the largest south wall deflection under LC2 (DY), in m. A change in them is a change in the
# model ifc2ca writes or in the mesh. They are not verification:
#   pp, ff, fp: first computed from the command file of the previous ifc2ca, which did not run, edited by hand to
#       leave out one tie of each loop and to hold the joints' free rotations; this ifc2ca gives the same values
#       for the box with one panel rigid to each joint, which leaves no rotation free.
#   ps, fs: the same, with the support stiffness by length times each node's tributary length set by hand, by the
#       same rule the code implements (0.5 m inside, 0.25 m at the ends). They show that ifc2ca writes the model
#       intended, not that the rule is right. The tributary lengths are verified by closed forms below, in the
#       wall settling on its base springs (q H / KZ) and the joint of the stacked walls opening (q h / k).
BOX_REFERENCES = {
    "pp": (-0.0009573973428183471, 8.131554070941617e-05),
    "ff": (-0.0004886886853031803, 3.1548069043128e-05),
    "fp": (-0.0005040702259335639, 5.8450648222922914e-05),
    "ps": (-0.0009701575599178603, 4.524464502543928e-05),
    "fs": (-0.0005025521808568235, 3.650158910305072e-05),
}
#
# The roof centre deflection under LC1 from another method, an isogeometric Kirchhoff-Love shell analysis made
# outside this repository, which it cannot reproduce: one patch per panel, converged from degree 10 to 14, panels
# joined by merging their edge control points (pinned) or with a slope tie across the crease (fixed); the base held
# in x, y and z, or clamped through the first interior row of control points. The 0.5 m mesh sits within 1.1 % of
# it; the tolerance allows for the mesh, and the comparison is a sanity check of the model, not a verification.
ISOGEOMETRIC = {"pp": -0.0009615, "fp": -0.0004993, "ff": -0.0004838}


def _box_loads(shells):
    return [
        (0.0, 0.0, -shells.ROOF_PRESSURE * shells.BOX_X * shells.BOX_Y),
        (0.0, shells.WALL_PRESSURE * shells.BOX_X * shells.BOX_H, 0.0),
    ]


@pytest.mark.parametrize("variant", ["pp", "ff", "fp", "ps", "fs", "js", "jr"])
def test_the_box_runs_balances_and_deflects_as_measured(shells, analyse, variant):
    analysis = analyse(shells.box(*shells.BOX_VARIANTS[variant]), f"box_{variant}", 0.5)
    assert_balanced(analysis, _box_loads(shells))
    roof, wall = analysis.largest(0, 2), analysis.largest(1, 1)
    if variant in BOX_REFERENCES:
        assert (roof, wall) == pytest.approx(BOX_REFERENCES[variant], rel=1e-6)
    if variant in ISOGEOMETRIC:
        assert roof == pytest.approx(ISOGEOMETRIC[variant], rel=0.015)
    # jr and js are bracketed only. The scale of the springs between members, rotational and translational, is
    # checked against closed forms by the two panels on a rotational spring and the stacked walls below.
    if variant == "jr":
        # Rotational springs on the joints: between fixed and pinned joints, on the same pinned supports.
        assert BOX_REFERENCES["fp"][0] > roof > BOX_REFERENCES["pp"][0]
    if variant == "js":
        # Springs on every degree of freedom of the joints and the supports: softer than fixed throughout.
        assert roof < BOX_REFERENCES["ff"][0]


@pytest.mark.parametrize("variant", ["pp", "ff"])
def test_the_box_meshed_coarser_than_its_joints_runs_and_balances(shells, analyse, variant):
    """At a mesh size longer than every edge, each joint is one segment between two corners where joints meet,
    and the ties written at the corners hold all its nodes: its own ties are left out, where Code_Aster would
    refuse a tie of no node."""
    analysis = analyse(shells.box(*shells.BOX_VARIANTS[variant]), f"box_coarse_{variant}", 7.0)
    assert_balanced(analysis, _box_loads(shells))


@pytest.mark.parametrize(
    "joint, support, limit",
    [
        ("rotspring:1e14", "pinned", "fp"),
        ("rotspring:1e-3", "pinned", "pp"),
        ("spring:1e14:1e14", "spring:1e14:1e14", "ff"),
        ("pinned", "spring:1e14:0", "pp"),  # sprung in translation only: pinned
    ],
)
def test_box_springs_reach_their_limits(shells, analyse, joint, support, limit):
    """Very stiff springs act as ties and very soft ones as releases: the reference is the tied or released box."""
    analysis = analyse(shells.box(joint, support), "box_limit", 0.5)
    assert_balanced(analysis, _box_loads(shells))
    assert (analysis.largest(0, 2), analysis.largest(1, 1)) == pytest.approx(BOX_REFERENCES[limit], rel=1e-3)


def _navier_centre(a, q, d, terms=199):
    """Deflection at the centre of a simply supported square plate under uniform pressure (Navier's series)."""
    total = 0.0
    for m in range(1, terms + 1, 2):
        for n in range(1, terms + 1, 2):
            total += math.sin(m * math.pi / 2) * math.sin(n * math.pi / 2) / (m * n * (m**2 + n**2) ** 2)
    return 16 * q * a**4 / (math.pi**6 * d) * total


@pytest.mark.parametrize("level", [0.0, 3.0])
def test_a_simply_supported_plate_deflects_as_navier(shells, analyse, level):
    """At z = 0 and at z = 3, Code_Aster takes the mesh as plane: the points where supports meet are written in
    the plane."""
    analysis = analyse(shells.plate(level=level), "plate", 0.25)
    # Four curve supports sharing their corners: each corner is written once.
    analysis.project.write_results_to_ifc(analysis.mesh, "LoadCase", ["Reactions"])
    assert_reactions_written(analysis, "IfcStructuralCurveReaction")
    a, q, t = shells.PLATE_A, shells.PLATE_PRESSURE, shells.PLATE_T
    assert_balanced(analysis, [(0.0, 0.0, -q * a * a)])
    material = shells.CONCRETE
    d = material["E"] * t**3 / (12 * (1 - material["nu"] ** 2))
    # The largest deflection is the centre's; the mesh need not have a node exactly there.
    assert analysis.largest(0, 2) == pytest.approx(-_navier_centre(a, q, d), rel=0.01)


@pytest.mark.parametrize("rotational_stiffness", [None, 1.0e7])
def test_two_panels_at_a_right_angle_deflect_as_beams(shells, analyse, rotational_stiffness):
    """The slab is a cantilever from the wall's top, which turns under the slab's moment, and its joint may turn
    on a rotational spring: tip deflection = q L^4 / 8D + (M H / D + M / k) L + q L H / (E t), per unit width,
    with D = E t^3 / 12 (no Poisson's ratio) and M = q L^2 / 2."""
    condition = "fixed" if rotational_stiffness is None else f"rotspring:{rotational_stiffness}"
    analysis = analyse(shells.l_panels(condition), "l_panels", 0.25)
    q, s, h, w, t, e = shells.L_PRESSURE, shells.L_SPAN, shells.L_HEIGHT, shells.L_WIDTH, shells.L_T, shells.STRIP["E"]
    assert_balanced(analysis, [(0.0, 0.0, -q * s * w)])
    d = e * t**3 / 12
    moment = q * s**2 / 2
    expected = q * s**4 / (8 * d) + moment * h / d * s + q * s * h / (e * t)
    if rotational_stiffness:
        expected += moment / rotational_stiffness * s
    tip = np.isclose(analysis.points[:, 1], s) & np.isclose(analysis.points[:, 2], h)
    assert tip.sum() > 2
    assert analysis.displacements[0][tip, 2] == pytest.approx(-expected, rel=0.01)


@pytest.mark.parametrize("at, close", [((4.0, 3.0), 1e-6), ((2.9, 1.3), 5e-3)], ids=["corner", "inside"])
def test_a_slab_rests_on_a_post_below_it_where_the_file_joins_them(shells, analyse, at, close):
    """A post joined to the slab with an eccentricity holds it up where the relationship says, at a corner or inside:
    the slab does not sink there, and deflects as on a support at that point of its own plane. At a corner Salome meshes
    the two models alike, and inside not quite."""
    eccentric = analyse(shells.slab_on_a_post(*at), "slab_on_a_post", 0.25)
    direct = analyse(shells.slab_on_a_post(*at, arm=0.0), "slab_on_a_point", 0.25)
    load = (0.0, 0.0, -shells.POST_PRESSURE * shells.POST_X * shells.POST_Y)
    sunk = []
    for analysis in (eccentric, direct):
        assert_balanced(analysis, [load])
        sunk.append(analysis.largest(0, 2))
    place = np.isclose(eccentric.points, (*at, 0.0)).all(axis=1)
    assert place.any()
    assert np.abs(eccentric.displacements[0][place, 2]).max() < 1e-6 * abs(sunk[0])
    assert sunk[0] == pytest.approx(sunk[1], rel=close)


@pytest.mark.parametrize("joined", [False, True], ids=["to the ground", "to a joint"])
def test_a_spring_of_negative_stiffness_pushes_on_the_way_its_end_moves(shells, analyse, joined):
    """A cantilever under a load q per length would sink q L^4 / 8EI at its tip: the spring there, k times as stiff as
    the beam's 3 E I / L^3, changes that by 1 / (1 + k), and the tip's reaction is its force, downwards for k < 0."""
    analysis = analyse(shells.cantilever_on_a_spring(joined), "cantilever_on_a_spring", 0.25)
    q, l, share = shells.SPRING_LOAD, shells.SPRING_L, shells.SPRING_SHARE
    assert_balanced(analysis, [(0.0, 0.0, -q * l)])
    ei = shells.CONCRETE["E"] * shells.SPRING_SIDE**4 / 12
    tip = np.isclose(analysis.points[:, 0], l)
    sunk = q * l**4 / (8 * ei) / (1 + share)
    assert analysis.displacements[0][tip, 2].min() == pytest.approx(-sunk, rel=1e-6)
    (reaction,) = [row["FZ"] for row in analysis.rows if row["result"] == "Reactions" and row["item"] == "Tip"]
    assert reaction == pytest.approx(share * 3 * ei / l**3 * sunk, rel=1e-6)


@pytest.mark.parametrize("turned", [False, True])
def test_timber_twists_by_the_shear_modulus_it_states(shells, analyse, turned):
    """Each beam's tip turns by T L / G J. The plate held up at three corners and loaded at the fourth sinks there by
    3 P a^2 / G t^3, in an even twist, and the one sheared along its edges by s per length has the shear strain
    s / G t. An E / 2(1 + nu) in place of G would make each six times as stiff, as it is for the plate with its local
    axes turned by 45 degrees: along those the plate is bent and stretched, and not sheared."""
    analysis = analyse(shells.timber(x_axis=(1, 1, 0) if turned else (1, 0, 0)), "timber", 0.25)
    g, t, a = shells.TIMBER["G"], shells.TIMBER_T, shells.TIMBER_A
    x, y, wall = shells.TIMBER_X, shells.TIMBER_Y, shells.TIMBER_WALL
    constants = {
        "Solid": y * x**3 * (1 / 3 - 0.21 * x / y * (1 - x**4 / (12 * y**4))),
        "Hollow": 2 * wall * (x - wall) ** 2 * (y - wall) ** 2 / (x + y - 2 * wall),
        "I": ((y - wall) * wall**3 + 2 * x * wall**3) / 3,
    }
    for name, constant in constants.items():
        (tip,) = analysis.nodes(CommandFileConstructor({}).getGroupName(_ref(analysis, f"Tip {name}")))
        rotation = analysis.displacements[0][tip, 3]
        assert rotation == pytest.approx(shells.TIMBER_TWIST * shells.TIMBER_L / (g * constant), rel=1e-6)
    if turned:
        g = shells.TIMBER["E"] / (2 * (1 + shells.TIMBER["nu"]))
    corner = np.isclose(analysis.points, (a, a, 0.0)).all(axis=1)
    sunk = 3 * shells.TIMBER_CORNER * a**2 / (g * t**3)
    assert analysis.displacements[0][corner, 2] == pytest.approx(-sunk, rel=1e-6)
    # The strain from the nodes of the plate, a plane through the displacements along x and y.
    plate = analysis.points[:, 1] >= -1e-9
    ones = np.column_stack([analysis.points[plate][:, :2], np.ones(plate.sum())])
    (_, along_y, _), (along_x, _, _) = (
        np.linalg.lstsq(ones, analysis.displacements[1][plate, k], rcond=None)[0] for k in (0, 1)
    )
    assert along_x + along_y == pytest.approx(shells.TIMBER_SHEAR / (g * t), rel=1e-6)


def _slotted_strip_tip(shells, rib):
    """The deflection of the slotted slab's tip, as of a beam with the second moment of area the opening and the rib
    leave it: the integral of M(x) (L - x) / E I(x), by the middle of a thousand pieces."""
    length, pieces = shells.SLOT_L, 1000
    step = length / pieces
    x = (np.arange(pieces) + 0.5) * step
    width = np.where((x > shells.SLOT_FROM) & (x < shells.SLOT_TO), shells.SLOT_W - shells.SLOT_OPEN, shells.SLOT_W)
    load = shells.SLOT_PRESSURE * width * step
    moment = np.array([load[k + 1 :] @ (x[k + 1 :] - x[k]) for k in range(pieces)])
    inertia = width * shells.L_T**3 / 12 + (rib or 0.0) ** 4 / 12
    return float((moment * (length - x) / inertia).sum() * step / shells.STRIP["E"])


@pytest.mark.parametrize("rib", [None, 0.25])
def test_a_slab_with_an_opening_bends_and_weighs_as_what_is_left_of_it(shells, analyse, rib):
    """The slab carries its load and its weight on the area the opening leaves, and bends as a beam of the width left
    beside it. A rib along its axis is joined to it on either side of the opening, which it crosses alone: the two bend
    as one beam."""
    analysis = analyse(shells.slotted_strip(rib, self_weight=True), "slotted_strip", 0.15)
    area = shells.SLOT_L * shells.SLOT_W - (shells.SLOT_TO - shells.SLOT_FROM) * shells.SLOT_OPEN
    weight = shells.STRIP["rho"] * 9.81 * (shells.L_T * area + (rib or 0.0) ** 2 * shells.SLOT_L)
    assert_balanced(analysis, [(0.0, 0.0, -shells.SLOT_PRESSURE * area), (0.0, 0.0, -weight)])
    tip = np.isclose(analysis.points[:, 0], shells.SLOT_L)
    expected = _slotted_strip_tip(shells, rib)
    assert analysis.displacements[0][tip, 2].mean() == pytest.approx(-expected, rel=0.03)
    filled = expected * (1 - shells.SLOT_OPEN / shells.SLOT_W)
    assert abs(analysis.displacements[0][tip, 2].mean()) > 1.05 * filled


def _across(analysis, normal):
    """The largest displacement along a direction in the first case, with its sign."""
    along = analysis.displacements[0][:, :3] @ np.asarray(normal)
    return float(along[np.argmax(np.abs(along))])


@pytest.mark.parametrize("decimals", [5, 3])
def test_openings_are_left_out_of_surfaces_drawn_as_files_round_them(shells, analyse, decimals):
    """The slab with an opening and the one over a pit, on a slope turned in plan: the corners of the openings lie up to
    a rounding error off the plane of the outline. They carry and deflect as the level ones."""
    strip = analyse(shells.turned(shells.slotted_strip(), decimals), "turned_strip", 0.15)
    (slab,) = strip.data["members"]
    normal = np.array(slab["orientation"][2])
    area = shells.SLOT_L * shells.SLOT_W - (shells.SLOT_TO - shells.SLOT_FROM) * shells.SLOT_OPEN
    applied = -shells.SLOT_PRESSURE * area * normal
    (conversion,) = [row for row in strip.rows if row["result"] == "LoadConversion"]
    assert conversion["relative_force"] < 1e-5
    assert strip.reactions[0] == pytest.approx(-applied, abs=2e-3 * np.linalg.norm(applied))
    assert _across(strip, normal) == pytest.approx(-_slotted_strip_tip(shells, None), rel=0.05)
    level, pit = (
        analyse(ifc_file, name, 0.2)
        for name, ifc_file in (
            ("level_pit", shells.slab_over_a_pit()),
            ("turned_pit", shells.turned(shells.slab_over_a_pit(), decimals)),
        )
    )
    (slab,) = pit.data["members"]
    assert _across(pit, slab["orientation"][2]) == pytest.approx(level.largest(0, 2), rel=0.02)


@pytest.mark.parametrize("at, pitch", [((4.0, 3.0), 35.0), ((2.9, 1.3), 90.0)], ids=["roof's corner", "inside a wall"])
def test_a_surface_drawn_to_the_millimetre_is_held_where_an_arm_joins_it(shells, analyse, at, pitch):
    """The point where the relationship joins the surface comes from its axes, a rounding error off the surface as its
    corners are drawn: it is taken on the surface, and the support at the arm's end holds it there. Salome makes no
    plane of a sloped roof's rounded corners, and meshes no point inside it."""
    ifc_file = shells.slab_on_a_post(*at)
    for condition in ifc_file.by_type("IfcBoundaryNodeCondition"):
        for name in ("TranslationalStiffnessX", "TranslationalStiffnessY"):
            setattr(condition, name, ifc_file.create_entity("IfcBoolean", True))
    analysis = analyse(shells.turned(ifc_file, 3, pitch), "turned_post", 0.25)
    (slab,) = analysis.data["members"]
    normal = np.array(slab["orientation"][2])
    applied = -shells.POST_PRESSURE * shells.POST_X * shells.POST_Y * normal
    assert analysis.reactions[0] == pytest.approx(-applied, abs=2e-3 * np.linalg.norm(applied))
    (point,) = [rel["eccentricity"]["point_on_member"] for rel in slab["connections"] if rel["eccentricity"]]
    place = np.linalg.norm(analysis.points - point, axis=1) < 1e-3
    assert place.any()
    held = np.abs(analysis.displacements[0][place, :3] @ normal).max()
    assert held < 1e-2 * abs(_across(analysis, normal))


def test_a_slab_spans_over_the_opening_of_its_surface_support(shells, analyse):
    """The support holds nothing in its opening: the slab deflects there as over the same support drawn in four pieces
    around it. It is nearly a square plate clamped along its edges, 0.001265 q a^4 / D at its centre (Timoshenko and
    Woinowsky-Krieger, table 35): the support holds the slab's nodes and not their rotations, so that the slab turns a
    little over the first element beside the pit, by a tenth of the deflection at this mesh."""
    a, q, t = shells.WELL_A, shells.WELL_PRESSURE, shells.WELL_T
    found = []
    for pieces in (False, True):
        analysis = analyse(shells.slab_over_a_pit(pieces), f"slab_over_a_pit_{pieces}", 0.1)
        assert_balanced(analysis, [(0.0, 0.0, -q * a * a)])
        found.append(analysis.largest(0, 2))
    assert found[0] == pytest.approx(found[1], rel=0.01)
    d = shells.CONCRETE["E"] * t**3 / (12 * (1 - shells.CONCRETE["nu"] ** 2))
    assert 1.0 < -found[0] / (0.001265 * q * shells.WELL_OPEN**4 / d) < 1.15


def test_a_point_on_one_side_of_a_joint_splits_both_sides_alike(shells, analyse):
    """A point connection on the wall's top edge, inside the joint's line, splits the wall's edge there. The
    joint's line and the slab's edge are split at it too, so the three are meshed with the same nodes and tied
    pairwise; the point carries nothing, so the slab deflects as without it."""
    analysis = analyse(shells.l_panels(mark=True), "l_panels_mark", 0.25)
    q, s, h, w, t, e = shells.L_PRESSURE, shells.L_SPAN, shells.L_HEIGHT, shells.L_WIDTH, shells.L_T, shells.STRIP["E"]
    joint = analysis.nodes(CommandFileConstructor({}).getGroupName(_ref(analysis, "Joint")))
    wall, slab = (analysis.nodes(analysis.group(member, "Joint")) for member in ("Wall", "Slab"))
    assert len(joint) == len(wall) == len(slab)
    mark = np.isclose(analysis.points[joint, 0], w / 3)
    assert mark.sum() == 1, "the joint has a node at the point"
    assert_balanced(analysis, [(0.0, 0.0, -q * s * w)])
    d = e * t**3 / 12
    moment = q * s**2 / 2
    expected = q * s**4 / (8 * d) + moment * h / d * s + q * s * h / (e * t)
    tip = np.isclose(analysis.points[:, 1], s) & np.isclose(analysis.points[:, 2], h)
    assert analysis.displacements[0][tip, 2] == pytest.approx(-expected, rel=0.01)


def test_walls_meeting_in_a_t_are_tied_once_where_lines_end_inside_others(shells, analyse):
    """The cross wall's joints end inside the main wall's top joint and base: those lines have a node at each
    such end, the ties there are written once, so Code_Aster finds no redundant one, and the slab's load comes
    down through both walls."""
    analysis = analyse(shells.t_walls(), "t_walls", 0.25)
    q, s, w = shells.L_PRESSURE, shells.L_SPAN, shells.L_WIDTH
    for name in ("Joint", "Base"):
        line = analysis.nodes(CommandFileConstructor({}).getGroupName(_ref(analysis, name)))
        meets = np.isclose(analysis.points[line, 0], shells.T_CROSS_X)
        assert meets.sum() == 1, f"{name} has a node where the cross wall meets it"
    assert_balanced(analysis, [(0.0, 0.0, -q * s * 2 * w)])


def test_a_loop_of_ties_along_a_line_is_tied_once_and_solves_as_without_it(shells, analyse):
    """Over the first half of the joint line the walls' tie repeats the slab's two: the repeated rows are left out
    on the nodes inside that stretch, Code_Aster finds no redundant one, and the model deflects as the one whose
    walls' tie covers the second half only."""
    looped = analyse(shells.walls_loop(), "walls_loop", 0.25)
    plain = analyse(shells.walls_loop(looped=False), "walls_plain", 0.25)
    q, s, w = shells.L_PRESSURE, shells.L_SPAN, shells.L_WIDTH
    # The reactions balance the load; the moment residual, 2.4e-6 of the load in both (the unloaded upper wall
    # stands free on the joint), is the same in both to a millionth.
    rows = []
    for analysis in (looped, plain):
        assert analysis.reactions[0] == pytest.approx((0.0, 0.0, q * s * w), abs=1e-6 * q * s * w)
        (row,) = [row for row in analysis.rows if row["result"] == "SolutionEquilibrium"]
        assert row["relative_force"] < 1e-6
        rows.append(row)
    assert rows[0]["relative_moment"] == pytest.approx(rows[1]["relative_moment"], rel=1e-6)
    tips = []
    for a in (looped, plain):
        tip = np.nonzero(np.isclose(a.points[:, 1], s) & np.isclose(a.points[:, 2], shells.L_HEIGHT))[0]
        tips.append(a.displacements[0][tip[np.argsort(a.points[tip, 0])], 2])
    assert len(tips[0]) > 2
    assert tips[0] == pytest.approx(tips[1], rel=1e-6)
    assert looped.largest(0, 2) == pytest.approx(plain.largest(0, 2), rel=1e-6)


def test_two_panels_at_a_right_angle_under_their_own_weight(shells, analyse):
    """The load case states the self-weight, SelfWeightCoefficients (0, 0, -1): each panel carries rho g t per area
    downwards. The slab is a cantilever under q = rho g t, and the wall also shortens under its own weight by
    rho g h^2 / (2 E) at its top; the reactions carry the two panels' weight."""
    analysis = analyse(shells.l_panels(self_weight=True), "l_panels_weight", 0.25)
    s, h, w, t = shells.L_SPAN, shells.L_HEIGHT, shells.L_WIDTH, shells.L_T
    e, rho, g = shells.STRIP["E"], shells.STRIP["rho"], 9.81
    q = rho * g * t
    assert_balanced(analysis, [(0.0, 0.0, -q * (s + h) * w)])
    d = e * t**3 / 12
    moment = q * s**2 / 2
    expected = q * s**4 / (8 * d) + moment * h / d * s + q * s * h / (e * t) + rho * g * h**2 / (2 * e)
    tip = np.isclose(analysis.points[:, 1], s) & np.isclose(analysis.points[:, 2], h)
    assert analysis.displacements[0][tip, 2] == pytest.approx(-expected, rel=0.01)


def _ref(analysis, name):
    return next(item["ref_id"] for item in analysis.data["connections"] if item["Name"] == name)


def test_a_wall_settles_on_its_base_springs_by_their_length(shells, analyse):
    """The base springs carry the wall's load q L H at KZ by length: the base settles q H / KZ, and the wall
    shortens by q H^2 / (2 E t) above it."""
    analysis = analyse(shells.wall_on_springs(), "wall", 0.5)
    q, h, t, e = shells.WALL_LOAD, shells.WALL_H, shells.WALL_T, shells.CONCRETE["E"]
    assert_balanced(analysis, [(0.0, 0.0, -q * shells.WALL_L * h)])
    base = analysis.nodes(analysis.group("Wall", "Base"))
    settlement = q * h / shells.WALL_KZ
    assert analysis.displacements[0][base, 2] == pytest.approx(-settlement, rel=1e-3)
    top = np.isclose(analysis.points[:, 2], h)
    assert analysis.displacements[0][top, 2] == pytest.approx(-settlement - q * h**2 / (2 * e * t), rel=1e-3)


def test_a_spring_between_two_walls_acts_along_the_relationship_axes(shells, analyse):
    """The upper wall hangs on its joint spring, along its own vertical y axis: the joint opens by q h / k."""
    analysis = analyse(shells.stacked_walls(), "stacked", 0.5)
    q, h, l = shells.STACK_LOAD, shells.STACK_H, shells.STACK_L
    assert_balanced(analysis, [(0.0, 0.0, -q * l * h)])
    # The nodes of each wall along the joint, in order along it, so that the two walls pair node by node.
    upper, lower = (
        analysis.displacements[0][sorted(nodes, key=lambda n: analysis.points[n][0])]
        for nodes in (analysis.nodes(analysis.group(name, "Joint")) for name in ("Upper", "Lower"))
    )
    # Node by node, so that the end nodes, which stand for half a segment, are checked as well.
    assert upper[:, 2] - lower[:, 2] == pytest.approx(-q * h / shells.JOINT_K, rel=1e-3)
    assert upper[:, :2] == pytest.approx(lower[:, :2], abs=1e-9)


def test_salome_writes_the_mesh_in_med_4_0(shells, tmp_path):
    """Salome 9.16 writes MED 6.0 unless asked for an older version, and Code_Aster 17.4 reads up to MED 4.2: the
    script asks for 4.0 (ExportMED minor=40)."""
    project = _project(shells.frame(), tmp_path, "frame")
    mesh = project.create_mesh(project.get_models()[0], {"mesh_size": 0.5})
    with h5py.File(mesh["med_path"], "r") as med:
        info = med["INFOS_GENERALES"].attrs
        assert (int(info["MAJ"]), int(info["MIN"])) == (4, 0)


def test_a_frame_with_one_load_case_runs_and_writes_its_results(shells, analyse):
    """The tip of a beam on a column, both clamped together: P L^3 / 3EI + P L^2 H / EI + P H / EA."""
    analysis = analyse(shells.frame(), "frame", 0.5)
    p, l, h, side, e = (
        shells.FRAME_LOAD,
        shells.FRAME_SPAN,
        shells.FRAME_HEIGHT,
        shells.FRAME_SIDE,
        shells.CONCRETE["E"],
    )
    assert_balanced(analysis, [(0.0, 0.0, -p)])
    i, area = side**4 / 12, side**2
    expected = p * l**3 / (3 * e * i) + p * l**2 * h / (e * i) + p * h / (e * area)
    tip = np.argmin(np.linalg.norm(analysis.points - (l, 0.0, h), axis=1))
    assert analysis.displacements[0][tip, 2] == pytest.approx(-expected, rel=1e-6)
    rows = analysis.project.write_results_to_ifc(analysis.mesh, "LoadCase", ["Displacements", "Reactions"])
    assert rows
    assert_reactions_written(analysis, "IfcStructuralPointReaction")


def test_a_beam_drawn_a_hair_past_its_knee_is_tied_there(shells, analyse):
    """The beam starts 2 micrometres behind the knee, within the model's tolerance, which the connection check
    takes for the same point: the mesh merges the two, and the frame carries its load as the one drawn exactly,
    to the micrometre the beam's end moves (a millionth of its span)."""
    analysis = analyse(shells.frame(overrun=2.0e-6), "frame_overrun", 0.5)
    p, l, h, side, e = (
        shells.FRAME_LOAD,
        shells.FRAME_SPAN,
        shells.FRAME_HEIGHT,
        shells.FRAME_SIDE,
        shells.CONCRETE["E"],
    )
    assert_balanced(analysis, [(0.0, 0.0, -p)])
    i, area = side**4 / 12, side**2
    expected = p * l**3 / (3 * e * i) + p * l**2 * h / (e * i) + p * h / (e * area)
    tip = np.argmin(np.linalg.norm(analysis.points - (l, 0.0, h), axis=1))
    assert analysis.displacements[0][tip, 2] == pytest.approx(-expected, rel=1e-5)


def test_a_support_drawn_a_hair_beside_a_beam_carries_its_share(shells, analyse):
    """The middle support of a beam over two spans is drawn 2 micrometres beside it, within the model's
    tolerance: the beam is split there and tied to it, and the supports carry 5/16, 11/8 and 5/16 of a span's
    load, as over supports drawn exactly."""
    analysis = analyse(shells.two_spans(beside=2.0e-6), "two_spans_beside", 0.5)
    p = shells.SPANS_LOAD
    assert_balanced(analysis, [(0.0, 0.0, -2 * p)])
    reactions = {row["item"]: row["FZ"] for row in analysis.rows if row["result"] == "Reactions"}
    assert reactions == pytest.approx({"A": 5 * p / 16, "B": 11 * p / 8, "C": 5 * p / 16}, rel=1e-6)


def _reactions_fz(analysis):
    """The vertical reaction of each support, summed over its nodes."""
    reactions = {}
    for row in analysis.rows:
        if row["result"] == "Reactions":
            reactions[row["item"]] = reactions.get(row["item"], 0.0) + row["FZ"]
    return reactions


@pytest.mark.parametrize("above", [0.0, 2.0e-6])
def test_a_line_support_across_a_beam_holds_it_where_they_cross(shells, analyse, above):
    """The middle support of a beam over two spans is a line support across the beam, drawn through it or 2
    micrometres above it, that a second beam lies along: the beam is tied to the line where they cross, and the
    supports carry 5/16, 11/8 and 5/16 of a span's load."""
    model = shells.two_spans(beside=above, crossing=True, sleeper=True)
    analysis = analyse(model, f"two_spans_crossing_{above:g}", 0.5)
    p = shells.SPANS_LOAD
    assert_balanced(analysis, [(0.0, 0.0, -2 * p)])
    assert _reactions_fz(analysis) == pytest.approx({"A": 5 * p / 16, "B": 11 * p / 8, "C": 5 * p / 16}, rel=1e-6)
    # The shear jumps from 11/16 of a span's load to minus that where the line crosses the beam.
    (rows,) = _internal_forces(analysis, "Beam")
    before, after = [row for row in rows if row["s"] == pytest.approx(shells.SPANS_L)]
    assert (before["VZ"], after["VZ"]) == pytest.approx((11 * p / 16, -11 * p / 16), rel=1e-6)
    assert (before["MFY"], after["MFY"]) == pytest.approx([3 * p * shells.SPANS_L / 16] * 2, rel=1e-6)


@pytest.mark.parametrize("length", [2.0, 2.15])
def test_beams_along_parts_of_a_sprung_line_settle_evenly(shells, analyse, length):
    """Each beam's spring stands for the length of the line it lies on, not the half segment past its end: under
    a uniform load the two beams settle alike, their joined ends as their far ends, by about the load over the
    stiffness (the springs act at the nodes, so the settlement varies along a beam by a fraction of a percent).
    The line, which the springs join to the beams, carries the load. Beams of 2.15 m are meshed into segments of
    0.43 m, whose nodes on a beam and on the line may differ by rounding: Code_Aster refused the spring between two
    such nodes as a segment of non-zero length (MODELISA_90)."""
    analysis = analyse(shells.sprung_beams(length), f"sprung_beams_{length:g}", 0.5)
    q, k = shells.SPRUNG_LOAD, shells.SPRUNG_K
    assert_balanced(analysis, [(0.0, 0.0, -2 * q * length)])
    settled = {}
    for name in ("Left", "Right"):
        nodes = analysis.nodes(analysis.group(name, "Line"))
        settled[name] = analysis.displacements[0][nodes, 2][np.argsort(np.asarray(analysis.points)[nodes, 0])]
    left, right = settled["Left"], settled["Right"]
    assert right == pytest.approx(left, rel=1e-6)
    assert left[-1] == pytest.approx(left[0], rel=1e-6)
    assert np.mean(left) == pytest.approx(-q / k, rel=1e-2)


@pytest.mark.parametrize(
    "arm, ground, options",
    [
        (0.0, False, {}),
        (0.5, False, {}),
        (0.5, True, {}),
        (0.0, False, {"turned": True}),
        (0.0, False, {"beside": 2e-6}),
    ],
)
def test_a_column_turns_on_the_springs_of_its_foot(shells, analyse, arm, ground, options):
    """A load P at the top of a column of length h moves it by P h^3 / 3EI, and by P h^2 / K for the spring at its foot,
    K being the one about the column's own axis across the load. Where the base turns on a spring G to the ground
    as well, a further P H^2 / G, H being the height above the base. The base reacts with P and its moment P H, through
    the spring of the relationship and, with arm, through the eccentricity. The same with the relationship's axes turned
    and its stiffnesses swapped, and with the base drawn a rounding error beside the foot: Code_Aster refuses a spring of
    any length, so the foot is moved onto the base."""
    analysis = analyse(shells.sprung_column(arm, ground, **options), f"column_{arm:g}_{ground:d}", 0.5)
    p, high = shells.SWAY_LOAD, shells.SWAY_H
    h, ei = high - arm, shells.CONCRETE["E"] * shells.SWAY_SIDE**4 / 12
    assert_balanced(analysis, [(p, 0.0, 0.0), (0.0, p, 0.0)])
    for case, k in enumerate((shells.SWAY_KY, shells.SWAY_KZ)):
        expected = p * h**3 / (3 * ei) + p * h**2 / k + (p * high**2 / shells.SWAY_GROUND if ground else 0.0)
        assert analysis.largest(case, case) == pytest.approx(expected, rel=1e-6)
    along_x, along_y = [row for row in analysis.rows if row["result"] == "Reactions"]
    assert [along_x[k] for k in results.REACTIONS] == pytest.approx([-p, 0, 0, 0, -p * high, 0], abs=1e-6 * p)
    # The load along y passes the base at the distance it is drawn beside the column.
    twist = p * options.get("beside", 0.0)
    assert [along_y[k] for k in results.REACTIONS] == pytest.approx([0, -p, 0, p * high, 0, twist], abs=1e-6 * p)


def test_a_beam_along_part_of_a_line_support_is_held_where_it_lies(shells, analyse):
    """A beam's end lies along part of a fixed line support, and a second beam along the rest: the line clamps
    the first beam where the line starts, and the supports carry 5/16 and 11/16 of the load. There the beam's shear
    11 P / 16 and moment 3 P L / 16 end: past it, along the line, it has none."""
    analysis = analyse(shells.propped_beam(), "propped_beam", 0.5)
    p, l = shells.PROPPED_LOAD, shells.PROPPED_L
    assert_balanced(analysis, [(0.0, 0.0, -p)])
    assert _reactions_fz(analysis) == pytest.approx({"A": 5 * p / 16, "B": 11 * p / 16}, rel=1e-6)
    (rows,) = _internal_forces(analysis, "Beam")
    assert [row["s"] for row in rows] == pytest.approx([0.0, 0.5, 1.0, 1.5, 1.5, 2.0, 2.5, 3.0, 3.0, 3.5, 4.0])
    assert [rows[i]["VZ"] for i in (7, 8, 9)] == pytest.approx([11 * p / 16, 0.0, 0.0], abs=1e-6 * p)
    assert [rows[i]["MFY"] for i in (7, 8, 9)] == pytest.approx([3 * p * l / 16, 0.0, 0.0], abs=1e-6 * p)


def _bending(widths, length, load, s):
    """The shear and the moment at s of a beam on two supports that carries the load per area over the widths of
    panel [(start, end, width at the start, width at the end)], by statics."""

    def carried(upto):
        """The load up to a place and its moment about the beam's start, by Simpson's rule, exact for these."""
        total = np.zeros(2)
        for a, b, p, q in widths:
            last = min(upto, b)
            for at, weight in ((a, 1), ((a + last) / 2, 4), (last, 1)) if last > a else ():
                width = p + (at - a) * (q - p) / (b - a)
                total += load * width * np.array([1.0, at]) * weight * (last - a) / 6
        return total

    whole, before = carried(length), carried(s)
    start = whole[0] - whole[1] / length
    return start - before[0], start * s - (before[0] * s - before[1])


@pytest.mark.parametrize("sides, hang", [("SENW", 0.0), ("SN", 0.0), ("SN", 0.5), ("S", 0.0), ("SE", 0.0)])
def test_a_load_transfer_panel_loads_the_beams_it_bears_on(shells, analyse, sides, hang):
    """The beams under a load-transfer panel carry the trapezia and triangles of a two-way deck, half of a deck that
    spans one way, and the whole of a balcony with its torque; their shear and moment are those of statics at every node,
    in the load cases and in their combination, and the panel adds no stiffness and no mesh. With two beams at a corner,
    each part of the load goes to its nearest beam alone, and the moment that loses is known to the load check."""
    x, y, loads = shells.DECK_X, shells.DECK_Y, (shells.DECK_LOAD, -shells.DECK_UPLIFT)
    analysis = analyse(shells.deck(sides, hang), f"deck_{sides}_{hang:g}", 0.5)
    assert_balanced(analysis, [(0.0, 0.0, -load * x * (y + 2 * hang)) for load in loads])
    half = y / 2
    along_x = {
        "SENW": [(0, half, 0, half), (half, x - half, half, half), (x - half, x, half, 0)],
        "SN": [(0, x, half + hang, half + hang)],
        "S": [(0, x, y, y)],
        "SE": [(0, x - y, y, y), (x - y, x, y, 0)],
    }[sides]
    widths = {"S": (x, along_x), "N": (x, along_x)}
    widths["E"] = widths["W"] = (y, [(0, half, 0, half), (half, y, half, 0)] if sides == "SENW" else [(0, y, 0, y)])
    engine = {"with_docker": True, "docker_image": IMAGE, "launcher": LAUNCHER}
    analysis.project.run_code_aster(analysis.mesh, "LoadCombination", **engine)
    combined = sum(factor * load for factor, load in zip(shells.DECK_FACTORS, loads))
    for side in sides:
        length, width = widths[side]
        cases = [
            *_internal_forces(analysis, f"Beam {side}"),
            *_internal_forces(analysis, f"Beam {side}", "LoadCombination"),
        ]
        for rows, load in zip(cases, (*loads, combined), strict=True):
            for row in rows:
                shear, moment = _bending(width, length, load, row["s"])
                size = abs(load) * x * y
                assert row["VZ"] == pytest.approx(-shear, abs=1e-6 * size)
                assert abs(row["MFY"]) == pytest.approx(abs(moment), abs=1e-6 * size)
                torque = load * x * y**2 / 2 * (row["s"] / x - 0.5) if sides == "S" else 0.0
                assert row["MT"] == pytest.approx(torque, abs=1e-6 * size)
    for row in analysis.rows:
        if row["result"] == "LoadConversion":
            lost = np.array([row["difference_MX"], row["difference_MY"]])
            # Of the load nearest to S and that nearest to E, the moments about x and about y.
            load = loads[0] if row["case"] == "LC1" else loads[1]
            expected = load * np.array([x * y**2 / 2 - y**3 / 3, y**3 / 6]) if sides == "SE" else np.zeros(2)
            assert lost == pytest.approx(expected, abs=1e-6 * abs(load) * x * y * x)


def test_a_load_transfer_panel_bends_the_wall_it_stands_out_from(shells, analyse):
    """A canopy passes its load to the top of its wall with its moment, which bends the wall by M H^2 / 2EI, and its
    weight as well; and a load by length on the connection at the wall's top, stated in the file, moves it by
    w H^3 / 3EI."""
    x, d, h, t = shells.CANOPY_X, shells.CANOPY_D, shells.CANOPY_H, shells.CANOPY_T
    analysis = analyse(shells.canopy(), "canopy", 0.25)
    weight = shells.CONCRETE["rho"] * 9.81 * x * (h * shells.BOX_T + d * t)
    assert_balanced(analysis, [(0, 0, -shells.CANOPY_LOAD * x * d), (0, shells.CANOPY_PUSH * x, 0), (0, 0, -weight)])
    stiffness = shells.CONCRETE["E"] * shells.BOX_T**3 / 12
    moments = [shells.CANOPY_LOAD * d**2 / 2, shells.CONCRETE["rho"] * 9.81 * t * d**2 / 2]
    assert analysis.largest(0, 1) == pytest.approx(moments[0] * h**2 / (2 * stiffness), rel=1e-4)
    assert analysis.largest(1, 1) == pytest.approx(shells.CANOPY_PUSH * h**3 / (3 * stiffness), rel=2e-3)
    assert analysis.largest(2, 1) == pytest.approx(moments[1] * h**2 / (2 * stiffness), rel=1e-4)


def test_loads_on_a_panel_reach_its_line_support_and_its_beam(shells, analyse):
    """A point load on a load-transfer panel, a third of the span from its line support, leaves two thirds there and a
    third on the beam opposite, where it acts along them; a line load across the span leaves half on each."""
    x, y, point, line = shells.SPAN_X, shells.SPAN_Y, shells.SPAN_POINT, shells.SPAN_LINE
    analysis = analyse(shells.spanning_panel(), "spanning_panel", 0.5)
    assert_balanced(analysis, [(0.0, 0.0, -point), (0.0, 0.0, -line * y)])
    reactions = {}
    for row in analysis.rows:
        if row["result"] == "Reactions":
            at = reactions.setdefault((row["case"], row["item"]), [0.0, 0.0])
            at[0] += row["FZ"]
            at[1] += row["FZ"] * row["x"]
    expected = {
        ("LC1", "Ground"): [2 * point / 3, 2 * point / 3 * x / 4],
        ("LC1", "Left"): [point / 4, 0.0],
        ("LC1", "Right"): [point / 12, point / 12 * x],
        ("LC2", "Ground"): [line * y / 2, line * y / 2 * x / 2],
        ("LC2", "Left"): [line * y / 4, 0.0],
        ("LC2", "Right"): [line * y / 4, line * y / 4 * x],
    }
    assert reactions.keys() == expected.keys()
    for key, values in expected.items():
        assert reactions[key] == pytest.approx(values, abs=1e-6 * point), key


def _internal_forces(analysis, item, target="LoadCase"):
    """The rows of the internal forces of a member, by case or combination."""
    rows = analysis.project.read_results(analysis.mesh, target, ["InternalForces"])
    cases = analysis.data["load_cases" if target == "LoadCase" else "load_combinations"]
    return [[row for row in rows if row["item"] == item and row["case"] == case["Name"]] for case in cases]


def test_a_beam_has_two_rows_at_a_joint_between_its_ends_in_every_case(shells, analyse):
    """A beam of span L on two supports, with a point connection in its middle, under a point load P there and, in a
    second case, under a load q by length. The shear is P / 2 before the load and - P / 2 after it, and in the second
    case q (L / 2 - s), with no jump; the moment is P s / 2 up to the middle, and q s (L - s) / 2. The forces of a
    combination are the sum of the cases' by its factors, row by row."""
    analysis = analyse(shells.jointed_beam(), "jointed_beam", 0.5)
    p, q, l = shells.JOINTED_LOAD, shells.JOINTED_LINE_LOAD, shells.JOINTED_L
    point, line = _internal_forces(analysis, "Beam")
    engine = {"with_docker": True, "docker_image": IMAGE, "launcher": LAUNCHER}
    analysis.project.run_code_aster(analysis.mesh, "LoadCombination", **engine)
    (combined,) = _internal_forces(analysis, "Beam", "LoadCombination")
    for in_point, in_line, row in zip(point, line, combined, strict=True):
        assert row["node"] == in_point["node"]
        for name in CURVE_FORCES:
            expected = np.dot(shells.JOINTED_FACTORS, (in_point[name], in_line[name]))
            assert row[name] == pytest.approx(expected, abs=1e-6 * p)
    for rows in (point, line):
        assert [row["s"] for row in rows] == pytest.approx([0.0, 0.5, 1.0, 1.5, 2.0, 2.0, 2.5, 3.0, 3.5, 4.0])
    for i, (at_p, at_q) in enumerate(zip(point, line, strict=True)):
        s = at_p["s"]
        # Code_Aster gives a shear upwards on the part before the section, and a moment that bends the beam downwards,
        # as negative VZ and MFY.
        assert at_p["VZ"] == pytest.approx(-p / 2 if i < 5 else p / 2, rel=1e-6)
        assert at_p["MFY"] == pytest.approx(-p * min(s, l - s) / 2, abs=1e-6 * p)
        assert at_q["VZ"] == pytest.approx(-q * (l / 2 - s), abs=1e-6 * q)
        assert at_q["MFY"] == pytest.approx(-q * s * (l - s) / 2, abs=1e-6 * q)


def test_the_forces_of_a_beam_on_a_sprung_line_are_its_own(shells, analyse):
    """The left of two beams on a sprung line, under a load q by length: its first node's spring carries K DZ times half
    a segment, R, and up to the next node the moment is R s - q s^2 / 2. The spring's own force is in none of it."""
    analysis = analyse(shells.sprung_beams(), "sprung_beams_forces", 0.5)
    (rows,) = _internal_forces(analysis, "Left")
    first = np.argmin(np.linalg.norm(analysis.points - (0.0, 0.0, 0.0), axis=1))
    reaction = -shells.SPRUNG_K * 0.25 * analysis.displacements[0][first, 2]
    moment = reaction * 0.5 - shells.SPRUNG_LOAD * 0.5**2 / 2
    assert rows[1]["s"] == pytest.approx(0.5) and moment == pytest.approx(-3.93, abs=0.01)
    assert rows[1]["MFY"] == pytest.approx(-moment, abs=1e-6 * shells.SPRUNG_LOAD)


def test_the_moments_of_a_slab_are_those_of_a_beam_of_its_width(shells, analyse):
    """The slab cantilevered from the wall under a pressure q, with Poisson's ratio zero: q (S - v)^2 / 2 by width at v
    from the wall, to a hundredth of the largest at this mesh."""
    analysis = analyse(shells.l_panels(), "l_panels_forces", 0.25)
    (rows,) = _internal_forces(analysis, "Slab")
    q, span = shells.L_PRESSURE, shells.L_SPAN
    expected = [q * (span - row["v"]) ** 2 / 2 for row in rows]
    assert [abs(row["MYY"]) for row in rows] == pytest.approx(expected, abs=0.01 * q * span**2 / 2)


def _by_side(analysis, item, rows, axis, at):
    """The rows of a surface member at the nodes where its coordinate axis is at, in two lists: the rows of the elements
    before that line, then the rows of the elements past it."""
    before, past = set(), set()
    for element in analysis.project.read_results(analysis.mesh, "LoadCase", ["SurfaceElements"]):
        if element["item"] == item:
            along = [rows[row][axis] for row in element["rows"]]
            on_line = [row for row, place in zip(element["rows"], along) if place == pytest.approx(at)]
            (past if np.mean(along) > at else before).update(on_line)
    assert not before & past
    return [[rows[row] for row in sorted(side)] for side in (before, past)]


def test_a_wall_over_two_storeys_has_the_force_below_a_floor_and_above_it(shells, analyse):
    """The wall is one member, with a floor framing into it at mid-height and a roof at its top. Each slab brings it the
    load on the slab less the reaction of the slab's far support. Above the floor the wall carries the roof's part, and
    below it both. The force varies a little along the floor's line, so its sum there is compared, to a hundredth."""
    analysis = analyse(shells.storeys(), "storeys", 0.5)
    (rows,) = _internal_forces(analysis, "Wall")
    load = shells.STOREY_PRESSURE * shells.STOREY_S * shells.STOREY_W
    reactions = [row for row in analysis.rows if row["result"] == "Reactions"]
    roof = load - sum(row["FZ"] for row in reactions if row["item"] == "Far roof")
    floor = load - sum(row["FZ"] for row in reactions if row["item"] == "Far floor")
    assert floor > 0.9 * roof  # The two sides differ by far more than the tolerance.
    below, above = _by_side(analysis, "Wall", rows, "z", shells.STOREY_H)
    for side, carried in ((below, roof + floor), (above, roof)):
        x, force = np.array(sorted((row["x"], row["NYY"]) for row in side)).T
        assert len(x) == round(shells.STOREY_W / 0.5) + 1
        assert np.sum(np.diff(x) * (force[1:] + force[:-1]) / 2) == pytest.approx(-carried, rel=1e-2)


def test_a_slab_clamped_on_a_line_inside_has_the_moment_of_each_side(shells, analyse):
    """The slab is two cantilevers of A and B from the line, under a pressure q: q A^2 / 2 and q B^2 / 2 by width there,
    to a hundredth of the larger at this mesh."""
    analysis = analyse(shells.clamped_strip(), "clamped_strip", 0.25)
    (rows,) = _internal_forces(analysis, "Slab")
    q, a, b = shells.STRIP_PRESSURE, shells.STRIP_A, shells.STRIP_B
    for side, span in zip(_by_side(analysis, "Slab", rows, "y", a), (a, b), strict=True):
        assert len(side) == round(shells.STRIP_W / 0.25) + 1
        for row in side:
            assert abs(row["MYY"]) == pytest.approx(q * span**2 / 2, abs=0.01 * q * a**2 / 2)


def test_supports_drawn_a_hair_off_a_plate_hold_it_as_drawn_exactly(shells, analyse):
    """A pinned post 2 micrometres under the plate's centre and an edge support 2 micrometres outside its edge,
    within the model's tolerance, hold the plate as the same supports drawn exactly: the same reactions and the
    same deflection, to the change in the mesh the 2 micrometres make."""
    drawn = analyse(shells.plate(post=2.0e-6, edge_offset=2.0e-6), "plate_off", 0.25)
    exact = analyse(shells.plate(post=0.0), "plate_exact", 0.25)
    a, q = shells.PLATE_A, shells.PLATE_PRESSURE
    for analysis in (drawn, exact):
        assert_balanced(analysis, [(0.0, 0.0, -q * a * a)])
    reactions = [
        {row["item"]: row["FZ"] for row in analysis.rows if row["result"] == "Reactions"} for analysis in (drawn, exact)
    ]
    assert reactions[0]["Post"] > 0.1 * q * a * a
    assert reactions[0] == pytest.approx(reactions[1], rel=1e-6, abs=1e-6 * q * a * a)
    assert drawn.largest(0, 2) == pytest.approx(exact.largest(0, 2), rel=1e-6)


@pytest.mark.parametrize("mesh", [0.25, 0.6])
def test_two_line_supports_crossing_under_a_plate_hold_it_as_four_meeting_at_the_crossing(shells, analyse, mesh):
    """Two line supports cross under a plate, each drawn as one line: they hold it as the same supports drawn as
    four lines meeting at the crossing, with the same reactions and deflection. With 0.6, a line drawn through
    has a node at the crossing only where it is split there."""
    through = analyse(shells.plate(cross="through"), f"plate_cross_{mesh:g}", mesh)
    halves = analyse(shells.plate(cross="halves"), f"plate_halves_{mesh:g}", mesh)
    a, q = shells.PLATE_A, shells.PLATE_PRESSURE
    totals = []
    for analysis in (through, halves):
        assert_balanced(analysis, [(0.0, 0.0, -q * a * a)])
        reactions = _reactions_fz(analysis)
        cross = sum(fz for item, fz in reactions.items() if item.startswith("Cross"))
        totals.append({"Cross": cross, **{k: v for k, v in reactions.items() if not k.startswith("Cross")}})
    assert totals[0]["Cross"] > 0.1 * q * a * a
    assert totals[0] == pytest.approx(totals[1], rel=1e-6, abs=1e-6 * q * a * a)
    assert through.largest(0, 2) == pytest.approx(halves.largest(0, 2), rel=1e-6)


def _euler_beam_deflections(xs, held, ei, load):
    """The deflections of an Euler beam over the nodes at xs, the nodes where held is True kept from deflecting
    and free to turn, under a load at its last node: Euler beam elements give them exactly at the nodes."""
    n = len(xs)
    stiffness = np.zeros((2 * n, 2 * n))
    for i in range(n - 1):
        h = xs[i + 1] - xs[i]
        element = np.array(
            [
                [12, 6 * h, -12, 6 * h],
                [6 * h, 4 * h * h, -6 * h, 2 * h * h],
                [-12, -6 * h, 12, -6 * h],
                [6 * h, 2 * h * h, -6 * h, 4 * h * h],
            ]
        )
        stiffness[2 * i : 2 * i + 4, 2 * i : 2 * i + 4] += ei / h**3 * element
    force = np.zeros(2 * n)
    force[2 * (n - 1)] = load
    free = [d for d in range(2 * n) if d % 2 or not held[d // 2]]
    solution = np.zeros(2 * n)
    solution[free] = np.linalg.solve(stiffness[np.ix_(free, free)], force[free])
    return solution[0::2]


def test_a_beam_rooted_on_a_surface_support_deflects_as_on_a_support_at_each_node_under_it(shells, analyse):
    """The surface support holds the beam's nodes under it from moving, and leaves them free to turn: the beam
    deflects as an Euler beam with a support at each of those nodes, to a millionth."""
    analysis = analyse(shells.rooted_beam(), "rooted_beam", 0.25)
    p, c, side, e = shells.ROOTED_LOAD, shells.ROOTED_C, shells.FRAME_SIDE, shells.CONCRETE["E"]
    assert_balanced(analysis, [(0.0, 0.0, -p)])
    # One node at each place along the beam: the connections' nodes there are tied to the beam's.
    xs, nodes = np.unique(np.round(analysis.points[:, 0], 9), return_index=True)
    assert len(xs) > 8 and np.sum(xs <= c + 1e-9) >= 3
    expected = _euler_beam_deflections(xs, xs <= c + 1e-9, e * side**4 / 12, -p)
    assert analysis.displacements[0][nodes, 2] == pytest.approx(expected, rel=1e-6, abs=1e-9 * abs(expected[-1]))
    analysis.project.write_results_to_ifc(analysis.mesh, "LoadCase", ["Reactions"])
    (reaction,) = analysis.project.file.by_type("IfcStructuralSurfaceReaction")
    assert len(reaction.AppliedLoad.Values) == np.sum(xs <= c + 1e-9)


def test_supports_on_nodes_a_surface_support_holds_change_nothing(shells, analyse):
    """A slab cantilevers from two surface supports side by side, which share the nodes of their common edge. A
    curve support along its edge, one across the border of the two and a post under it hold nodes that the
    surface supports hold too: each node's rows are written once, and the slab deflects as without them, on the
    same mesh. A column tied to the slab inside the second support, pinned at its foot, takes its share in both."""
    held = analyse(shells.grounded_slab(held=True), "grounded_held", 0.25)
    plain = analyse(shells.grounded_slab(held=False), "grounded_plain", 0.25)
    x, y, q = shells.GROUND_X, shells.GROUND_Y, shells.GROUND_PRESSURE
    for analysis in (held, plain):
        assert_balanced(analysis, [(0.0, 0.0, -q * x * y)])
    assert len(held.points) == len(plain.points)
    assert held.displacements[0][:, :3] == pytest.approx(
        plain.displacements[0][:, :3], abs=1e-9 * abs(plain.largest(0, 2))
    )
    assert plain.largest(0, 2) < 0.0
    plain.project.write_results_to_ifc(plain.mesh, "LoadCase", ["Reactions"])
    assert_reactions_written(plain, "IfcStructuralSurfaceReaction", "IfcStructuralPointReaction")


def assert_reactions_written(analysis, *entities):
    """The reactions in the IFC file, of the entities given, are those of read_results, one value per support
    point, none twice, written to nine significant digits."""
    ifc_file = analysis.project.file
    written = [reaction for entity in entities for reaction in ifc_file.by_type(entity)]
    assert all(ifc_file.by_type(entity) for entity in entities)
    values = []
    for reaction in written:
        load = reaction.AppliedLoad
        values += list(load.Values) if load.is_a("IfcStructuralLoadConfiguration") else [load]
    rows = [row for row in analysis.rows if row["result"] == "Reactions"]
    assert len(values) == len(rows)
    total = np.sum([[v.ForceX, v.ForceY, v.ForceZ] for v in values], axis=0)
    expected = np.sum([[row["FX"], row["FY"], row["FZ"]] for row in rows], axis=0)
    scale = np.sum(np.abs([[row["FX"], row["FY"], row["FZ"]] for row in rows]))
    assert total == pytest.approx(expected, rel=0, abs=1e-9 * scale)


def test_a_frame_hinged_at_its_knee_runs_and_shares_the_load(shells, analyse):
    """The column is rigid to the knee and the beam pinned to it. A horizontal load P at the knee is shared by the
    column bending and the beam in tension: P / (3 E I / H^3 + E A / L). Two load cases, P and 2P."""
    analysis = analyse(shells.hinged_frame(cases=("LC1", "LC2")), "hinged", 0.5)
    p, l, h, side, e = (
        shells.HINGE_LOAD,
        shells.HINGE_SPAN,
        shells.HINGE_HEIGHT,
        shells.HINGE_SIDE,
        shells.CONCRETE["E"],
    )
    assert_balanced(analysis, [(p, 0.0, 0.0), (2 * p, 0.0, 0.0)])
    i, area = side**4 / 12, side**2
    # Read through Ifc2CA.read_results: the knee moves about 0.011 mm, which a rounding to 0.1 mm would lose.
    for case, load in zip(("LC1", "LC2"), (p, 2 * p)):
        (knee,) = [
            row
            for row in analysis.rows
            if row["result"] == "Displacements" and row["case"] == case and row["item"] == "Column"
            if math.dist((row["x"], row["y"], row["z"]), (0.0, 0.0, h)) < 1e-9
        ]
        expected = load / (3 * e * i / h**3 + e * area / l)
        assert expected < 1e-4
        assert knee["DX"] == pytest.approx(expected, rel=1e-6)


def test_a_frame_pinned_at_its_knee_by_both_members_runs_as_with_the_column_rigid(shells, analyse, caplog):
    """Both members release the knee's rotations, which nothing then reaches: ifc2ca restrains them, with a warning,
    and the frame carries the load as the one above, P / (3 E I / H^3 + E A / L)."""
    analysis = analyse(shells.hinged_frame(column="pinned"), "pinned", 0.5)
    p, l, h, side, e = (
        shells.HINGE_LOAD,
        shells.HINGE_SPAN,
        shells.HINGE_HEIGHT,
        shells.HINGE_SIDE,
        shells.CONCRETE["E"],
    )
    assert "'Knee': rotations about x, y, z" in caplog.text
    assert_balanced(analysis, [(p, 0.0, 0.0)])
    i, area = side**4 / 12, side**2
    (knee,) = [
        row
        for row in analysis.rows
        if row["result"] == "Displacements" and row["item"] == "Column"
        if math.dist((row["x"], row["y"], row["z"]), (0.0, 0.0, h)) < 1e-9
    ]
    assert knee["DX"] == pytest.approx(p / (3 * e * i / h**3 + e * area / l), rel=1e-6)


def test_inclined_cantilevers_carry_a_load_by_projected_length_on_their_horizontal_length(shells, analyse):
    """A vertical load W per horizontal length on a member of length L rising at an angle a: W L cos(a), at 30, 45
    and 60 degrees."""
    analysis = analyse(shells.inclined_cantilevers(), "inclined", 0.5)
    w, length = shells.INCLINE_LOAD, shells.INCLINE_LENGTH
    total = sum(-w * length * math.cos(math.radians(angle)) for angle in shells.INCLINE_ANGLES)
    assert_balanced(analysis, [(0.0, 0.0, total)])


def test_a_tilted_panel_carries_a_pressure_by_projected_area_on_its_plan_area(shells, analyse):
    """A vertical pressure q per plan area on a panel of area A rising at an angle a: q A cos(a)."""
    analysis = analyse(shells.tilted_panel(), "tilted", 0.5)
    area = shells.TILT_WIDTH * shells.TILT_DEPTH
    assert_balanced(analysis, [(0.0, 0.0, -shells.TILT_PRESSURE * area * math.cos(math.radians(shells.TILT_ANGLE)))])


def test_a_box_with_a_rigid_panel_at_sprung_joints_on_sprung_supports_balances(shells, analyse):
    """One panel rigid to each joint, the other on the joint's springs, the base on springs: the reactions, read
    support point by support point, balance the loads, through the springs to the ground."""
    joint, support = shells.BOX_VARIANTS["js"]
    analysis = analyse(shells.box(joint, support, first="none"), "box_js_rigid", 0.5)
    assert_balanced(analysis, _box_loads(shells))


@pytest.mark.parametrize(
    "name, mesh_size",
    [("wall_on_springs", 0.5), ("eccentric_hinged_frame", 0.5), ("l_panels_weight", 0.25), ("sprung_box", 0.5)],
)
def test_a_model_restated_in_mm_and_kn_gives_the_same_results(shells, analyse, name, mesh_size):
    """The model restated in mm, kN and the units made of them (shells.restated), meshed at the same size given in
    mm, gives the same mesh and displacements, which Code_Aster computes in SI, and the same results read back,
    in the file's units: line springs, point springs and joint springs, an eccentricity, a hinge, self-weight, and
    point, line and planar loads."""
    joint, support = shells.BOX_VARIANTS["js"]
    original = {
        "wall_on_springs": shells.wall_on_springs,
        "eccentric_hinged_frame": lambda: shells.hinged_frame(beam_offset=0.3),
        "l_panels_weight": lambda: shells.l_panels(self_weight=True),
        "sprung_box": lambda: shells.box(joint, support, first="none"),
    }[name]()
    si = analyse(original, name, mesh_size)
    mm = analyse(shells.restated(original), name + "_mm", mesh_size * 1000)
    assert mm.points == pytest.approx(si.points, abs=1e-12)
    for a, b in zip(mm.displacements, si.displacements):
        assert a == pytest.approx(b, rel=1e-6, abs=1e-6 * np.abs(b).max())
    assert len(mm.rows) == len(si.rows)
    units = mm.project.units
    columns = {column for row in si.rows for column, value in row.items() if isinstance(value, float)}
    size = {column: max(abs(row.get(column) or 0.0) for row in si.rows) for column in columns}
    for row_mm, row_si in zip(mm.rows, si.rows):
        assert {k: v for k, v in row_mm.items() if not isinstance(v, float)} == {
            k: v for k, v in row_si.items() if not isinstance(v, float)
        }
        for column in columns & set(row_si):
            scale = units.scale(kind) if (kind := column_unit(column)) else 1.0
            assert row_mm[column] * scale == pytest.approx(row_si[column], abs=1e-6 * size[column] + 1e-12), column


@pytest.mark.parametrize("name", ["wall", "box", "plate"])
def test_one_command_file_runs_on_every_mesh_of_its_model(shells, tmp_path, name):
    """The model's command file, written once, runs on two meshes of it in one folder, each with its results: the
    springs along a line take the length of each mesh's nodes, the ties of a box's joints meshed as one segment
    between corners are left out, and a plate's points are given in its plane."""
    ifc_file, sizes = {
        "wall": (shells.wall_on_springs(), (0.5, 0.4)),
        "box": (shells.box(*shells.BOX_VARIANTS["ff"]), (0.5, 7.0)),
        "plate": (shells.plate(cross="through"), (0.25, 0.6)),
    }[name]
    project = _project(ifc_file, tmp_path, name)
    model = project.get_models()[0]
    first = _analysis(project, model, sizes[0])
    text = first.comm.read_text()
    second = _analysis(project, model, sizes[1])
    assert second.mesh["name"] != first.mesh["name"]
    assert second.comm == first.comm and second.comm.read_text() == text
    if name == "wall":
        q, h = shells.WALL_LOAD, shells.WALL_H
        for analysis in (first, second):
            assert_balanced(analysis, [(0.0, 0.0, -q * shells.WALL_L * h)])
            base = analysis.nodes(analysis.group("Wall", "Base"))
            assert analysis.displacements[0][base, 2] == pytest.approx(-q * h / shells.WALL_KZ, rel=1e-3)
    if name == "box":
        for analysis in (first, second):
            assert_balanced(analysis, _box_loads(shells))
        assert (first.largest(0, 2), first.largest(1, 1)) == pytest.approx(BOX_REFERENCES["ff"], rel=1e-6)
    if name == "plate":
        a, q = shells.PLATE_A, shells.PLATE_PRESSURE
        for analysis in (first, second):
            assert_balanced(analysis, [(0.0, 0.0, -q * a * a)])
            cross = sum(fz for item, fz in _reactions_fz(analysis).items() if item.startswith("Cross"))
            assert cross > 0.1 * q * a * a
