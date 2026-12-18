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

"""Each load case or combination is one instant of the analysis, including when there is only one."""

import re
from pathlib import Path

import meshlane
import numpy as np

from ifc2ca import Ifc2CA, ca2ifc
from ifc2ca.scriptCodeAster import CommandFileConstructor


def _comm(path, tmp_path, case):
    project = Ifc2CA(path)
    data = project.parse_model(project.get_models()[0])
    comm_path = tmp_path / f"{case}.comm"
    CommandFileConstructor(data).create_comm(comm_path, cases=[case])
    return comm_path.read_text()


def test_a_single_combination_is_one_instant_with_constant_loads(generator, portal_frame_path, tmp_path):
    # The portal frame has one load combination. Code_Aster refuses a time list of zero steps and a
    # function of one point, so the instant is listed by value and each load is a constant.
    comm = _comm(portal_frame_path, tmp_path, "COMB")
    assert "analysis_time_COMB = DEFI_LIST_REEL(VALE = (1.0,))" in comm
    assert "NOMBRE" not in comm and "DEFI_FONCTION" not in comm
    constants = [float(v) for v in re.findall(r"FX = DEFI_CONSTANTE\(VALE=([-0-9.e+]+)\)", comm)]
    assert generator.ULS_WIND_FACTOR * generator.KNEE_FORCE_X in constants


def test_several_load_cases_are_instants_of_one_function(portal_frame_path, tmp_path):
    comm = _comm(portal_frame_path, tmp_path, "LC")
    assert "analysis_time_LC = DEFI_LIST_REEL(\n    DEBUT = 1.0,\n    INTERVALLE = _F(\n        JUSQU_A = 2.0" in comm
    assert "DEFI_CONSTANTE" not in comm
    assert "DEFI_FONCTION(NOM_PARA='INST', ABSCISSE=(1.0, 2.0), ORDONNEE=" in comm


def test_a_frame_with_several_load_cases_is_written_as_before(portal_frame_path, tmp_path):
    # A regression snapshot: fixtures/portal_frame_LC.comm is the command file that ifc2ca wrote for
    # portal_frame.ifc before single instants, ties written once, held connection nodes and edge springs
    # (the parent of the change that added the file). None of those concerns this frame, so its file is unchanged
    # but for the nodal forces and reactions computed and written since, the two lines replaced below.
    expected = (Path(portal_frame_path).parent / "portal_frame_LC.comm").read_text().replace("\r\n", "\n")
    for before, after in (
        (
            "    CONTRAINTE=('EFGE_NOEU', ),\n",
            "    CONTRAINTE=('EFGE_NOEU', ),\n    FORCE=('FORC_NODA', 'REAC_NODA'),\n",
        ),
        (
            '        NOM_CHAM=("DEPL", "EFGE_NOEU"),\n        NOM_CHAM_MED=("MODEL_DISP", "ELEMENT_FORCE"),\n',
            '        NOM_CHAM=("DEPL", "EFGE_NOEU", "REAC_NODA", "FORC_NODA"),\n'
            '        NOM_CHAM_MED=("MODEL_DISP", "ELEMENT_FORCE", "REACTIONS", "NODAL_FORCES"),\n',
        ),
    ):
        assert expected.count(before) == 1
        expected = expected.replace(before, after)
    # The ties are written since in fewer occurrences, without zero terms: the same equations on the same nodes.
    written = _comm(portal_frame_path, tmp_path, "LC").replace("\r\n", "\n")
    (expected, expected_ties), (written, written_ties) = _without_ties(expected), _without_ties(written)
    assert written == expected
    assert sorted(written_ties) == sorted(expected_ties)


def _without_ties(comm):
    """The command file without its `connection = AFFE_CHAR_MECA(...)` statement and the ties it takes, and those
    ties as rows (group 1, group 2, equation), each equation without zero terms and with its first coefficient
    positive."""
    statement = comm.index("connection = AFFE_CHAR_MECA(")
    start = comm.index("liaison_group = (") if "liaison_group = (" in comm else statement
    end = comm.index("\n)\n", statement) + 3
    stub = {"AFFE_CHAR_MECA": lambda **k: k, "_F": lambda **k: k, "model": None}
    exec(comm[start:end], stub)

    def short(terms1, terms2):
        side1 = tuple((dof, c) for dof, c in terms1 if c != 0.0)
        side2 = tuple((dof, c) for dof, c in terms2 if c != 0.0)
        sign = 1.0 if side1[0][1] > 0 else -1.0
        return tuple((dof, sign * c) for dof, c in side1), tuple((dof, sign * c) for dof, c in side2)

    rows = []
    for occurrence in stub["connection"].get("LIAISON_DDL", ()):
        groups, dofs, coefs = occurrence["GROUP_NO"], occurrence["DDL"], occurrence["COEF_MULT"]
        first, last = groups[0], groups[-1]
        terms1 = [(d, c) for g, d, c in zip(groups, dofs, coefs) if g == first]
        terms2 = [(d, c) for g, d, c in zip(groups, dofs, coefs) if g == last and last != first]
        rows.append((first, last, short(terms1, terms2)))
    for occurrence in stub["connection"].get("LIAISON_GROUP", ()):
        terms1 = list(zip(occurrence["DDL_1"], occurrence["COEF_MULT_1"]))
        terms2 = list(zip(occurrence["DDL_2"], occurrence["COEF_MULT_2"]))
        for group1, group2 in zip(occurrence["GROUP_NO_1"], occurrence["GROUP_NO_2"], strict=True):
            rows.append((group1, group2, short(terms1, terms2)))
    return comm[:start] + comm[end:], rows


def test_the_results_of_a_single_instant_are_read_by_the_field_name_alone():
    # A result file read with meshlane names the field of a single instant without its index.
    single = meshlane.Mesh(np.zeros((1, 3)), [], point_data={"MODEL_DISP": np.zeros((1, 6))})
    assert ca2ifc.field_labels(single, "MODEL_DISP", 1) == ["MODEL_DISP"]
    several = meshlane.Mesh(
        np.zeros((1, 3)), [], point_data={"MODEL_DISP[0] - 1": np.zeros((1, 6)), "MODEL_DISP[1] - 2": np.zeros((1, 6))}
    )
    assert ca2ifc.field_labels(several, "MODEL_DISP", 2) == ["MODEL_DISP[0] - 1", "MODEL_DISP[1] - 2"]
