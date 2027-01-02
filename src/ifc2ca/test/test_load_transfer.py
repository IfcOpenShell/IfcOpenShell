# Ifc2CA - IFC Code_Aster utility
# Copyright (C) 2027 Ioannis P. Christovasilis <ipc@aethereng.com>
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

"""The loads of load-transfer panels, from the IFC file to the nodes of the connections they bear on, and the loads the
file states along curve connections, which the nodes take in the same way."""

import logging

import meshlane
import numpy as np
import pytest
from fake_mesh import FakeMesh

from ifc2ca import Ifc2CA, internal_forces, results
from ifc2ca.connectivity import FreeConnectionsError, relation_gaps
from ifc2ca.errors import Ifc2CAError
from ifc2ca.geometry import polygon_plane
from ifc2ca.runtime import group_nodes, line_load_occurrences
from ifc2ca.scriptCodeAster import CommandFileConstructor

CORNERS = [(0, 0, 0), (4, 0, 0), (4, 2, 0), (0, 2, 0)]
LOAD = 1.0e3


def _data(ifc_file):
    project = Ifc2CA(ifc_file=ifc_file)
    return project.parse_model(project.get_models()[0])


def _named(data):
    return {item["Name"]: item for item in data["members"] + data["panels"] + data["connections"]}


def _panel(shells, **options):
    """A builder with a panel 4 by 2, and a beam along its side S, under LOAD once loaded."""
    b = shells.Builder("Panel")
    profile = b.f.create_entity("IfcRectangleProfileDef", ProfileType="AREA", ProfileName="Square", XDim=0.2, YDim=0.2)
    b.profile = profile
    panel = b.transfer_panel("Panel", CORNERS, (0, 0, 1), (1, 0, 0), **options)
    beam = b.beam("Beam", CORNERS[0], CORNERS[1], (0, 0, 1), profile)
    return b, panel, beam


def _loaded(b, panel):
    b.load_case("LC1", [(panel, "planar", (0.0, 0.0, -LOAD))])
    return b.finish()


def _taken(conn):
    """The force along z a connection takes of the loads passed on to it in the first load case, and its moment along
    the connection from its start."""
    force = moment = 0.0
    for load in conn.get("line_loads", []):
        intensity = load["loads"].get("FZ", [0.0])[0]
        for start, end, *values in load["stretches"]:
            parts = np.array(values) * np.array([1, 4, 1]) * (end - start) / 6 * intensity
            force += parts.sum()
            moment += parts @ [start, (start + end) / 2, end]
        for place, value in load["points"]:
            force, moment = force + value * intensity, moment + value * intensity * place
    return force, moment


def test_a_panel_is_no_member_and_its_load_is_on_the_edges_that_bear(shells):
    """The edges with a beam take the load; an edge joined to the panel alone is none of the analysis."""
    data = _data(shells.deck("SN"))
    assert [member["Name"] for member in data["members"]] == ["Beam S", "Beam N"]
    assert [panel["Name"] for panel in data["panels"]] == ["Deck"]
    assert [c["Name"] for c in data["connections"] if c["geometry_type"] == "Edge"] == ["Edge S", "Edge N"]
    half = shells.DECK_LOAD * shells.DECK_X * shells.DECK_Y / 2
    for name in ("Edge S", "Edge N"):
        (load,) = _named(data)[name]["line_loads"]
        assert load["from"] == data["panels"][0]["ref_id"]
        assert load["loads"]["FZ"] == pytest.approx([-shells.DECK_LOAD, shells.DECK_UPLIFT])
        assert load["stretches"] == [pytest.approx([0.0, shells.DECK_X, *[shells.DECK_Y / 2] * 3])]
        assert _taken(_named(data)[name]) == pytest.approx((-half, -half * shells.DECK_X / 2))


def test_an_edge_held_to_the_ground_bears_without_a_member(shells):
    """The loads on connections joined to the panel alone, at a point and along a line, go to the line support and to
    the beam opposite by the lever rule, and those connections are none of the analysis."""
    data = _data(shells.spanning_panel())
    named = _named(data)
    assert "Post" not in named and "Partition" not in named
    point, x = shells.SPAN_POINT, shells.SPAN_X
    for name, share in (("Ground", 2 / 3), ("Bearing", 1 / 3)):
        assert _taken(named[name]) == pytest.approx((-share * point, -share * point * x / 4))
        line = [load for load in named[name]["line_loads"] if load["loads"]["FZ"][1]]
        total = sum(value * load["loads"]["FZ"][1] for load in line for _, value in load["points"])
        assert total == pytest.approx(-shells.SPAN_LINE * shells.SPAN_Y / 2)


