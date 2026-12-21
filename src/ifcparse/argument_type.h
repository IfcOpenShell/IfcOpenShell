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

#ifndef ARGUMENTTYPE_H
#define ARGUMENTTYPE_H

#include "ifc_parse_api.h"
#include "schema.h"

namespace ifcopenshell {

// Values are persisted as RocksDB type tags ('A' + value). Keep explicit values
// for compatibility; 10 and 16 are reserved for removed untyped-empty aggregates.
// Storage variant indices are compact and must not be used as persisted tags.
enum argument_type {
    Argument_NULL = 0,
    Argument_DERIVED = 1,
    Argument_INT = 2,
    Argument_BOOL = 3,
    Argument_LOGICAL = 4,
    Argument_DOUBLE = 5,
    Argument_STRING = 6,
    Argument_BINARY = 7,
    Argument_ENUMERATION = 8,
    Argument_ENTITY_INSTANCE = 9,

    Argument_AGGREGATE_OF_INT = 11,
    Argument_AGGREGATE_OF_DOUBLE = 12,
    Argument_AGGREGATE_OF_STRING = 13,
    Argument_AGGREGATE_OF_BINARY = 14,
    Argument_AGGREGATE_OF_ENTITY_INSTANCE = 15,

    Argument_AGGREGATE_OF_AGGREGATE_OF_INT = 17,
    Argument_AGGREGATE_OF_AGGREGATE_OF_DOUBLE = 18,
    Argument_AGGREGATE_OF_AGGREGATE_OF_ENTITY_INSTANCE = 19,

    // Parse-time only: a reference (#name), or an aggregate holding
    // references, not resolved to instances yet. Never visible once a file
    // is loaded.
    Argument_UNRESOLVED_REFERENCE = 20,
    Argument_UNRESOLVED_REFERENCE_AGGREGATE = 21,
    Argument_UNRESOLVED_REFERENCE_AGGREGATE_OF_AGGREGATE = 22,

    Argument_UNKNOWN = 23
};

IFC_PARSE_API argument_type from_parameter_type(const ifcopenshell::parameter_type* parameter_type);
IFC_PARSE_API argument_type make_aggregate(argument_type element_type);
} // namespace ifcopenshell

#endif
