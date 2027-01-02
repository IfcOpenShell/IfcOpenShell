#ifndef IFCOPENSHELL_SCHEMA_JSON_READER_H
#define IFCOPENSHELL_SCHEMA_JSON_READER_H

#include "schema.h"
#include <istream>

namespace ifcopenshell {

// The schema owns the declarations; the table contains non-owning pointers.
// Neither the table nor the registry is changed on invalid input.
IFC_PARSE_API std::unique_ptr<schema_definition> read_schema_json(
    std::istream& input, const std::string& expected_name, std::vector<declaration*>& table);

IFC_PARSE_API std::unique_ptr<schema_definition> load_schema_json(
    const std::filesystem::path& filename, const std::string& expected_name, std::vector<declaration*>& table);

}
#endif