def test_an_edge_held_by_nothing_does_not_bear(shells):
    """A condition that leaves every direction free holds nothing."""
    b, panel, beam = _panel(shells)
    b.curve_connection("S", *CORNERS[:2], (0, 0, 1), "none", [(panel, "none"), (beam, "none")])
    b.curve_connection("N", *CORNERS[2:], (0, 0, 1), "dof:f,f,f,f,f,f", [(panel, "none")])
    named = _named(_data(_loaded(b, panel)))
    assert "N" not in named
    assert _taken(named["S"])[0] == pytest.approx(-LOAD * 8)


def test_a_loaded_panel_without_a_bearing_edge_is_refused_by_name(shells):
    b, panel, _ = _panel(shells)
    b.curve_connection("S", *CORNERS[:2], (0, 0, 1), "none", [(panel, "none")])
    with pytest.raises(Ifc2CAError, match="'Panel': it is a LOAD_TRANSFER member with a load and no edge"):
        _data(_loaded(b, panel))


def test_a_panel_without_a_load_needs_no_bearing_edge(shells):
    b, _, _ = _panel(shells)
    b.load_case("LC1", [])
    assert len(_data(b.finish())["panels"]) == 1


def test_a_panel_weighs_by_its_material_and_thickness(shells):
    weights = []
    for options in ({"thickness": 0.05}, {}):
        b, panel, beam = _panel(shells, **options)
        b.curve_connection("S", *CORNERS[:2], (0, 0, 1), "none", [(panel, "none"), (beam, "none")])
        b.load_case("G", [], self_weight=(0.0, 0.0, -1.0))
        data = _data(b.finish())
        weights.append(_taken(_named(data)["S"])[0])
        beam_weight = shells.CONCRETE["rho"] * 9.81 * 0.2 * 0.2 * 4
        assert data["load_cases"][0]["ifc_totals"][2] == pytest.approx(weights[-1] - beam_weight)
    assert weights == pytest.approx([-shells.CONCRETE["rho"] * 9.81 * 0.05 * 8, 0.0])


def test_the_moment_a_panel_loses_is_named_and_kept_for_the_load_check(shells, caplog):
    """On two sides that meet, each part of the load goes to its nearest side alone. Moved there, the loads nearest to
    side S lose their moment about x, and those nearest to side E theirs about y."""
    x, y, load = shells.DECK_X, shells.DECK_Y, shells.DECK_LOAD
    with caplog.at_level(logging.WARNING):
        data = _data(shells.deck("SE"))
    lost = load * np.array([-(x * y**2 / 2 - y**3 / 3), -(y**3) / 6, 0.0])
    assert data["load_cases"][0]["lost_moment"] == pytest.approx(lost)
    factor = shells.DECK_FACTORS[0] - shells.DECK_FACTORS[1] * shells.DECK_UPLIFT / load
    assert data["load_combinations"][0]["lost_moment"] == pytest.approx(lost * factor)
    (warning,) = [r.getMessage() for r in caplog.records if "LOAD_TRANSFER" in r.getMessage()]
    assert f"'Deck': {np.linalg.norm(lost):.6g} N.m in LC1" in warning


def test_a_panel_that_keeps_its_moment_is_not_named(shells, caplog):
    with caplog.at_level(logging.WARNING):
        data = _data(shells.deck("SENW"))
    assert not caplog.records
    assert data["load_cases"][0]["lost_moment"] == pytest.approx([0.0, 0.0, 0.0], abs=1e-3)


def test_connections_on_one_line_share_it_where_they_overlap(shells):
    """A beam under the whole of side S, and another, on a connection of its own drawn the other way, under its second
    half: they share that half equally, and the first has the other half alone."""
    b, panel, beam = _panel(shells)
    other = b.beam("Other", (2, 0, 0), (4, 0, 0), (0, 0, 1), b.profile)
    b.curve_connection("Whole", *CORNERS[:2], (0, 0, 1), "none", [(panel, "none"), (beam, "none")])
    b.curve_connection("Half", (4, 0, 0), (2, 0, 0), (0, 0, 1), "none", [(panel, "none"), (other, "none")])
    named = _named(_data(_loaded(b, panel)))
    line = LOAD * 2
    assert _taken(named["Whole"]) == pytest.approx((-line * 3, -line * (2 * 1 + 1 * 3)))
    assert _taken(named["Half"]) == pytest.approx((-line, -line))


