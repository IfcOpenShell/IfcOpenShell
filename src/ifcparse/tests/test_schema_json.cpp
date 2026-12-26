#include <catch2/catch_test_macros.hpp>
#include <catch2/matchers/catch_matchers_string.hpp>
#include <ifcparse/schema_json_reader.h>
#include <sstream>

namespace {
const std::string example = R"json({
  "format_version": 1,
  "name": "JSON_TEST",
  "declarations": [
    {"kind":"type_declaration", "name":"Label", "index_in_schema":2,
     "declared_type":{"kind":"simple", "type":"string"}},
    {"kind":"entity", "name":"Base", "index_in_schema":0, "abstract":true, "supertype":null,
     "attributes":[{"name":"Name", "optional":true, "type":{"kind":"named", "declaration":2}}],
     "derived":[false],
     "inverse_attributes":[{"name":"ReferencedBy", "aggregation":"set", "lower":0, "upper":-1,
                            "entity":1, "attribute_owner":1, "attribute_index":0}]},
    {"kind":"entity", "name":"Child", "index_in_schema":1, "abstract":false, "supertype":0,
     "attributes":[{"name":"Children", "optional":false,
                    "type":{"kind":"aggregation", "type":"list", "lower":0, "upper":-1,
                            "element":{"kind":"named", "declaration":0}}}],
     "derived":[true, false]},
    {"kind":"select", "name":"Selection", "index_in_schema":3, "members":[0,1]}
  ]
})json";

std::string replace(std::string text, const std::string& from, const std::string& to) {
    const auto position = text.find(from);
    REQUIRE(position != std::string::npos);
    text.replace(position, from.size(), to);
    return text;
}
}

TEST_CASE("JSON schema construction order is independent of declaration indices", "[schema][json]") {
    std::istringstream input(example);
    std::vector<ifcopenshell::declaration*> table;
    auto schema = ifcopenshell::read_schema_json(input, "JSON_TEST", table);
    REQUIRE(table.size() == 4);
    CHECK(table[0]->name() == "Base");
    CHECK(table[1]->name() == "Child");
    CHECK(table[2]->name() == "Label");
    CHECK(table[3]->name() == "Selection");
    const auto* base = table[0]->as_entity();
    const auto* child = table[1]->as_entity();
    REQUIRE(base);
    REQUIRE(child);
    CHECK(child->supertype() == base);
    CHECK(base->subtypes() == std::vector<const ifcopenshell::entity*>{child});
    CHECK(child->all_attributes().size() == 2);
    CHECK(child->derived() == std::vector<bool>{true, false});
    const auto* inverse = base->inverse_attributes().at(0);
    CHECK(inverse->entity_reference() == child);
    CHECK(inverse->attribute_reference() == child->attributes().at(0));
    const auto* aggregate = child->attributes().at(0)->type_of_attribute()->as_aggregation_type();
    REQUIRE(aggregate);
    CHECK(aggregate->bound2() == -1);
    CHECK(aggregate->type_of_element()->as_named_type()->declared_type() == base);
    CHECK(table[3]->as_select_type()->select_list().at(1) == child);
    CHECK(ifcopenshell::schema_by_name("JSON_TEST") == schema.get());
    // The test owns this schema; clear the registry's non-owning pointer first.
    ifcopenshell::clear_schemas();
}

TEST_CASE("Invalid JSON schemas leave the output table unchanged", "[schema][json]") {
    std::string data;
    SECTION("format version") { data = replace(example, "\"format_version\": 1", "\"format_version\": 2"); }
    SECTION("schema name") { data = replace(example, "JSON_TEST", "OTHER"); }
    SECTION("out of range index") { data = replace(example, "\"index_in_schema\":2", "\"index_in_schema\":7"); }
    SECTION("duplicate index") { data = replace(example, "\"index_in_schema\":0", "\"index_in_schema\":2"); }
    SECTION("noninteger index") { data = replace(example, "\"index_in_schema\":2", "\"index_in_schema\":2.5"); }
    SECTION("overflowing integer") { data = replace(example, "\"index_in_schema\":2", "\"index_in_schema\":18446744073709551615"); }
    SECTION("forward dependency") { data = replace(example, "\"supertype\":0", "\"supertype\":3"); }
    SECTION("wrong reference kind") { data = replace(example, "\"supertype\":0", "\"supertype\":2"); }
    SECTION("unknown type") { data = replace(example, "\"type\":\"string\"", "\"type\":\"unknown\""); }
    SECTION("derived count") { data = replace(example, "[true, false]", "[false]"); }
    SECTION("invalid inverse index") { data = replace(example, "\"attribute_index\":0", "\"attribute_index\":99"); }
    SECTION("truncated JSON") { data = example.substr(0, example.size() / 2); }
    std::istringstream input(data);
    std::vector<ifcopenshell::declaration*> table{nullptr};
    CHECK_THROWS_WITH(ifcopenshell::read_schema_json(input, "JSON_TEST", table),
                      Catch::Matchers::ContainsSubstring("Schema JSON JSON_TEST"));
    REQUIRE(table.size() == 1);
    CHECK(table[0] == nullptr);
}

TEST_CASE("Missing schema JSON identifies its filename", "[schema][json]") {
    std::vector<ifcopenshell::declaration*> table;
    CHECK_THROWS_WITH(ifcopenshell::load_schema_json("missing-schema-json-test.json", "JSON_TEST", table),
                      Catch::Matchers::ContainsSubstring("missing-schema-json-test.json"));
}

TEST_CASE("All shipped JSON schemas construct successfully", "[schema][json]") {
    size_t count = 0;
    for (const auto& entry : std::filesystem::directory_iterator(IFCOPENSHELL_TEST_SCHEMA_JSON_DIR)) {
        if (entry.path().extension() != ".json") continue;
        INFO(entry.path().string());
        std::vector<ifcopenshell::declaration*> table;
        auto schema = ifcopenshell::load_schema_json(entry.path(), boost::to_upper_copy(entry.path().stem().string()), table);
        REQUIRE_FALSE(table.empty());
        CHECK(schema->declarations().size() == table.size());
        for (size_t i = 0; i < table.size(); ++i) {
            CHECK(table[i]->index_in_schema() == i);
            CHECK(table[i]->schema() == schema.get());
        }
        ifcopenshell::clear_schemas();
        ++count;
    }
    CHECK(count >= 4);
}

TEST_CASE("JSON schema plugins can be cleared and reloaded", "[schema][json]") {
    const auto* first = ifcopenshell::schema_by_name("IFC4");
    const auto count = first->declarations().size();
    const auto wall_index = first->declaration_by_name("IfcWall")->index_in_schema();
    ifcopenshell::clear_schemas();
    const auto* second = ifcopenshell::schema_by_name("IFC4");
    CHECK(second->declarations().size() == count);
    CHECK(second->declaration_by_name("IfcWall")->index_in_schema() == wall_index);
}
