# This file was generated with the assistance of an AI coding tool.
# Bonsai - OpenBIM Blender Add-on
#
# This file is part of Bonsai.
#
# Bonsai is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# Bonsai is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with Bonsai.  If not, see <http://www.gnu.org/licenses/>.

import pytest

from bonsai.bim.module.drawing.helper import format_distance

FOOT = 0.3048
INCH = 0.0254


def show(inches: float) -> str:
    return format_distance(inches * INCH, precision="1/8", custom_unit="Feet and Inches - Fractional")


@pytest.mark.parametrize(
    "inches, text",
    [
        (57 * 12, "57' - 0\""),  # whole feet: the inch symbol was missing
        (12, "1' - 0\""),
        (57 * 12 + 6, "57' - 6\""),
        (22 * 12 + 11.5, "22' - 11 1/2\""),
        (0.5, "0' - 1/2\""),
        (6, "0' - 6\""),
        (0, "0' - 0\""),
    ],
)
def test_feet_and_inches_always_carry_the_inch_symbol(inches, text):
    assert show(inches) == text
