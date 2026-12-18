// This file was generated with the assistance of an AI coding tool.

#include <catch2/catch_test_macros.hpp>
#include <boost/dynamic_bitset.hpp>
#include <catch2/matchers/catch_matchers_string.hpp>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <functional>
#include <ifcparse/exception.h>
#include <ifcparse/file.h>
#include <ifcparse/instance_data.h>
#include <ifcparse/parse.h>
#include <map>
#include <plugin/plugin.h>
#include <random>
#include <sstream>
#include <string>
#include <type_traits>
#include <unordered_set>
#include <utility>
#include <vector>

TEST_CASE("Attribute visitors borrow const in-memory values", "[ifcparse][attribute][visitor]") {
    ifcopenshell::in_memory_attribute_storage storage(1);
    auto verify = [&](auto value) {
        using T = std::decay_t<decltype(value)>;
        storage.set(0, std::move(value));
        const auto& stored = std::as_const(storage).get<T>(0);
        bool called = false;
        auto result = ifcopenshell::attribute_value(&storage, 0).apply_visitor([&](auto&& actual) -> int {
            if constexpr (std::is_same_v<std::decay_t<decltype(actual)>, T>) {
                CHECK(std::is_const_v<std::remove_reference_t<decltype(actual)>>);
                CHECK(std::addressof(actual) == std::addressof(stored));
                if constexpr (std::is_same_v<T, std::vector<std::vector<double>>>) {
                    CHECK(actual[0].data() == stored[0].data());
                    CHECK(actual[1].data() == stored[1].data());
                }
                called = true;
            } else {
                FAIL("Unexpected attribute value type");
            }
            return 17;
        });
        CHECK(called);
        CHECK(result == 17);
    };
    verify(int64_t{42});
    verify(std::string(256, 'x'));
    verify(std::vector<double>{1., 2., 3.});
    verify(std::vector<std::vector<double>>{{1., 2., 3.}, {4., 5., 6.}});
    verify(std::vector<std::string>{"a", "b"});
    verify(boost::dynamic_bitset<>(std::string("001101")));
    verify(ifcopenshell::blank{});
}

TEST_CASE("SPF strings can be encoded and decoded", "[ifcparse]") {
    const std::string decoded = "Caf\xC3\xA9" "'s \\";
    const std::string encoded = R"('Caf\X2\00E9\X0\''s \\')";

    CHECK(ifcopenshell::encode_spf_string(decoded) == encoded);
    CHECK(ifcopenshell::decode_spf_string(encoded) == decoded);
    CHECK(ifcopenshell::decode_spf_string(encoded.substr(1, encoded.size() - 2)) == decoded);
}

TEST_CASE("Plug-in ABI includes the caller's instance handle mode", "[ifcparse][abi]") {
    const auto abi = ifcopenshell::plugin::host_abi();
    CHECK(abi.plugin_api_version == 2);
#ifdef IFOPSH_SAFE_INSTANCE
    CHECK(abi.safe_instance);
#else
    CHECK_FALSE(abi.safe_instance);
#endif
    CHECK_NOTHROW(ifcopenshell::plugin::validate_abi(abi));
    const auto mismatch = ifcopenshell::plugin::host_abi(!abi.safe_instance);
    CHECK_THROWS_WITH(ifcopenshell::plugin::validate_abi(mismatch),
                      Catch::Matchers::ContainsSubstring("safe instance"));
}

TEST_CASE("Streamed instances and inline values survive transfer out of the streamer", "[ifcparse][ownership]") {
    const std::string contents =
        "ISO-10303-21;HEADER;FILE_DESCRIPTION((''),'2;1');"
        "FILE_NAME('','',(''),(''),'','','');FILE_SCHEMA(('IFC4'));ENDSEC;DATA;"
        "#1=IFCPROPERTYSINGLEVALUE('name',$,IFCLABEL('value'),$);"
        "ENDSEC;END-ISO-10303-21;";
    ifcopenshell::impl::in_memory_file_storage retained;
    {
        ifcopenshell::instance_streamer streamer((void*)contents.data(), (int)contents.size());
        streamer.yield_header_instances(false);
        auto instance = streamer.read_instance();
        REQUIRE(instance);
        retained.byid_.emplace(1, std::get<2>(*instance));
        retained.read_simple_type_instances = streamer.steal_instances();
        CHECK(streamer.steal_instances().empty());
    }
    REQUIRE(retained.read_simple_type_instances.size() == 1);
    {
        auto borrowed = retained.instance_by_id(1);
        CHECK(borrowed.declaration().name() == "IfcPropertySingleValue");
    }
    const express::base value = retained.instance_by_id(1).get_attribute_value(2);
    CHECK(value.declaration().name() == "IfcLabel");
    CHECK((std::string)value.get_attribute_value(0) == "value");
}

TEST_CASE("IfcPropertySetDefinitionSet references are resolved without replacing their owner", "[ifcparse]") {
    const std::string fixture = std::string(IFCOPENSHELL_TEST_FIXTURES) + "/ColumnPSetsOfSets.ifc";
    ifcopenshell::file file(fixture);

    REQUIRE(file.good());

    const auto relationship = file.instance_by_id(139);
    REQUIRE(relationship);
    CHECK(relationship.id() == 139);
    CHECK(relationship.declaration().name() == "IfcRelDefinesByProperties");

    const express::base definition_set = relationship.get_attribute_value(5);
    REQUIRE(definition_set);
    CHECK(definition_set.declaration().name() == "IfcPropertySetDefinitionSet");

    const std::vector<express::base> definitions = definition_set.get_attribute_value(0);
    REQUIRE(definitions.size() == 2);
    CHECK(definitions[0].id() == 136);
    CHECK(definitions[1].id() == 138);
}

TEST_CASE("Bypassed entity types include their subtypes", "[ifcparse]") {
    const std::string fixture = std::string(IFCOPENSHELL_TEST_FIXTURES) + "/ColumnPSetsOfSets.ifc";
    ifcopenshell::file file(ifcopenshell::uninitialized_tag{});
    file.bypass_type("IfcRepresentationItem");

    REQUIRE(file.initialize(fixture));
    CHECK(file.instances_by_type("IfcRepresentationItem").empty());
    CHECK(file.instances_by_type("IfcCartesianPoint").empty());
}