def test_the_way_a_connection_is_drawn_changes_nothing(shells):
    """On side S of a panel on S and E, the width falls towards E: from the other end it rises."""
    found = []
    for ends in (CORNERS[:2], CORNERS[1::-1]):
        b, panel, beam = _panel(shells)
        east = b.beam("East", CORNERS[1], CORNERS[2], (0, 0, 1), b.profile)
        b.curve_connection("S", *ends, (0, 0, 1), "none", [(panel, "none"), (beam, "none")])
        b.curve_connection("E", *CORNERS[1:3], (0, 0, 1), "none", [(panel, "none"), (east, "none")])
        found.append(_taken(_named(_data(_loaded(b, panel)))["S"]))
    (force, moment), (turned_force, turned_moment) = found
    assert turned_force == pytest.approx(force)
    assert turned_moment == pytest.approx(4 * force - moment)


def test_two_panels_on_one_beam_both_load_it(shells):
    b, panel, beam = _panel(shells)
    south = [(0, -2, 0), (4, -2, 0), (4, 0, 0), (0, 0, 0)]
    other = b.transfer_panel("Other", south, (0, 0, 1), (1, 0, 0))
    b.curve_connection("S", *CORNERS[:2], (0, 0, 1), "none", [(panel, "none"), (other, "none"), (beam, "none")])
    b.load_case("LC1", [(panel, "planar", (0.0, 0.0, -LOAD)), (other, "planar", (0.0, 0.0, -2 * LOAD))])
    connection = _named(_data(b.finish()))["S"]
    assert _taken(connection)[0] == pytest.approx(-LOAD * 8 * 3)
    # Each hangs from the beam on its own side: the second's moment about the beam is twice the first's, the other way.
    moments = [
        load["stretches"][0][2] * load["loads"]["MX"][0] for load in connection["line_loads"] if "MX" in load["loads"]
    ]
    assert sum(moments) == pytest.approx(LOAD * 2)


def test_a_load_a_panel_cannot_pass_on_is_refused(shells):
    """A moment on a connection joined to the panel alone, which the rule has no share for, and a load off the panel."""
    for p, force, words in (((2, 1, 0), None, "no moment"), ((5, 1, 0), (0.0, 0.0, -LOAD), "lies on none")):
        b, panel, beam = _panel(shells)
        b.curve_connection("S", *CORNERS[:2], (0, 0, 1), "none", [(panel, "none"), (beam, "none")])
        post = b.point_connection("Post", p, "none", [(panel, "none")])
        b.load_case("LC1", [(post, "point", force or (0.0, 0.0, 0.0))])
        if force is None:
            (load,) = b.f.by_type("IfcStructuralLoadSingleForce")
            load.MomentX = LOAD
        with pytest.raises(Ifc2CAError, match=f"'Post': .*{words}"):
            _data(b.finish())


def test_an_eccentric_bearing_edge_is_refused(shells):
    """Its line is not on the panel, and the offset would be lost without a word."""
    b, panel, beam = _panel(shells)
    low = [(0, 0, -0.3), (4, 0, -0.3)]
    b.curve_connection("S", *low, (0, 0, 1), "none", [(panel, "none"), (beam, "none")])
    relation = next(r for r in b.f.by_type("IfcRelConnectsStructuralMember") if r.RelatingStructuralMember == panel)
    b.f.create_entity(
        "IfcRelConnectsWithEccentricity",
        GlobalId=b.guid(),
        RelatingStructuralMember=panel,
        RelatedStructuralConnection=relation.RelatedStructuralConnection,
        ConnectionConstraint=b.f.create_entity(
            "IfcConnectionPointEccentricity", b.point((0, 0, 0)), EccentricityInZ=0.3
        ),
    )
    b.f.remove(relation)
    with pytest.raises(Ifc2CAError, match="'Panel': .*'S' is related to it with an eccentricity"):
        _data(_loaded(b, panel))


