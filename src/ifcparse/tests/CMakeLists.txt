# This file was generated with the assistance of an AI coding tool.
if("4" IN_LIST SCHEMA_VERSIONS) # @todo allow tests to run on other schemas as well

    add_executable(test_ifcopenshell_parse
        test_ifcopenshell_parse.cpp
    )
    target_compile_definitions(test_ifcopenshell_parse PRIVATE
        IFCOPENSHELL_TEST_FIXTURES="${CMAKE_CURRENT_SOURCE_DIR}/../../ifcopenshell-python/test/fixtures"
    )
    target_link_libraries(test_ifcopenshell_parse PRIVATE Catch2::Catch2WithMain IfcParse)
    if(USE_JSON_SCHEMA_METADATA)
        target_sources(test_ifcopenshell_parse PRIVATE test_schema_json.cpp)
        target_compile_definitions(test_ifcopenshell_parse PRIVATE
            IFCOPENSHELL_TEST_SCHEMA_JSON_DIR="${CMAKE_CURRENT_SOURCE_DIR}/../schemas")
    endif()
    add_dependencies(test_ifcopenshell_parse parse_schema_ifc4)
    catch_discover_tests(test_ifcopenshell_parse
        DL_PATHS
            $<TARGET_FILE_DIR:Catch2::Catch2>
            $<TARGET_FILE_DIR:Catch2::Catch2WithMain>
            $<TARGET_FILE_DIR:IfcParse>
            $<TARGET_FILE_DIR:plugin>
    )

endif()