TEST_CASE("Aggregate inverse updates preserve reference multiplicity", "[ifcparse]") {
    ifcopenshell::file file(ifcopenshell::schema_by_name("IFC4"));
    const auto* segment_declaration = file.schema()->declaration_by_name("IfcCompositeCurveSegment");
    auto curve = file.create(file.schema()->declaration_by_name("IfcCompositeCurve"));
    auto segment_a = file.create(segment_declaration);
    auto segment_b = file.create(segment_declaration);
    auto segment_c = file.create(segment_declaration);
    auto segment_d = file.create(segment_declaration);
    const auto inverse_count = [&file](const express::base& instance) {
        return file.instances_by_reference(instance.id()).size();
    };

    curve.set_attribute_value(0, std::vector<express::base>{segment_a, segment_a, segment_b, segment_c});
    CHECK(inverse_count(segment_a) == 2);
    CHECK(inverse_count(segment_b) == 1);
    CHECK(inverse_count(segment_c) == 1);
    CHECK(inverse_count(segment_d) == 0);

    curve.set_attribute_value(0, std::vector<express::base>{segment_a, segment_a, segment_b, segment_c, segment_d});
    CHECK(inverse_count(segment_a) == 2);
    CHECK(inverse_count(segment_b) == 1);
    CHECK(inverse_count(segment_c) == 1);
    CHECK(inverse_count(segment_d) == 1);

    curve.set_attribute_value(0, std::vector<express::base>{segment_a, segment_a, segment_b, segment_c});
    CHECK(inverse_count(segment_a) == 2);
    CHECK(inverse_count(segment_b) == 1);
    CHECK(inverse_count(segment_c) == 1);
    CHECK(inverse_count(segment_d) == 0);

    const std::vector<express::base> reordered{segment_c, segment_a, segment_b, segment_a};
    curve.set_attribute_value(0, reordered);
    CHECK((std::vector<express::base>)curve.get_attribute_value(0) == reordered);
    CHECK(inverse_count(segment_a) == 2);
    CHECK(inverse_count(segment_b) == 1);
    CHECK(inverse_count(segment_c) == 1);
    CHECK(inverse_count(segment_d) == 0);

    curve.set_attribute_value(0, std::vector<express::base>{segment_a, segment_b, segment_b, segment_d});
    CHECK(inverse_count(segment_a) == 1);
    CHECK(inverse_count(segment_b) == 2);
    CHECK(inverse_count(segment_c) == 0);
    CHECK(inverse_count(segment_d) == 1);

    curve.set_attribute_value(0, std::vector<express::base>{segment_c, segment_c, segment_d});
    CHECK(inverse_count(segment_a) == 0);
    CHECK(inverse_count(segment_b) == 0);
    CHECK(inverse_count(segment_c) == 2);
    CHECK(inverse_count(segment_d) == 1);
}

TEST_CASE("Files that contain no tokens are rejected rather than crashing", "[ifcparse]") {
    // The header parser asks the lexer for a keyword before checking for EOF,
    // so input that lexes to zero tokens reaches token::as_string() on the EOF
    // marker. Parsing must fail cleanly instead of overflowing the stack.
    const std::vector<std::string> inputs{" ", "\r\n\t  ", "/* only a comment */"};

    for (const auto& contents : inputs) {
        INFO("input: " << contents);
        ifcopenshell::logger log;
        std::istringstream input(contents);
        ifcopenshell::file file(input, (int)contents.size(), log);

        CHECK(file.good().value() != ifcopenshell::file_open_status::SUCCESS);
    }
}

TEST_CASE("Inverse lookups stay consistent across interleaved adds, removals and reads", "[ifcparse]") {
    ifcopenshell::file file(ifcopenshell::schema_by_name("IFC4"));
    const auto* point_declaration = file.schema()->declaration_by_name("IfcCartesianPoint");
    const auto* polyline_declaration = file.schema()->declaration_by_name("IfcPolyline");
    auto target = file.create(point_declaration);
    auto other = file.create(point_declaration);

    const auto referencing_ids = [&file](const express::base& instance) {
        std::vector<int> ids;
        for (const auto& referencing : file.instances_by_reference(instance.id())) {
            ids.push_back(referencing.id());
        }
        std::sort(ids.begin(), ids.end());
        return ids;
    };

    // Reading an inverse after every write is the pattern that used to
    // re-sort the whole index per iteration. Enough iterations to fold the
    // delta into the base several times over.
    std::vector<express::base> polylines;
    std::vector<int> expected;
    for (int i = 0; i < 600; ++i) {
        auto polyline = file.create(polyline_declaration);
        polyline.set_attribute_value(0, std::vector<express::base>{target});
        polylines.push_back(polyline);
        expected.push_back(polyline.id());
        REQUIRE(file.instances_by_reference(target.id()).size() == (size_t)i + 1);
    }
    CHECK(referencing_ids(target) == expected);
    CHECK(file.get_inverse_indices_by_id(target.id()) == std::vector<int>(600, 0));
    CHECK(file.get_total_inverses(target.id()) == 600);

    // Repointing an attribute removes the old record and adds a new one,
    // whether the record lives in the base or in the delta.
    for (int i = 0; i < 600; i += 7) {
        polylines[i].set_attribute_value(0, std::vector<express::base>{other});
        expected.erase(std::find(expected.begin(), expected.end(), polylines[i].id()));
    }
    CHECK(referencing_ids(target) == expected);
    CHECK(file.instances_by_reference(other.id()).size() == 86);

    // The same source referencing the target through two attributes yields two records.
    const auto* trimmed_curve_declaration = file.schema()->declaration_by_name("IfcTrimmedCurve");
    auto trimmed = file.create(trimmed_curve_declaration);
    trimmed.set_attribute_value(1, std::vector<express::base>{target});
    trimmed.set_attribute_value(2, std::vector<express::base>{target});
    CHECK(file.instances_by_reference(target.id()).size() == expected.size() + 2);
    CHECK(file.get_total_inverses(target.id()) == expected.size() + 1);
    trimmed.set_attribute_value(2, std::vector<express::base>{other});
    expected.push_back((int)trimmed.id());
    CHECK(referencing_ids(target) == expected);

    // Deleting a referencing instance drops its records; deleting the
    // target drops the records into it.
    const auto removed_polyline_id = polylines[1].id();
    file.remove_entity(polylines[1]);
    expected.erase(std::find(expected.begin(), expected.end(), removed_polyline_id));
    CHECK(referencing_ids(target) == expected);
    const auto removed_point_id = other.id();
    file.remove_entity(other);
    CHECK(file.instances_by_reference(removed_point_id).empty());

    // Removing most of the base tombstones it past the compaction threshold.
    for (int i = 2; i < 600; ++i) {
        if (i % 7 != 0) {
            file.remove_entity(polylines[i]);
        }
    }
    CHECK(referencing_ids(target) == std::vector<int>{(int)trimmed.id()});
}