def test_a_bearing_edge_drawn_off_the_panel_is_named_with_the_gaps(shells):
    b, panel, beam = _panel(shells)
    b.curve_connection("S", *CORNERS[:2], (0, 0, 1), "none", [(panel, "none"), (beam, "none")])
    north = b.beam("North", (4, 2.1, 0), (0, 2.1, 0), (0, 0, 1), b.profile)
    b.curve_connection("N", (4, 2.1, 0), (0, 2.1, 0), (0, 0, 1), "none", [(panel, "none"), (north, "none")])
    (gap,) = relation_gaps(_data(_loaded(b, panel)))
    assert (gap["member_name"], gap["connection_name"]) == ("Panel", "N")
    assert gap["distance"] == pytest.approx(0.1)


GABLE = [(7.104, 24.038, 17.465), (12.257, 27.112, 17.465), (12.257, 27.112, 20.465), (9.681, 25.575, 22.465)]
GABLE += [(7.104, 24.038, 20.465)]


def test_edges_drawn_to_a_millimetre_all_bear(shells):
    """An upright gable, turned in plan, with the coordinates of its file rounded to a millimetre, which puts some of its
    edges out of its plane by as much: every one of them takes its share, of 24 m2."""
    b = shells.Builder("Gable")
    profile = b.f.create_entity("IfcRectangleProfileDef", ProfileType="AREA", ProfileName="P", XDim=0.2, YDim=0.2)
    normal = polygon_plane([np.array(GABLE)])[0]
    panel = b.transfer_panel("Gable", GABLE, normal, np.subtract(GABLE[1], GABLE[0]))
    for k, (start, end) in enumerate(zip(GABLE, GABLE[1:] + GABLE[:1])):
        beam = b.beam(f"Beam {k}", start, end, normal, profile)
        b.curve_connection(f"Edge {k}", start, end, normal, "none", [(panel, "none"), (beam, "none")])
    b.load_case("LC1", [(panel, "planar", (0.0, 0.0, -1.0))])
    data = _data(b.finish())
    areas = [-_taken(_named(data)[f"Edge {k}"])[0] for k in range(5)]
    assert areas == pytest.approx([8.43, 2.93, 4.85, 4.85, 2.93], abs=0.01)
    assert not relation_gaps(data)


def test_a_connection_that_joins_a_panel_and_does_not_lie_along_it_is_refused(shells):
    """It meets the panel at a corner and leaves it: its share would go to the other edges without a word."""
    b, panel, beam = _panel(shells)
    b.curve_connection("S", *CORNERS[:2], (0, 0, 1), "none", [(panel, "none"), (beam, "none")])
    up = ((4, 2, 0), (0, 2, 0.5))
    north = b.beam("North", *up, (0, 0, 1), b.profile)
    b.curve_connection("N", *up, (0, 0, 1), "none", [(panel, "none"), (north, "none")])
    with pytest.raises(Ifc2CAError, match="'Panel': .*'N' joins it to a member or to the ground, and does not lie"):
        _data(_loaded(b, panel))


def test_a_panels_plane_is_found_far_from_the_origin():
    """Map coordinates: a roof at 30 degrees, five million metres out."""
    roof = np.array([[0, 0, 0], [4, 0, 0], [4, 1.5 * np.sqrt(3), 1.5], [0, 1.5 * np.sqrt(3), 1.5]])
    normal, _ = polygon_plane([roof + [5e5, 4.6e6, 100.0]])
    assert normal == pytest.approx([0.0, -0.5, np.sqrt(3) / 2], abs=1e-8)


def test_a_connection_away_from_the_bearing_edges_is_named(shells, caplog):
    """A deck on a beam and on a column at a corner: the column takes nothing, as the convention says, and a warning. A
    column at the end of the beam, where the edge bears, is not named."""
    b, panel, beam = _panel(shells)
    b.curve_connection("S", *CORNERS[:2], (0, 0, 1), "none", [(panel, "none"), (beam, "none")])
    for name, p in (("Apart", (4, 2, 0)), ("At the beam", (4, 0, 0))):
        column = b.beam(f"Column {name}", (p[0], p[1], -3), p, (1, 0, 0), b.profile)
        b.point_connection(name, p, "none", [(panel, "none"), (column, "none")])
    with caplog.at_level(logging.WARNING):
        _data(_loaded(b, panel))
    (warning,) = [r.getMessage() for r in caplog.records if "take nothing" in r.getMessage()]
    assert warning.startswith("1 point or surface connection(s)") and "'Apart'" in warning


