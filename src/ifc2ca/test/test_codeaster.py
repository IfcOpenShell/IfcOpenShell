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

These tests need Salome and a Docker image with Code_Aster, and are skipped without them:
    IFC2CA_SALOME     the Salome launcher, for example C:/SALOME-9.13.0/salome
    IFC2CA_IMAGE      a Docker image with Code_Aster, for example simvia/code_aster:17.4.22
    IFC2CA_LAUNCHER   the launcher in the image, run_aster (the default) or as_run
Select them with -m codeaster, or leave them out with -m "not codeaster". Each takes from a few seconds to a
minute.

Each analysis checks that Code_Aster runs and that the reactions balance the applied loads: the reactions are
summed over the member nodes tied to the supports, by a few lines the test adds after the analysis in the
command file ifc2ca writes. The references are named with each test. The box's values were measured with
Salome 9.13.0 and Code_Aster 17.3.2 on the same meshes; Code_Aster 17.4.22 gives them to within 1e-8. Another
Salome may mesh differently and move them.
"""

import json
import math
import os
from pathlib import Path

import meshlane
import numpy as np
import pytest

from ifc2ca import Ifc2CA, ca2ifc
from ifc2ca.scriptCodeAster import CommandFileConstructor

SALOME = os.environ.get("IFC2CA_SALOME")
IMAGE = os.environ.get("IFC2CA_IMAGE")
LAUNCHER = os.environ.get("IFC2CA_LAUNCHER", "run_aster")

pytestmark = [
    pytest.mark.codeaster,
    pytest.mark.skipif(not (SALOME and IMAGE), reason="needs Salome (IFC2CA_SALOME) and Code_Aster (IFC2CA_IMAGE)"),
]

REACTIONS = """
{result} = CALC_CHAMP(reuse={result}, RESULTAT={result}, FORCE='REAC_NODA')
for test_instant in {instants}:
    test_table = POST_RELEVE_T(ACTION=_F(OPERATION='EXTRACTION', INTITULE='R', RESULTAT={result},
        NOM_CHAM='REAC_NODA', INST=test_instant, GROUP_NO='TEST_SUPPORTS', RESULTANTE=('DX', 'DY', 'DZ')))
    test_values = test_table.EXTR_TABLE().values()
    print('IFC2CA_TEST_REACTION', test_instant, test_values['DX'][0], test_values['DY'][0], test_values['DZ'][0])
    DETRUIRE(NOM=test_table)
"""


class Analysis:
    def __init__(self, data, rmed_path, mess_path):
        self.data = data
        result = meshlane.read(rmed_path, "med")
        self.points = result.points
        self.point_sets = result.point_sets
        keys = ca2ifc.field_labels(result, "MODEL_DISP", len(data["load_cases"]))
        self.displacements = [np.asarray(result.point_data[k]) for k in keys]
        self.reactions = [
            np.array([float(v) for v in line.split()[2:5]])
            for line in Path(mess_path).read_text(errors="replace").splitlines()
            if line.startswith("IFC2CA_TEST_REACTION")
        ]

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


def _support_groups(data):
    """The groups of member nodes tied to connections that carry a condition of their own."""
    return sorted(
        rel["groupName1"]
        for conn in data["connections"]
        if conn["appliedCondition"]
        for rel in conn["related_members"]
        if not rel["eccentricity"]
    )


@pytest.fixture
def analyse(monkeypatch, tmp_path):
    original = CommandFileConstructor.create_comm

    def create_comm(self, path, cases, mesh_path=None, check_connections=True):
        original(self, path, cases, mesh_path=mesh_path, check_connections=check_connections)
        groups = _support_groups(self.data)
        union = f"UNION = {tuple(groups)}" if len(groups) > 1 else f"GROUP_NO = {tuple(groups)}"
        text = Path(path).read_text()
        read = 'mesh = LIRE_MAILLAGE(FORMAT="MED", UNITE=20)\n'
        assert text.count(read) == 1 and text.count("FIN()") == 1
        text = text.replace(
            read,
            read + f"mesh = DEFI_GROUP(reuse=mesh, MAILLAGE=mesh, CREA_GROUP_NO=_F(NOM='TEST_SUPPORTS', {union}))\n",
        )
        instants = tuple(float(i) for i in range(1, len(self.data["load_cases"]) + 1))
        text = text.replace("FIN()", REACTIONS.format(result="res_Bld_LC", instants=instants) + "FIN()")
        Path(path).write_text(text)

    monkeypatch.setattr(CommandFileConstructor, "create_comm", create_comm)

    def run(ifc_file, name, mesh_size):
        path = tmp_path / f"{name}.ifc"
        ifc_file.write(str(path))
        project = Ifc2CA(path)
        project.set_salome_path(SALOME)
        model = project.get_models()[0]
        project.create_mesh(model, {"mesh_size": mesh_size})
        meshes = project.get_meshes(model)
        assert len(meshes) == 1, "Salome wrote no mesh"
        mesh = meshes[0]
        paths = project.run_code_aster(mesh, "LoadCase", with_docker=True, docker_image=IMAGE, launcher=LAUNCHER)
        data = json.loads((project.folder_path / f"Model_{model.id()}.json").read_text())
        constructor = CommandFileConstructor(data)
        constructor.prepare()
        analysis = Analysis(
            constructor.data,
            project.folder_path / f"{mesh['name']}_LC.rmed",
            Path(paths["export_path"]).with_suffix(".mess"),
        )
        analysis.project, analysis.mesh = project, mesh
        assert len(analysis.reactions) == len(data["load_cases"])
        return analysis

    return run


def assert_balanced(analysis, applied):
    """The reactions are opposite to the applied loads, case by case, to a millionth of the load."""
    for reaction, load in zip(analysis.reactions, applied):
        assert reaction == pytest.approx(-np.array(load, dtype=float), abs=1e-6 * np.linalg.norm(load))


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


def test_a_simply_supported_plate_deflects_as_navier(shells, analyse):
    analysis = analyse(shells.plate(), "plate", 0.25)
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
    rows = analysis.project.write_results_to_ifc(analysis.mesh, "LoadCase", ["Displacements"])
    assert rows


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
    knee = np.argmin(np.linalg.norm(analysis.points - (0.0, 0.0, h), axis=1))
    for case, load in enumerate((p, 2 * p)):
        expected = load / (3 * e * i / h**3 + e * area / l)
        assert analysis.displacements[case][knee, 0] == pytest.approx(expected, rel=1e-6)