TEST_CASE("Deleting an instance unregisters the records its own attributes contributed", "[ifcparse]") {
    ifcopenshell::file file(ifcopenshell::schema_by_name("IFC4"));
    const auto* point_declaration = file.schema()->declaration_by_name("IfcCartesianPoint");
    const auto* polyline_declaration = file.schema()->declaration_by_name("IfcPolyline");
    const auto* trimmed_curve_declaration = file.schema()->declaration_by_name("IfcTrimmedCurve");

    auto target = file.create(point_declaration);
    auto second = file.create(point_declaration);

    // A reference registered before the first lookup lands in the base tier,
    // one registered after it in the delta.
    auto base_referencer = file.create(polyline_declaration);
    base_referencer.set_attribute_value(0, std::vector<express::base>{target, target});
    REQUIRE(file.instances_by_reference(target.id()).size() == 2);
    auto delta_referencer = file.create(polyline_declaration);
    delta_referencer.set_attribute_value(0, std::vector<express::base>{target, second});
    REQUIRE(file.instances_by_reference(target.id()).size() == 3);

    // Duplicate references in one aggregate contribute two records; deleting
    // the source must drop both.
    file.remove_entity(base_referencer);
    CHECK(file.instances_by_reference(target.id()).size() == 1);

    // Referencing the same instance through two attributes contributes a
    // record per attribute; deleting the source must drop them all.
    auto trimmed = file.create(trimmed_curve_declaration);
    trimmed.set_attribute_value(1, std::vector<express::base>{second});
    trimmed.set_attribute_value(2, std::vector<express::base>{second});
    CHECK(file.instances_by_reference(second.id()).size() == 3);
    file.remove_entity(trimmed);
    CHECK(file.instances_by_reference(second.id()).size() == 1);

    // Deleting the target first prunes it out of the source's attribute, so
    // deleting the source afterwards finds nothing left to unregister.
    file.remove_entity(target);
    file.remove_entity(delta_referencer);
    CHECK(file.instances_by_reference(second.id()).empty());
    CHECK(file.get_total_inverses(second.id()) == 0);
}

TEST_CASE("Batch deletion prunes surviving referencers and leaves no stale records", "[ifcparse]") {
    ifcopenshell::file file(ifcopenshell::schema_by_name("IFC4"));
    const auto* point_declaration = file.schema()->declaration_by_name("IfcCartesianPoint");
    const auto* polyline_declaration = file.schema()->declaration_by_name("IfcPolyline");

    auto kept_point = file.create(point_declaration);
    std::vector<express::base> doomed_points;
    for (int i = 0; i < 50; ++i) {
        doomed_points.push_back(file.create(point_declaration));
    }

    // The survivor references every doomed point plus the kept one; a doomed
    // referencer references the kept point.
    auto survivor = file.create(polyline_declaration);
    auto survivor_points = doomed_points;
    survivor_points.push_back(kept_point);
    survivor.set_attribute_value(0, survivor_points);
    auto doomed_referencer = file.create(polyline_declaration);
    doomed_referencer.set_attribute_value(0, std::vector<express::base>{kept_point});
    REQUIRE(file.instances_by_reference(kept_point.id()).size() == 2);

    file.batch();
    std::vector<uint32_t> doomed_point_ids;
    for (auto& point : doomed_points) {
        doomed_point_ids.push_back(point.id());
        file.remove_entity(point);
    }
    const auto doomed_referencer_id = doomed_referencer.id();
    file.remove_entity(doomed_referencer);
    file.unbatch();

    CHECK((std::vector<express::base>)survivor.get_attribute_value(0) == std::vector<express::base>{kept_point});
    CHECK(file.instances_by_reference(kept_point.id()).size() == 1);
    CHECK(file.get_total_inverses(kept_point.id()) == 1);
    for (auto id : doomed_point_ids) {
        CHECK(file.instances_by_reference(id).empty());
    }
    CHECK(file.instances_by_reference(doomed_referencer_id).empty());
}