def test_a_balcony_bears_on_a_support_that_turns_about_the_other_axes(shells):
    """Its support holds the turn about its own line alone, which is what the load asks of it, whichever way the panel's
    first side runs."""
    b = shells.Builder("Balcony")
    corners = [(0, 1, 0), (1, 0, 0), (4, 0, 0), (4, 2, 0), (0, 2, 0)]
    panel = b.transfer_panel("Panel", corners, (0, 0, 1), (1, 0, 0))
    b.curve_connection("N", (4, 2, 0), (0, 2, 0), (0, 0, 1), "dof:t,t,t,t,f,f", [(panel, "none")])
    data = _data(_loaded(b, panel))
    assert [list(load["loads"]) for load in _named(data)["N"]["line_loads"]] == [["FZ"], ["MX"]]
    CommandFileConstructor(data).prepare()


def test_a_panels_load_along_a_direction_nothing_holds_is_refused(shells):
    """A line support that holds the plan directions alone, under a panel's vertical load."""
    b, panel, _ = _panel(shells)
    b.curve_connection("S", *CORNERS[:2], (0, 0, 1), "dof:t,t,f,f,f,f", [(panel, "none")])
    data = _data(_loaded(b, panel))
    with pytest.raises(FreeConnectionsError, match="'S': translation along z, loaded in LC1"):
        CommandFileConstructor(data).prepare()


def test_the_command_file_takes_each_cases_line_loads_by_its_factors(shells, tmp_path):
    """Each load case's line loads are a charge of their own, which its instant takes alone, and each combination by the
    case's factor. Without any other load, the charge of the other loads, which Code_Aster refuses empty, is left out."""
    path = tmp_path / "deck.comm"
    CommandFileConstructor(_data(shells.deck("SN"))).create_comm(path, ["LC", "COMB"])
    written = path.read_text()
    assert written.count("= AFFE_CHAR_MECA(") == 3 and "AFFE_CHAR_MECA_F" not in written
    factors = [line.split("FONC_MULT = ")[1] for line in written.splitlines() if "FONC_MULT" in line]
    assert factors == [
        "DEFI_FONCTION(NOM_PARA='INST', ABSCISSE=(1.0, 2.0), ORDONNEE=(1.0, 0.0))",
        "DEFI_FONCTION(NOM_PARA='INST', ABSCISSE=(1.0, 2.0), ORDONNEE=(0.0, 1.0))",
        f"DEFI_CONSTANTE(VALE={shells.DECK_FACTORS[0]})",
        f"DEFI_CONSTANTE(VALE={shells.DECK_FACTORS[1]})",
    ]


def test_a_load_stated_along_a_curve_connection_goes_to_its_nodes(shells):
    """Code_Aster has no element along a connection to load: its FORCE_POUTRE stopped there (CALCUL_38), or left the
    load out where the model has beams."""
    constructor = CommandFileConstructor(_data(shells.canopy()))
    constructor.prepare()
    (line,) = constructor._line_loads()
    stated = [load for load in line["loads"] if load["values"][1][1]]
    assert stated == [
        {
            "values": [(0.0,) * 6, (0.0, shells.CANOPY_PUSH, 0.0, 0.0, 0.0, 0.0), (0.0,) * 6],
            "stretches": [(0.0, shells.CANOPY_X, 1.0, 1.0, 1.0)],
            "points": [],
        }
    ]


def _line(loads, name="CC_1", start=(0.0, 0.0, 0.0), along=(1.0, 0.0, 0.0)):
    return {"line": name, "start": start, "along": along, "loads": loads}


def _node_forces(mesh, lines):
    """What the FORCE_NODALE occurrences of each case give each node, with the groups made on the mesh: a case's
    occurrences have no node in common, as Code_Aster would take the last one's alone."""
    nodes_of = group_nodes(mesh, {})
    cases, groups = line_load_occurrences(mesh.points, mesh.connectivity, mesh.cell_groups.get, nodes_of, lines)
    mesh.make_node_groups(groups)
    found = []
    for occurrences in cases:
        forces = np.zeros((len(mesh.points), 6))
        taken = [node for occurrence in occurrences for name in occurrence["GROUP_NO"] for node in mesh.groups[name]]
        assert len(taken) == len(set(taken))
        for occurrence in occurrences:
            for name in occurrence["GROUP_NO"]:
                for k, component in enumerate(("FX", "FY", "FZ", "MX", "MY", "MZ")):
                    forces[mesh.groups[name], k] += occurrence.get(component, 0.0)
        found.append(forces)
    return found, cases


