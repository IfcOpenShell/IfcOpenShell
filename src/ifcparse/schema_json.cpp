// Compiled once per schema, with IfcSchema and IfcSchema_UPPER supplied by CMake.
#include "schema_json_reader.h"
#include "macros.h"
#include INCLUDE_SCHEMA(schemas, IfcSchema)

#define CONCAT_IMPL(a, b) a##b
#define CONCAT(a, b) CONCAT_IMPL(a, b)
#define SCHEMA_TYPES CONCAT(IfcSchema_UPPER, _types)

ifcopenshell::declaration** SCHEMA_TYPES = nullptr;

namespace {
std::vector<ifcopenshell::declaration*> declaration_table;
std::unique_ptr<ifcopenshell::schema_definition> schema;
char module_anchor;
}

const ifcopenshell::schema_definition& IfcSchema::get_schema() {
    if (!schema) {
#ifdef __EMSCRIPTEN__
        auto directory = std::filesystem::path("/ifcopenshell/schemas");
        // Pyodide installs JSON beside its plugins and configures these paths.
        for (const auto& path : ifcopenshell::plugin::search_paths()) {
            if (std::filesystem::exists(std::filesystem::path(path) / (STRINGIFY(IfcSchema) ".json"))) {
                directory = path;
                break;
            }
        }
#else
        const auto directory = ifcopenshell::plugin::module_directory(&module_anchor);
#endif
        auto filename = directory / (STRINGIFY(IfcSchema) ".json");
#ifndef __EMSCRIPTEN__
        // A static IfcParse places the built-in header schema's anchor in the
        // executable or Python extension, while its data installs with the plugins.
        if (std::string(STRINGIFY(IfcSchema_UPPER)) == "HEADER_SECTION_SCHEMA" && !std::filesystem::exists(filename)) {
            ifcopenshell::plugin::manager manager;
            ifcopenshell::plugin::add_search_paths_or_default(manager, &ifcopenshell::schema_plugin_directory);
            for (const auto& path : manager.search_paths()) {
                const auto candidate = path / (STRINGIFY(IfcSchema) ".json");
                if (std::filesystem::exists(candidate)) {
                    filename = candidate;
                    break;
                }
            }
        }
#endif
        schema = ifcopenshell::load_schema_json(filename,
            STRINGIFY(IfcSchema_UPPER), declaration_table);
        SCHEMA_TYPES = declaration_table.data();
    }
    return *schema;
}

void IfcSchema::clear_schema() {
    SCHEMA_TYPES = nullptr;
    schema.reset();
    declaration_table.clear();
}