TEST_CASE("Only a 22-character GlobalId is indexed", "[ifcparse]") {
    const std::string data =
        "ISO-10303-21;\nHEADER;\nFILE_DESCRIPTION((''),'2;1');\nFILE_NAME('','',(''),(''),'','','');\nFILE_SCHEMA(('IFC4'));\nENDSEC;\nDATA;\n"
        "#1=IFCWALL('0YvctVUKr0kugbFTf53O9L',$,$,$,$,$,$,$,$);\n"
        "#2=IFCWALL('id',$,$,$,$,$,$,$,$);\n"
        "ENDSEC;\nEND-ISO-10303-21;\n";
    std::string copy(data);
    ifcopenshell::file file(copy.data(), (int)copy.size());
    REQUIRE(file.good());
    CHECK(file.instance_by_guid("0YvctVUKr0kugbFTf53O9L").id() == 1);
    CHECK_THROWS(file.instance_by_guid("id"));
    CHECK_THROWS(file.instance_by_guid("0YvctVUKr0kugbFTf53O9M"));
    // A wall created after the open follows the same rule.
    express::base wall = file.instance_by_id(2);
    wall.set_attribute_value(0, std::string("1F$7lN9$r5MOA_lpAoNM52"));
    CHECK(file.instance_by_guid("1F$7lN9$r5MOA_lpAoNM52").id() == 2);
}
namespace {
struct recording_consumer {
    static constexpr bool decode_strings = false;
    static constexpr bool decode_values = false;
    static constexpr bool keep_keywords = false;
    std::vector<std::pair<size_t, char>> seen;
    std::vector<uint32_t> identifiers;
    bool operator_(size_t pos, char c) {
        seen.push_back({pos, c});
        return true;
    }
    bool identifier(size_t pos, uint32_t value) {
        seen.push_back({pos, '#'});
        identifiers.push_back(value);
        return true;
    }
    bool string(size_t pos, size_t) {
        seen.push_back({pos, '\''});
        return true;
    }
    bool literal(size_t pos) {
        seen.push_back({pos, 'L'});
        return true;
    }
};

// Everything decoded, the values all recorded as 'L' so the positions and
// kinds compare with recording_consumer's.
struct decoding_consumer {
    static constexpr bool decode_strings = true;
    static constexpr bool decode_values = true;
    static constexpr bool keep_keywords = true;
    std::vector<std::pair<size_t, char>> seen;
    std::vector<uint32_t> identifiers;
    std::vector<std::string> strings;
    std::vector<std::string> keywords;
    bool operator_(size_t pos, char c) {
        seen.push_back({pos, c});
        return true;
    }
    bool identifier(size_t pos, uint32_t value) {
        seen.push_back({pos, '#'});
        identifiers.push_back(value);
        return true;
    }
    bool string(size_t pos, const std::string& text) {
        seen.push_back({pos, '\''});
        strings.push_back(text);
        return true;
    }
    bool keyword(size_t pos, const std::string& text) {
        seen.push_back({pos, 'L'});
        keywords.push_back(text);
        return true;
    }
    bool enumeration(size_t pos, const std::string&) {
        seen.push_back({pos, 'L'});
        return true;
    }
    bool binary(size_t pos, const std::string&) {
        seen.push_back({pos, 'L'});
        return true;
    }
    bool boolean(size_t pos, char) {
        seen.push_back({pos, 'L'});
        return true;
    }
    bool integer(size_t pos, int64_t) {
        seen.push_back({pos, 'L'});
        return true;
    }
    bool real(size_t pos, double) {
        seen.push_back({pos, 'L'});
        return true;
    }
    bool literal(size_t pos) {
        seen.push_back({pos, 'L'});
        return true;
    }
};
} // namespace

TEST_CASE("A consumer that decodes nothing sees every token where the decoding consumer does", "[ifcparse]") {
    // Doubled quotes, a \S\' escape (an apostrophe as the page character,
    // which a byte scan would take for the end of the string), a \X2\
    // escape, a comment, binaries, enumerations, numbers and names.
    const std::string data =
        "#1=IFCWALL('it''s','a\\S\\'b','\\X2\\00E9\\X0\\c',/* #9 */ #2, \"0A\", .T., -1.5E-3, 42, $, *, (IFCLABEL('x'), #3));\n";
    ifcopenshell::file_reader<ifcopenshell::full_buffer_impl> full_reader(data, ifcopenshell::caller_fed_tag{});
    ifcopenshell::file_reader<ifcopenshell::full_buffer_impl> index_reader(data, ifcopenshell::caller_fed_tag{});
    ifcopenshell::spf_lexer<ifcopenshell::file_reader<ifcopenshell::full_buffer_impl>> full_lexer(&full_reader), index_lexer(&index_reader);
    decoding_consumer full;
    recording_consumer index;
    full_lexer.scan(full);
    index_lexer.scan(index);
    CHECK(full.seen.size() == 34);
    CHECK(full.seen == index.seen);
    CHECK(full_reader.tell() == index_reader.tell());
    CHECK(index.identifiers == std::vector<uint32_t>{1, 2, 3});
    CHECK(full.identifiers == index.identifiers);
    CHECK(full.keywords == std::vector<std::string>{"IFCWALL", "IFCLABEL"});
    // And the decoding consumer got the escapes decoded.
    REQUIRE(full.strings.size() == 4);
    CHECK(full.strings[0] == "it's");
    CHECK(full.strings[1] == "a\xc2\xa7" "b");
    CHECK(full.strings[3] == "x");
}

TEST_CASE("Scanning preserves identifiers and token boundaries across reader pages", "[ifcparse][scan]") {
    const std::string data =
        "#1=IFCEXAMPLE(#0,#+12,#-1,#2147483647,#+-2,#1 2,#000003,"
        "'it''s','a\\S\\'b','\\X2\\00E9\\X0\\c',/* #999 */ .T.,\"0A\",-1.5E-3,$,*,(IFCLABEL(''),#42));#9";
    ifcopenshell::file_reader<ifcopenshell::full_buffer_impl> reference(data, ifcopenshell::caller_fed_tag{});
    recording_consumer expected;
    {
        ifcopenshell::spf_lexer<decltype(reference)> lexer(&reference);
        lexer.scan(expected);
    }
    CHECK(expected.identifiers == std::vector<uint32_t>{1, 0, 12, UINT32_MAX, INT32_MAX, UINT32_MAX - 1, 12, 3, 42, 9});
    const auto check = [&](auto& source) {
        ifcopenshell::spf_lexer<std::decay_t<decltype(source)>> scanner(&source);
        recording_consumer actual;
        scanner.scan(actual);
        CHECK(actual.seen == expected.seen);
        CHECK(actual.identifiers == expected.identifiers);
        CHECK(source.tell() == data.size());
    };
    reference.seek(0);
    check(reference);
    ifcopenshell::file_reader<ifcopenshell::pushed_sequential_impl> pushed(ifcopenshell::caller_fed_tag{});
    for (char c : data) {
        pushed.push_next_page(std::string(1, c));
    }
    check(pushed);
    const auto path = std::filesystem::temp_directory_path() / "ifcopenshell_scan_pages_test.ifc";
    {
        std::ofstream out(path, std::ios::binary);
        out << data;
    }
    for (size_t page_size : {1, 2, 3, 7, 8, 9, 16, 64}) {
        CAPTURE(page_size);
        ifcopenshell::file_reader<ifcopenshell::paged_file_impl> paged(path.string(), page_size, 1);
        check(paged);
    }
    std::filesystem::remove(path);
}

TEST_CASE("Identifier shortcuts retain invalid-token errors", "[ifcparse][scan]") {
    for (const std::string data : {"#;", "#+;", "#2147483648;", "#-2147483649;", "#12a;", "#1.0;", "##2;"}) {
        CAPTURE(data);
        ifcopenshell::file_reader<ifcopenshell::full_buffer_impl> reader(data, ifcopenshell::caller_fed_tag{});
        ifcopenshell::spf_lexer<decltype(reader)> lexer(&reader);
        recording_consumer consumer;
        CHECK_THROWS_AS(lexer.scan(consumer), ifcopenshell::invalid_token_exception);
    }
}