def _line_mesh(places):
    """A line of segments along x through the places, listed out of order, each segment drawn either way."""
    count = len(places)
    connectivity = [(k, k + 1) if k % 2 else (k + 1, k) for k in range(count - 1)][::-1]
    points = [(x, 0.0, 0.0) for x in places]
    return FakeMesh(points, {"CC_1": list(range(count))[::-1]}, connectivity, {"CC_1": list(range(count - 1))})


def test_the_nodes_of_a_line_take_what_is_beside_them():
    """An even load: each node takes half of each segment it ends. Nodes with the same load share an occurrence."""
    mesh = _line_mesh([0.0, 0.5, 1.0, 1.5, 2.0])
    values = [(0.0, 0.0, -8.0, 1.0, 0.0, 0.0), (4.0, 0.0, 0.0, 0.0, 0.0, 0.0)]
    forces, cases = _node_forces(mesh, [_line([{"values": values, "stretches": [(0, 2, 1, 1, 1)], "points": []}])])
    assert forces[0][:, 2] == pytest.approx([-2, -4, -4, -4, -2])
    assert forces[0][:, 3] == pytest.approx([0.25, 0.5, 0.5, 0.5, 0.25])
    assert forces[1][:, 0] == pytest.approx([1, 2, 2, 2, 1])
    assert [len(occurrences) for occurrences in cases] == [2, 2]


@pytest.mark.parametrize("places", [[0.0, 2.0], [0.0, 0.3, 0.7, 1.9, 2.0], list(np.linspace(0, 2, 14))])
def test_the_nodes_keep_a_loads_force_and_moment_on_any_mesh(places):
    """A width that rises and falls inside the segments, a curved one over part of the line, and loads at points."""
    stretches = [(0.0, 0.8, 0.0, 0.5, 1.0), (0.8, 2.0, 1.0, 0.3, 0.0)]
    loads = [
        {"values": [(0.0, 0.0, 3.0, 0.0, 0.0, 0.0)], "stretches": stretches, "points": [(0.45, 2.0), (2.0, 1.0)]},
        {"values": [(0.0, 5.0, 0.0, 0.0, 0.0, 0.0)], "stretches": [(0.35, 1.1, 2.0, 2.0, 2.0)], "points": []},
    ]
    ((forces,), _) = _node_forces(_line_mesh(places), [_line(loads)])
    simpson = [
        ((b - a) / 6 * w, x) for a, b, *v in stretches for x, w in zip((a, (a + b) / 2, b), (v[0], 4 * v[1], v[2]))
    ]
    along_z = [*simpson, (2.0, 0.45), (1.0, 2.0)]
    assert forces[:, 2].sum() == pytest.approx(3 * sum(w for w, _ in along_z))
    assert forces[:, 2] @ places == pytest.approx(3 * sum(w * x for w, x in along_z))
    assert forces[:, 1].sum() == pytest.approx(5 * 2 * 0.75)
    assert forces[:, 1] @ places == pytest.approx(5 * 2 * 0.75 * (0.35 + 1.1) / 2)


def test_a_node_two_lines_share_takes_the_loads_of_both():
    points = [(0, 0, 0), (1, 0, 0), (1, 1, 0)]
    mesh = FakeMesh(points, {"CC_1": [0, 1], "CC_2": [1, 2]}, [(0, 1), (1, 2)], {"CC_1": [0], "CC_2": [1]})
    load = {"values": [(0.0, 0.0, -2.0, 0.0, 0.0, 0.0)], "stretches": [(0.0, 1.0, 1.0, 1.0, 1.0)], "points": []}
    lines = [_line([load]), _line([load], "CC_2", (1.0, 0.0, 0.0), (0.0, 1.0, 0.0))]
    ((forces,), _) = _node_forces(mesh, lines)
    assert forces[:, 2] == pytest.approx([-1, -2, -1])


def test_a_case_whose_loads_cancel_loads_no_node():
    """Wind on the two faces of one wall: Code_Aster refuses a charge without an occurrence, and so takes one of zero."""
    there = {"values": [(0.0, 0.0, -2.0, 0.0, 0.0, 0.0), (0.0, 5.0, 0.0, 0.0, 0.0, 0.0)]}
    back = {"values": [(0.0, 0.0, -2.0, 0.0, 0.0, 0.0), (0.0, -5.0, 0.0, 0.0, 0.0, 0.0)]}
    shape = {"stretches": [(0.0, 2.0, 1.0, 1.0, 1.0)], "points": []}
    forces, cases = _node_forces(_line_mesh([0.0, 1.0, 2.0]), [_line([there | shape, back | shape])])
    assert forces[0][:, 2] == pytest.approx([-2, -4, -2])
    assert cases[1] == [{"GROUP_NO": ("CC_1",), "FX": 0.0}]


