#include "schema_json_reader.h"

#include <fstream>
#include <functional>
#include <limits>
#include <nlohmann/json.hpp>
#include <set>

namespace {
using namespace ifcopenshell;
using json = nlohmann::json;

template <typename T>
T enum_value(const std::string& value, std::initializer_list<std::pair<const char*, T>> values) {
    for (const auto& item : values) {
        if (value == item.first) return item.second;
    }
    throw exception("Unknown type " + value);
}

int integer(const json& value) {
    if (!value.is_number_integer()) throw exception("Expected an integer");
    if (value.is_number_unsigned() && value.get<uint64_t>() > static_cast<uint64_t>(std::numeric_limits<int>::max())) {
        throw exception("Integer out of range");
    }
    const auto n = value.get<int64_t>();
    if (n < std::numeric_limits<int>::min() || n > std::numeric_limits<int>::max()) {
        throw exception("Integer out of range");
    }
    return static_cast<int>(n);
}

std::unique_ptr<schema_definition> read(std::istream& input, const std::string& expected_name,
                                      std::vector<declaration*>& output) {
    json document;
    input >> document;
    if (integer(document.at("format_version")) != 1) throw exception("Unsupported schema JSON format_version");
    const auto name = document.at("name").get<std::string>();
    if (name != expected_name) throw exception("Schema name mismatch: expected " + expected_name + ", got " + name);
    const auto& declarations = document.at("declarations");
    if (!declarations.is_array()) throw exception("declarations must be an array");
    if (declarations.size() > static_cast<size_t>(std::numeric_limits<int>::max())) throw exception("Too many declarations");
    std::vector<declaration*> table(declarations.size(), nullptr);
    std::vector<std::unique_ptr<declaration>> owned;
    std::vector<const json*> records(table.size(), nullptr);
    std::set<std::string> names;
    std::string context = "declarations";

    auto index = [&](const json& value) -> size_t {
        const auto i = integer(value);
        if (i < 0 || static_cast<size_t>(i) >= table.size()) throw exception("Declaration index out of range");
        return static_cast<size_t>(i);
    };
    auto reference = [&](const json& value) -> declaration* {
        const auto i = index(value);
        if (!table[i]) throw exception("Reference to declaration not yet constructed: " + std::to_string(i));
        return table[i];
    };
    auto entity_reference = [&](const json& value) -> entity* {
        auto* e = const_cast<entity*>(reference(value)->as_entity());
        if (!e) throw exception("Reference must identify an entity");
        return e;
    };
    std::function<std::unique_ptr<parameter_type>(const json&)> parameter;
    parameter = [&](const json& value) -> std::unique_ptr<parameter_type> {
        const auto kind = value.at("kind").get<std::string>();
        if (kind == "named") return std::make_unique<named_type>(reference(value.at("declaration")));
        if (kind == "simple") {
            return std::make_unique<simple_type>(enum_value<simple_type::data_type>(value.at("type"), {
                {"binary", simple_type::binary_type}, {"boolean", simple_type::boolean_type},
                {"integer", simple_type::integer_type}, {"logical", simple_type::logical_type},
                {"number", simple_type::number_type}, {"real", simple_type::real_type}, {"string", simple_type::string_type}
            }));
        }
        if (kind == "aggregation") {
            const auto type = enum_value<aggregation_type::aggregate_type>(value.at("type"), {
                {"array", aggregation_type::array_type}, {"bag", aggregation_type::bag_type},
                {"list", aggregation_type::list_type}, {"set", aggregation_type::set_type}
            });
            const int lower = integer(value.at("lower")), upper = integer(value.at("upper"));
            auto element = parameter(value.at("element"));
            auto result = std::make_unique<aggregation_type>(type, lower, upper, element.get());
            element.release();
            return result;
        }
        throw exception("Unknown parameter kind " + kind);
    };

    try {
        // The writer supplies dependency order; table positions remain alphabetical.
        for (const auto& record : declarations) {
            const auto decl_name = record.at("name").get<std::string>();
            context = "declaration " + decl_name;
            const auto i = index(record.at("index_in_schema"));
            if (table[i]) throw exception("Duplicate index_in_schema");
            if (!names.insert(boost::to_upper_copy(decl_name)).second) throw exception("Duplicate declaration name");
            const auto kind = record.at("kind").get<std::string>();
            std::unique_ptr<declaration> result;
            if (kind == "entity") {
                auto* parent = record.at("supertype").is_null() ? nullptr : entity_reference(record.at("supertype"));
                result = std::make_unique<entity>(decl_name, record.at("abstract").get<bool>(), static_cast<int>(i), parent);
            } else if (kind == "enumeration") {
                result = std::make_unique<enumeration_type>(decl_name, static_cast<int>(i), record.at("items").get<std::vector<std::string>>());
            } else if (kind == "select") {
                std::vector<const declaration*> members;
                for (const auto& member : record.at("members")) members.push_back(reference(member));
                result = std::make_unique<select_type>(decl_name, static_cast<int>(i), members);
            } else if (kind == "type_declaration") {
                auto type = parameter(record.at("declared_type"));
                result = std::make_unique<type_declaration>(decl_name, static_cast<int>(i), type.get());
                type.release();
            } else {
                throw exception("Unknown declaration kind " + kind);
            }
            table[i] = result.get();
            records[i] = &record;
            owned.push_back(std::move(result));
        }
        for (size_t i = 1; i < table.size(); ++i) {
            if (boost::to_lower_copy(table[i - 1]->name()) >= boost::to_lower_copy(table[i]->name())) {
                throw exception("Declaration indices must follow alphabetical name order");
            }
        }
        for (auto* decl : table) {
            auto* e = const_cast<entity*>(decl->as_entity());
            if (!e) continue;
            context = "attributes of " + e->name();
            const auto& record = *records[e->index_in_schema()];
            std::vector<std::unique_ptr<attribute>> attributes;
            std::vector<const attribute*> pointers;
            for (const auto& attr : record.at("attributes")) {
                context = e->name() + "." + attr.at("name").get<std::string>();
                auto type = parameter(attr.at("type"));
                auto a = std::make_unique<attribute>(attr.at("name"), type.get(), attr.at("optional").get<bool>());
                type.release();
                pointers.push_back(a.get());
                attributes.push_back(std::move(a));
            }
            e->set_attributes(pointers, record.at("derived").get<std::vector<bool>>());
            for (auto& a : attributes) a.release();
        }
        std::vector<std::vector<const entity*>> subtypes(table.size());
        for (auto* decl : table) {
            auto* e = const_cast<entity*>(decl->as_entity());
            if (!e) continue;
            context = "entity " + e->name();
            const auto& record = *records[e->index_in_schema()];
            if (record.at("derived").size() != e->all_attributes().size()) throw exception("Incorrect derived flag count");
            if (e->supertype()) subtypes[e->supertype()->index_in_schema()].push_back(e);
            std::vector<std::unique_ptr<inverse_attribute>> attributes;
            std::vector<const inverse_attribute*> pointers;
            if (record.find("inverse_attributes") != record.end()) {
                for (const auto& attr : record.at("inverse_attributes")) {
                    context = e->name() + "." + attr.at("name").get<std::string>();
                    const auto type = enum_value<inverse_attribute::aggregate_type>(attr.at("aggregation"), {
                        {"bag", inverse_attribute::bag_type}, {"set", inverse_attribute::set_type},
                        {"unspecified", inverse_attribute::unspecified_type}
                    });
                    auto* target = entity_reference(attr.at("entity"));
                    auto* owner = entity_reference(attr.at("attribute_owner"));
                    const entity* ancestor = target;
                    while (ancestor && ancestor != owner) ancestor = ancestor->supertype();
                    if (!ancestor) throw exception("Inverse attribute owner is not a supertype of its entity reference");
                    const int j = integer(attr.at("attribute_index"));
                    if (j < 0 || static_cast<size_t>(j) >= owner->attributes().size()) throw exception("Inverse attribute index out of range");
                    auto a = std::make_unique<inverse_attribute>(attr.at("name"), type, integer(attr.at("lower")),
                        integer(attr.at("upper")), target, owner->attributes()[j]);
                    pointers.push_back(a.get());
                    attributes.push_back(std::move(a));
                }
            }
            e->set_inverse_attributes(pointers);
            for (auto& a : attributes) a.release();
        }
        for (auto* decl : table) {
            if (auto* e = const_cast<entity*>(decl->as_entity())) {
                context = "subtypes of " + e->name();
                const auto& record = *records[e->index_in_schema()];
                if (record.find("subtypes") != record.end()) {
                    std::vector<const entity*> ordered;
                    for (const auto& value : record.at("subtypes")) ordered.push_back(entity_reference(value));
                    const std::set<const entity*> expected(subtypes[e->index_in_schema()].begin(), subtypes[e->index_in_schema()].end());
                    if (ordered.size() != expected.size() || std::set<const entity*>(ordered.begin(), ordered.end()) != expected) {
                        throw exception("Subtype list does not match supertype references");
                    }
                    e->set_subtypes(ordered);
                } else {
                    e->set_subtypes(subtypes[e->index_in_schema()]);
                }
            }
        }
        std::vector<const declaration*> pointers(table.begin(), table.end());
        auto result = std::make_unique<schema_definition>(name, pointers);
        for (auto& decl : owned) decl.release();
        output.swap(table);
        return result;
    } catch (const std::exception& error) {
        throw exception(context + ": " + error.what());
    }
}
}

std::unique_ptr<ifcopenshell::schema_definition> ifcopenshell::read_schema_json(
    std::istream& input, const std::string& expected_name, std::vector<declaration*>& table) {
    try {
        return read(input, expected_name, table);
    } catch (const std::exception& error) {
        throw exception("Schema JSON " + expected_name + ": " + error.what());
    }
}

std::unique_ptr<ifcopenshell::schema_definition> ifcopenshell::load_schema_json(
    const std::filesystem::path& filename, const std::string& expected_name, std::vector<declaration*>& table) {
    std::ifstream input(filename);
    if (!input) throw exception("Unable to open schema JSON: " + filename.string());
    try {
        return read_schema_json(input, expected_name, table);
    } catch (const std::exception& error) {
        throw exception(filename.string() + ": " + error.what());
    }
}