namespace {
const char* const reference_resolution_spf =
    "ISO-10303-21;\n"
    "HEADER;\n"
    "FILE_DESCRIPTION(('ViewDefinition [CoordinationView]'),'2;1');\n"
    "FILE_NAME('','',(''),(''),'','','');\n"
    "FILE_SCHEMA(('IFC4'));\n"
    "ENDSEC;\n"
    "DATA;\n"
    "#1=IFCCARTESIANPOINT((0.,0.,0.));\n"
    "#2=IFCCARTESIANPOINT((1.,0.,0.));\n"
    "#3=IFCCARTESIANPOINT((0.,1.,0.));\n"
    "#4=IFCPOLYLINE((#1,#2,#3));\n"
    "#5=IFCTRIMMEDCURVE(#4,(IFCPARAMETERVALUE(0.),#1),(IFCPARAMETERVALUE(1.)),.T.,.PARAMETER.);\n"
    "#6=IFCPROPERTYSINGLEVALUE('A',$,IFCLABEL('x'),$);\n"
    "#7=IFCPROPERTYSET('0YvctVUKr0kugbFTf53O9L',$,'Pset',$,(#6,#999));\n"
    "#8=IFCWALL('1F$7lN9$r5MOA_lpAoNM52',$,$,$,$,$,$,$,$);\n"
    "#9=IFCRELDEFINESBYPROPERTIES('2F$7lN9$r5MOA_lpAoNM53',$,$,$,(#8),#7);\n"
    "#10=IFCBSPLINESURFACEWITHKNOTS(1,1,((#1,#2),(#3,#999)),.UNSPECIFIED.,.F.,.F.,.U.,(2,2),(2,2),(0.,1.),(0.,1.),.UNSPECIFIED.);\n"
    "#11=IFCRELAGGREGATES('3F$7lN9$r5MOA_lpAoNM54',$,$,$,#999,(#8));\n"
    "ENDSEC;\n"
    "END-ISO-10303-21;\n";
}

TEST_CASE("References are resolved in place: scalars, lists, nested lists, mixed selects and missing names", "[ifcparse]") {
    std::string data(reference_resolution_spf);
    ifcopenshell::file file(data.data(), (int)data.size());
    REQUIRE(file.good());

    const std::vector<express::base> points = file.instance_by_id(4).get_attribute_value(0);
    REQUIRE(points.size() == 3);
    CHECK(points[0].id() == 1);
    CHECK(points[2].id() == 3);

    // A select-typed list mixing an inline typed value with a reference.
    const std::vector<express::base> trim1 = file.instance_by_id(5).get_attribute_value(1);
    REQUIRE(trim1.size() == 2);
    CHECK(trim1[0].declaration().name() == "IfcParameterValue");
    CHECK(trim1[1].id() == 1);
    const std::vector<express::base> trim2 = file.instance_by_id(5).get_attribute_value(2);
    REQUIRE(trim2.size() == 1);
    CHECK(trim2[0].declaration().name() == "IfcParameterValue");

    // A missing name is dropped from a list and nulls a scalar.
    const std::vector<express::base> properties = file.instance_by_id(7).get_attribute_value(4);
    REQUIRE(properties.size() == 1);
    CHECK(properties[0].id() == 6);
    CHECK(file.instance_by_id(11).get_attribute_value(4).isNull());
    const std::vector<express::base> related = file.instance_by_id(11).get_attribute_value(5);
    REQUIRE(related.size() == 1);
    CHECK(related[0].id() == 8);

    const express::base definition = file.instance_by_id(9).get_attribute_value(5);
    REQUIRE(definition);
    CHECK(definition.id() == 7);

    const std::vector<std::vector<express::base>> control_points = file.instance_by_id(10).get_attribute_value(2);
    REQUIRE(control_points.size() == 2);
    REQUIRE(control_points[0].size() == 2);
    CHECK(control_points[0][1].id() == 2);
    REQUIRE(control_points[1].size() == 1);
    CHECK(control_points[1][0].id() == 3);

    // Inverses were registered for every reference, resolved or not.
    CHECK(file.instances_by_reference(1).size() == 3);
    CHECK(file.instances_by_reference(8).size() == 2);
}

TEST_CASE("References to bypassed instances are dropped from slots and from mixed lists", "[ifcparse]") {
    const auto path = std::filesystem::temp_directory_path() / "ifcopenshell_reference_resolution_test.ifc";
    {
        std::ofstream out(path);
        out << reference_resolution_spf;
    }
    ifcopenshell::file file(ifcopenshell::uninitialized_tag{});
    file.bypass_type("IfcCartesianPoint");
    REQUIRE(file.initialize(path.string()));
    std::filesystem::remove(path);

    const std::vector<express::base> points = file.instance_by_id(4).get_attribute_value(0);
    CHECK(points.empty());
    const std::vector<express::base> trim1 = file.instance_by_id(5).get_attribute_value(1);
    REQUIRE(trim1.size() == 1);
    CHECK(trim1[0].declaration().name() == "IfcParameterValue");
    const std::vector<std::vector<express::base>> control_points = file.instance_by_id(10).get_attribute_value(2);
    REQUIRE(control_points.size() == 2);
    CHECK(control_points[0].empty());
    CHECK(control_points[1].empty());
}

namespace {
void check_lazy_matches_strict(const std::string& path) {
    ifcopenshell::file strict(path);
    REQUIRE(strict.good());
    ifcopenshell::file lazy(ifcopenshell::uninitialized_tag{});
    lazy.lazy_loading(true);
    REQUIRE(lazy.initialize(path));
    REQUIRE(lazy.lazy_loading());
    REQUIRE(lazy.schema() == strict.schema());

    size_t strict_count = 0;
    for (auto it = strict.begin(); it != strict.end(); ++it) {
        const express::base a = it->second;
        const express::base b = lazy.instance_by_id((int)a.id());
        REQUIRE(b);
        REQUIRE(&b.declaration() == &a.declaration());
        REQUIRE(lazy.instances_by_reference((int)a.id()).size() == strict.instances_by_reference((int)a.id()).size());
        std::ostringstream sa, sb;
        a.to_string(sa);
        b.to_string(sb);
        REQUIRE(sb.str() == sa.str());
        ++strict_count;
    }
    size_t lazy_count = 0;
    for (auto it = lazy.begin(); it != lazy.end(); ++it) {
        ++lazy_count;
    }
    CHECK(lazy_count == strict_count);

    for (const auto& rooted : strict.instances_by_type("IfcRoot")) {
        const std::string guid = rooted.get_attribute_value(0);
        REQUIRE(lazy.instance_by_guid(guid).id() == rooted.id());
    }
}
}