def test_lines_with_the_same_loads_share_their_occurrences():
    """A row of equal frames: as many node groups as before, in a tenth of the occurrences."""
    points = [(x, y, 0.0) for y in range(10) for x in range(3)]
    connectivity = [(3 * y + k, 3 * y + k + 1) for y in range(10) for k in range(2)]
    groups = {f"CC_{y}": [3 * y, 3 * y + 1, 3 * y + 2] for y in range(10)}
    cells = {f"CC_{y}": [2 * y, 2 * y + 1] for y in range(10)}
    load = {"values": [(0.0, 0.0, -1.0, 0.0, 0.0, 0.0)], "stretches": [(0.0, 2.0, 0.0, 1.0, 0.0)], "points": []}
    lines = [_line([load], f"CC_{y}", (0.0, float(y), 0.0)) for y in range(10)]
    (forces,), (case,) = _node_forces(FakeMesh(points, groups, connectivity, cells), lines)
    assert len(case) == 2
    assert forces[:, 2].reshape(10, 3).sum(axis=1) == pytest.approx([-4 / 3] * 10)


def _beam_on_a_line(others=(), condition=None):
    """A stand-in result file and the data of a beam of two elements, 2 long, along a curve connection under a load of 8
    downwards for each length, and the forces of its elements as Code_Aster gives them: those of loads at the nodes."""
    mesh = meshlane.Mesh(
        np.array([[0, 0, 0], [1, 0, 0], [2, 0, 0]], dtype=float),
        [("line", np.array([[0, 1], [1, 2]]))],
        cell_data={"cell_tags": [np.array([-1, -1])]},
    )
    mesh.cell_tags = {-1: ["CM_1"]}
    axes = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]
    geometry = [[0.0, 0.0, 0.0], [2.0, 0.0, 0.0]]
    relation = {"related_connection": "IfcStructuralCurveConnection|2", "eccentricity": None}
    beam = {"ref_id": "IfcStructuralCurveMember|1", "geometry_type": "Edge", "geometry": geometry}
    beam |= {"origin": geometry[0], "orientation": axes, "connections": [relation]}
    loads = {"loadsLC": {"FZ": [-8.0], "MX": [2.0]}}
    line = {"ref_id": "IfcStructuralCurveConnection|2", "geometry_type": "Edge", "geometry": geometry}
    line |= {"appliedCondition": condition, "loads": loads}
    members = [
        beam,
        *({**beam, "ref_id": f"IfcStructuralCurveMember|{k}", **other} for k, other in enumerate(others, 5)),
    ]
    data = {"members": members, "connections": [line], "load_cases": [{"Name": "LC1"}]}
    data["load_combinations"] = [{"Name": "ULS", "factors": [1.5]}]
    forces = np.zeros((6, 2, 2))
    forces[2] = [[-4.0, -4.0], [4.0, 4.0]]
    return mesh, data, [{"line": forces}]


@pytest.mark.parametrize("scope, factor", [("LC", 1.0), ("COMB", 1.5)])
def test_a_beam_under_a_line_load_has_the_shear_of_its_support_at_its_end(scope, factor):
    """Half of each element's load goes to each of its nodes: the shear beside the supports is the 8 they carry and zero
    at the middle, and not the 4 in between. The torque that the load adds is taken in the same way."""
    mesh, data, forces = _beam_on_a_line()
    internal_forces._add_line_loads(mesh, forces, data, scope)
    assert forces[0]["line"][2] == pytest.approx(np.array([[-4, -4], [4, 4]]) + factor * np.array([[-4, 4], [-4, 4]]))
    assert forces[0]["line"][3] == pytest.approx(factor * np.array([[1, -1], [1, -1]]))


@pytest.mark.parametrize("case", ["another beam on the second half", "a line support"])
def test_a_line_load_that_others_share_is_left_as_it_is(case):
    """What each carries of the load there is not known apart."""
    half = {"geometry": [[1.0, 0.0, 0.0], [2.0, 0.0, 0.0]]}
    mesh, data, forces = _beam_on_a_line([half]) if "beam" in case else _beam_on_a_line(condition={"dz": True})
    internal_forces._add_line_loads(mesh, forces, data, "LC")
    first = [[-8, 0], [4, 4]] if "beam" in case else [[-4, -4], [4, 4]]
    assert forces[0]["line"][2] == pytest.approx(np.array(first, dtype=float))


@pytest.mark.parametrize(
    "place, first, second", [(0.25, [6, -2], [0, 0]), (1.0, [0, 0], [0, 0]), (2.0, [0, 0], [0, 0])]
)
def test_a_load_at_a_point_belongs_to_the_element_it_is_on(place, first, second):
    """Inside an element, its two nodes took it by the lever rule; at a node, it is there already, as at the end of the
    beam, where it goes into the support and through no element."""
    mesh, data, forces = _beam_on_a_line()
    line = data["connections"][0]
    line["loads"] = None
    line["line_loads"] = [{"from": "Post", "loads": {"FZ": [8.0]}, "stretches": [], "points": [[place, 1.0]]}]
    forces[0]["line"][:] = 0.0
    internal_forces._add_line_loads(mesh, forces, data, "LC")
    assert forces[0]["line"][2] == pytest.approx(np.array([first, second], dtype=float))


def test_a_load_at_a_point_on_one_beam_is_none_of_the_next_ones():
    """Two beams in a row on one connection, a post on the first."""
    half = {"geometry": [[1.0, 0.0, 0.0], [2.0, 0.0, 0.0]], "origin": [1.0, 0.0, 0.0]}
    mesh, data, forces = _beam_on_a_line([half])
    mesh.cell_data["cell_tags"] = [np.array([-1, -2])]
    mesh.cell_tags = {-1: ["CM_1"], -2: ["CM_5"]}
    data["members"][0]["geometry"] = [[0.0, 0.0, 0.0], [1.0, 0.0, 0.0]]
    line = data["connections"][0]
    line["loads"] = None
    line["line_loads"] = [{"from": "Post", "loads": {"FZ": [8.0]}, "stretches": [], "points": [[0.25, 1.0]]}]
    forces[0]["line"][:] = 0.0
    internal_forces._add_line_loads(mesh, forces, data, "LC")
    assert forces[0]["line"][2] == pytest.approx(np.array([[6.0, -2.0], [0.0, 0.0]]))


@pytest.mark.parametrize("held, loaded", [(True, False), (False, True)])
def test_a_beam_that_another_connection_holds_along_it_is_left_as_it_is(held, loaded):
    """A line support of its own under the beam: the load goes straight through it. A second connection that holds
    nothing, as that of a panel on the beam's other side, changes nothing."""
    mesh, data, forces = _beam_on_a_line()
    other = {**data["connections"][0], "ref_id": "IfcStructuralCurveConnection|3", "loads": None}
    other["appliedCondition"] = {"dz": True} if held else None
    data["connections"].append(other)
    data["members"][0]["connections"].append({"related_connection": other["ref_id"], "eccentricity": None})
    forces[0]["line"][:] = 0.0
    internal_forces._add_line_loads(mesh, forces, data, "LC")
    assert forces[0]["line"][2] == pytest.approx(np.array([[-4, 4], [-4, 4]]) * float(loaded))


def test_the_load_check_allows_the_moment_known_to_be_lost():
    """A moment of 30 is lost. Where reading the model found as much, none of it is unexplained; where 25, the other 5."""
    result = meshlane.Mesh(np.array([[0.0, 0.0, 0.0], [10.0, 0.0, 0.0]]), [])
    for lost, unexplained in ((30.0, 0.0), (25.0, 5.0)):
        case = {"Name": "LC1", "ifc_totals": [0, 0, -100.0, 80.0, 0, 0], "lost_moment": [lost, 0.0, 0.0]}
        received = {f"applied_{k}": v for k, v in zip(results.REACTIONS, (0, 0, -100.0, 50.0, 0, 0))}
        (row,) = results.load_conversion_rows(result, {"load_cases": [case]}, "LC", [{"case": "LC1", **received}])
        assert row["difference_MX"] == pytest.approx(-30.0)
        assert row["relative_moment"] == pytest.approx(unexplained / (100.0 * 10.0))
        assert row["relative_force"] == 0.0