TEST_CASE("Lazy loading yields the same instances, attributes, inverses and GlobalIds as a full parse", "[ifcparse]") {
    check_lazy_matches_strict(std::string(IFCOPENSHELL_TEST_FIXTURES) + "/ColumnPSetsOfSets.ifc");

    const auto path = std::filesystem::temp_directory_path() / "ifcopenshell_lazy_loading_test.ifc";
    {
        std::ofstream out(path);
        out << reference_resolution_spf;
    }
    check_lazy_matches_strict(path.string());
    std::filesystem::remove(path);
}

TEST_CASE("Lazy loading passes over a stray keyword like the full parser and falls back on what the index pass rejects", "[ifcparse]") {
    const auto path = std::filesystem::temp_directory_path() / "ifcopenshell_lazy_fallback_test.ifc";
    {
        std::ofstream out(path);
        // A stray keyword between instances: the shared header loop slides past it.
        std::string spf(reference_resolution_spf);
        spf.replace(spf.find("#8=IFCWALL"), 0, "STRAY;\n");
        out << spf;
    }
    check_lazy_matches_strict(path.string());
    {
        std::ofstream out(path);
        // A semicolon inside an attribute list is not something the index pass tracks; the full parser takes over.
        std::string spf(reference_resolution_spf);
        spf.replace(spf.find("(#1,#2,#3)"), 10, "(#1;#2,#3)");
        out << spf;
    }
    ifcopenshell::file lazy(ifcopenshell::uninitialized_tag{});
    lazy.lazy_loading(true);
    lazy.initialize(path.string());
    std::filesystem::remove(path);
    CHECK_FALSE(lazy.lazy_loading());
    CHECK(lazy.instance_by_id(8));
}

TEST_CASE("Paged and lazy parsing yield the same instances, attributes, inverses and GlobalIds as in-memory parsing, comments in DATA included", "[ifcparse]") {
    // A file of some size made by repeating the fixture's DATA section under
    // new names, with a comment and a string holding '/*' between the copies.
    const std::string fixture = std::string(IFCOPENSHELL_TEST_FIXTURES) + "/ColumnPSetsOfSets.ifc";
    std::string source;
    {
        std::ifstream in(fixture, std::ios::binary);
        source.assign(std::istreambuf_iterator<char>(in), std::istreambuf_iterator<char>());
    }
    const size_t data_begin = source.find("\nDATA;") + 6;
    const size_t data_end = source.find("\nENDSEC", data_begin);
    const std::string data = source.substr(data_begin, data_end - data_begin);
    // Renumber "#N" to "#N+offset" per copy; every name and reference is offset consistently.
    const auto renumber = [](const std::string& block, uint32_t offset) {
        std::string out;
        out.reserve(block.size() + block.size() / 4);
        for (size_t i = 0; i < block.size(); ++i) {
            if (block[i] == '#' && i + 1 < block.size() && isdigit((unsigned char)block[i + 1])) {
                size_t j = i + 1;
                uint32_t name = 0;
                while (j < block.size() && isdigit((unsigned char)block[j])) {
                    name = name * 10 + (uint32_t)(block[j++] - '0');
                }
                out += "#" + std::to_string(name + offset);
                i = j - 1;
            } else {
                out += block[i];
            }
        }
        return out;
    };
    std::string big = source.substr(0, data_begin);
    uint32_t offset = 0;
    while (big.size() < (12u << 20)) {
        big += renumber(data, offset);
        big += "\n/* a comment between instances\n#1=NOT AN INSTANCE\n*/\n#" + std::to_string(offset + 999999) + "=IFCLABEL('/* not a comment');\n";
        offset += 1000000;
    }
    big += source.substr(data_end);
    const auto path = std::filesystem::temp_directory_path() / "ifcopenshell_paged_parse_test.ifc";
    struct fixture_cleanup {
        std::filesystem::path path;
        ~fixture_cleanup() {
            std::error_code ignored;
            std::filesystem::remove(path, ignored);
        }
    } cleanup{path};
    {
        std::ofstream out(path, std::ios::binary);
        out << big;
    }

    ifcopenshell::file serial(ifcopenshell::uninitialized_tag{});
    REQUIRE(serial.initialize(path.string()));
    // The same file through the paged reader, and lazily.
    ifcopenshell::file paged(ifcopenshell::uninitialized_tag{});
    paged.paged_reading(true);
    REQUIRE(paged.initialize(path.string()));
    ifcopenshell::file lazy(ifcopenshell::uninitialized_tag{});
    lazy.lazy_loading(true);
    REQUIRE(lazy.initialize(path.string()));
    REQUIRE(lazy.lazy_loading());
#ifndef _WIN32
    std::filesystem::remove(path);
#endif

    size_t count = 0;
    for (auto it = serial.begin(); it != serial.end(); ++it) {
        const express::base a = it->second;
        std::ostringstream sa;
        a.to_string(sa);
        for (ifcopenshell::file* other : {&paged, &lazy}) {
            const express::base c = other->instance_by_id((int)a.id());
            REQUIRE(c);
            std::ostringstream sc;
            c.to_string(sc);
            REQUIRE(sc.str() == sa.str());
            REQUIRE(other->instances_by_reference((int)a.id()).size() == serial.instances_by_reference((int)a.id()).size());
        }
        ++count;
    }
    size_t paged_count = 0;
    for (auto it = paged.begin(); it != paged.end(); ++it) {
        ++paged_count;
    }
    CHECK(paged_count == count);
    CHECK(count > 5000);
    CHECK(paged.get_max_id() == serial.get_max_id());
    CHECK(lazy.get_max_id() == serial.get_max_id());
    for (const auto& rooted : serial.instances_by_type("IfcRoot")) {
        const std::string guid = rooted.get_attribute_value(0);
        REQUIRE(paged.instance_by_guid(guid).id() == serial.instance_by_guid(guid).id());
        REQUIRE(lazy.instance_by_guid(guid).id() == serial.instance_by_guid(guid).id());
    }
}

TEST_CASE("Type lists stay sorted by id across creation and removal", "[ifcparse]") {
    ifcopenshell::file file(ifcopenshell::schema_by_name("IFC4"));
    const auto* point_declaration = file.schema()->declaration_by_name("IfcCartesianPoint");
    const auto* direction_declaration = file.schema()->declaration_by_name("IfcDirection");
    const auto ids_of_type = [&file](const ifcopenshell::declaration* declaration) {
        std::vector<int> ids;
        for (const auto& instance : file.instances_by_type_excl_subtypes(declaration)) {
            ids.push_back(instance.id());
        }
        return ids;
    };
    const auto has_type = [&file](const ifcopenshell::declaration* declaration) {
        return std::find(file.types_begin(), file.types_end(), declaration) != file.types_end();
    };

    std::vector<express::base> points;
    for (int i = 0; i < 20; ++i) {
        points.push_back(file.create(point_declaration));
    }
    auto direction = file.create(direction_declaration);
    auto ids = ids_of_type(point_declaration);
    REQUIRE(ids.size() == 20);
    CHECK(std::is_sorted(ids.begin(), ids.end()));

    // Removing from the front, middle and back keeps the rest sorted, and a
    // read afterwards sees none of the removed instances.
    file.remove_entity(points[3]);
    file.remove_entity(points[0]);
    file.remove_entity(points[19]);
    std::vector<int> expected;
    for (int i = 1; i < 19; ++i) {
        if (i != 3) {
            expected.push_back(points[(size_t)i].id());
        }
    }
    CHECK(ids_of_type(point_declaration) == expected);

    // An instance created with an explicit id below the others is inserted
    // in id order, not appended; a reused id names only the new instance.
    const int reused_id = points[5].id();
    file.remove_entity(points[5]);
    auto replacement = file.create(point_declaration, reused_id);
    ids = ids_of_type(point_declaration);
    CHECK(std::is_sorted(ids.begin(), ids.end()));
    CHECK(std::count(ids.begin(), ids.end(), reused_id) == 1);
    CHECK(ids.size() == expected.size());

    // Batched removal of everything that is left of the type drops the type.
    file.batch();
    for (int i = 1; i < 19; ++i) {
        if (i != 3 && i != 5) {
            file.remove_entity(points[(size_t)i]);
        }
    }
    file.remove_entity(replacement);
    file.unbatch();
    CHECK(ids_of_type(point_declaration).empty());
    CHECK(!has_type(point_declaration));
    CHECK(ids_of_type(direction_declaration) == std::vector<int>{(int)direction.id()});
}

TEST_CASE("A file loaded out of id order lists each type in id order", "[ifcparse]") {
    // Instances written in descending id order.
    const std::string contents =
        "ISO-10303-21;\nHEADER;\nFILE_DESCRIPTION((''),'2;1');\nFILE_NAME('','',(''),(''),'','','');\nFILE_SCHEMA(('IFC4'));\nENDSEC;\nDATA;\n"
        "#5=IFCCARTESIANPOINT((0.,0.,0.));\n#3=IFCCARTESIANPOINT((1.,0.,0.));\n#9=IFCDIRECTION((1.,0.,0.));\n#1=IFCCARTESIANPOINT((2.,0.,0.));\n"
        "ENDSEC;\nEND-ISO-10303-21;\n";
    ifcopenshell::logger log;
    std::istringstream input(contents);
    ifcopenshell::file file(input, (int)contents.size(), log);
    REQUIRE(file.good());
    std::vector<int> ids;
    for (const auto& instance : file.instances_by_type_excl_subtypes(file.schema()->declaration_by_name("IfcCartesianPoint"))) {
        ids.push_back(instance.id());
    }
    CHECK(ids == std::vector<int>{1, 3, 5});
}

TEST_CASE("Instance handles only convert to bool explicitly", "[ifcparse][handles]") {
    // An implicit conversion lets C++20 synthesise <=> from bool <=> bool,
    // so std::pair<express::base, ...> keys would order by null-ness alone.
    CHECK_FALSE(std::is_convertible_v<express::base, bool>);
    CHECK(std::is_constructible_v<bool, express::base>);
    const express::base null;
    CHECK_FALSE(null);
    CHECK(!null);
}

TEST_CASE("Null instance handles can be compared and used as ordered keys", "[ifcparse][handles]") {
    ifcopenshell::file file(ifcopenshell::schema_by_name("IFC4"));
    const auto* point_declaration = file.schema()->declaration_by_name("IfcCartesianPoint");
    const express::base a = file.create(point_declaration);
    const express::base b = file.create(point_declaration);
    const express::base a_copy = a;

    CHECK(express::base{} == express::base{});
    CHECK(express::base{} != a);
    CHECK(a == a_copy);
    CHECK(a != b);
    CHECK((a < b) != (b < a));
    CHECK_FALSE(express::base{} < express::base{});

    // The SVG serializer keys drawings on {null handle, drawing name}.
    std::map<std::pair<express::base, std::string>, int> drawings;
    drawings[{express::base{}, "Elevation A"}] = 1;
    drawings[{express::base{}, "Elevation B"}] = 2;
    drawings[{a, "Storey"}] = 3;
    drawings[{express::base{}, "Elevation A"}] += 10;
    CHECK(drawings.size() == 3);
    CHECK(drawings[{express::base{}, "Elevation A"}] == 11);
}

TEST_CASE("Null instance handles can be hashed", "[ifcparse][handles]") {
    ifcopenshell::file file(ifcopenshell::schema_by_name("IFC4"));
    const express::base a = file.create(file.schema()->declaration_by_name("IfcCartesianPoint"));
    const express::base a_copy = a;

    CHECK(std::hash<express::base>{}(a) == std::hash<express::base>{}(a_copy));
    CHECK(boost::hash<express::base>{}(a) == boost::hash<express::base>{}(a_copy));

    // These hashes are noexcept, so an exception from a null handle terminates.
    std::unordered_set<express::base> handles{express::base{}, a, a_copy, express::base{}};
    CHECK(handles.size() == 2);
    CHECK(handles.count(express::base{}) == 1);
    CHECK(boost::hash<express::base>{}(express::base{}) == std::hash<express::base>{}(express::base{}));

#ifdef IFOPSH_SAFE_INSTANCE
    file.remove_entity(a);
    REQUIRE_FALSE(a_copy);
    CHECK(a == a_copy);
    CHECK(std::hash<express::base>{}(a) == std::hash<express::base>{}(a_copy));
#endif
}

namespace {
// Writes each value as the only coordinate of an IfcCartesianPoint and
// returns the REAL token the serializer produced for it.
std::vector<std::string> written_reals(const std::vector<double>& values) {
    ifcopenshell::file file(ifcopenshell::schema_by_name("IFC4"));
    const auto* point_declaration = file.schema()->declaration_by_name("IfcCartesianPoint");
    std::vector<std::string> reals;
    reals.reserve(values.size());
    for (const double value : values) {
        auto point = file.create(point_declaration);
        point.set_attribute_value(0, std::vector<double>{value});
        std::ostringstream out;
        point.to_string(out);
        const std::string text = out.str();
        const auto begin = text.find("((") + 2;
        reals.push_back(text.substr(begin, text.find("))", begin) - begin));
    }
    return reals;
}
} // namespace

TEST_CASE("REALs are written in their shortest round-trip form", "[ifcparse][real]") {
    const std::vector<std::pair<double, std::string>> cases{
        {0.0, "0."},
        {-0.0, "-0."},
        {1.0, "1."},
        {-17.5, "-17.5"},
        {0.1, "0.1"},
        {1.0 / 3.0, "0.3333333333333333"},
        {0.0174532925199433, "0.0174532925199433"},
        {123456.0, "123456."},
        {1e-5, "1.E-05"},
        {1e16, "1.E+16"},
        {1e300, "1.E+300"},
        {5e-324, "5.E-324"},
        {2.2250738585072014e-308, "2.2250738585072014E-308"},
        {std::ldexp(1.0, -1017), "7.1202363472230444E-307"},
        {1234.5678901234567, "1234.5678901234567"},
    };
    std::vector<double> values;
    for (const auto& c : cases) {
        values.push_back(c.first);
    }
    const auto reals = written_reals(values);
    REQUIRE(reals.size() == cases.size());
    for (size_t i = 0; i < cases.size(); ++i) {
        CHECK(reals[i] == cases[i].second);
    }
}

TEST_CASE("Every written REAL reads back as the same double", "[ifcparse][real]") {
    // Powers of two sit on a binade boundary where the shortest round-trip
    // digit string is not always printf's correctly rounded value of the same
    // length, so they are checked exhaustively; random bit patterns cover the rest.
    std::vector<double> values;
    for (int exponent = -1074; exponent <= 1023; ++exponent) {
        values.push_back(std::ldexp(1.0, exponent));
        values.push_back(-std::ldexp(1.0, exponent));
    }
    std::mt19937_64 rng(10342);
    while (values.size() < 24000) {
        const uint64_t bits = rng();
        double value;
        std::memcpy(&value, &bits, sizeof(value));
        if (std::isfinite(value)) {
            values.push_back(value);
        }
    }
    const auto reals = written_reals(values);
    REQUIRE(reals.size() == values.size());
    size_t mismatches = 0;
    std::string first_mismatch;
    for (size_t i = 0; i < values.size(); ++i) {
        if (std::strtod(reals[i].c_str(), nullptr) != values[i]) {
            if (mismatches++ == 0) {
                first_mismatch = reals[i];
            }
        }
    }
    INFO("first REAL that does not read back: " << first_mismatch);
    CHECK(mismatches == 0);
}

TEST_CASE("BINARY values skip the unused bits of their first hex digit", "[ifcparse][binary]") {
    std::string contents =
        "ISO-10303-21;HEADER;FILE_DESCRIPTION((''),'2;1');"
        "FILE_NAME('','',(''),(''),'','','');FILE_SCHEMA(('IFC4'));ENDSEC;DATA;"
        "#1=IFCBLOBTEXTURE(.T.,.T.,$,$,$,'PNG',\"22D\");"
        "#2=IFCBLOBTEXTURE(.T.,.T.,$,$,$,'PNG',\"31\");"
        "#3=IFCBLOBTEXTURE(.T.,.T.,$,$,$,'PNG',\"15\");"
        "#4=IFCBLOBTEXTURE(.T.,.T.,$,$,$,'PNG',\"0AB\");"
        "ENDSEC;END-ISO-10303-21;";
    ifcopenshell::file file((void*)contents.data(), (int)contents.size());
    REQUIRE(file.good());
    const std::vector<std::pair<int, std::string>> expected{{1, "101101"}, {2, "1"}, {3, "101"}, {4, "10101011"}};
    for (const auto& e : expected) {
        const boost::dynamic_bitset<> bits = file.instance_by_id(e.first).get_attribute_value(6);
        CHECK(bits == boost::dynamic_bitset<>(e.second));
    }
}

TEST_CASE("Every written BINARY reads back as the same bits", "[ifcparse][binary]") {
    std::vector<boost::dynamic_bitset<>> values;
    for (size_t length = 1; length <= 12; ++length) {
        for (unsigned long value = 0; value < (1ul << length); ++value) {
            values.emplace_back(length, value);
        }
    }
    std::string written;
    {
        ifcopenshell::file file(ifcopenshell::schema_by_name("IFC4"));
        const auto* declaration = file.schema()->declaration_by_name("IfcBlobTexture");
        for (const auto& value : values) {
            auto texture = file.create(declaration);
            texture.set_attribute_value(0, true);
            texture.set_attribute_value(1, true);
            texture.set_attribute_value(5, std::string("PNG"));
            texture.set_attribute_value(6, value);
        }
        std::ostringstream out;
        out << file;
        written = out.str();
    }
    ifcopenshell::file file((void*)written.data(), (int)written.size());
    REQUIRE(file.good());
    const auto textures = file.instances_by_type("IfcBlobTexture");
    REQUIRE(textures.size() == values.size());
    size_t mismatches = 0;
    for (size_t i = 0; i < values.size(); ++i) {
        const boost::dynamic_bitset<> bits = textures[i].get_attribute_value(6);
        mismatches += bits != values[i];
    }
    CHECK(mismatches == 0);
}
