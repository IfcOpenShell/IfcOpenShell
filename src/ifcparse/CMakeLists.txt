file(GLOB IFCPARSE_H_FILES_ALL CONFIGURE_DEPENDS *.h)
file(GLOB IFCPARSE_CPP_FILES_ALL CONFIGURE_DEPENDS *.cpp)

foreach(file ${IFCPARSE_H_FILES_ALL})
    get_filename_component(filename "${file}" NAME)
    list(APPEND IFCPARSE_H_FILES "${file}")
endforeach()

foreach(file ${IFCPARSE_CPP_FILES_ALL})
    get_filename_component(filename "${file}" NAME)
    list(APPEND IFCPARSE_CPP_FILES "${file}")
endforeach()

list(REMOVE_ITEM IFCPARSE_CPP_FILES
    ${CMAKE_CURRENT_SOURCE_DIR}/schema_plugin.cpp
    ${CMAKE_CURRENT_SOURCE_DIR}/schema_json.cpp
    ${CMAKE_CURRENT_SOURCE_DIR}/alignment_helper.cpp
)

if(NOT USE_JSON_SCHEMA_METADATA)
    list(REMOVE_ITEM IFCPARSE_CPP_FILES ${CMAKE_CURRENT_SOURCE_DIR}/schema_json_reader.cpp)
endif()

foreach(schema ${SCHEMA_VERSIONS})
    list(APPEND IFCPARSE_SCHEMA_H_FILES
        schemas/Ifc${schema}.h
        schemas/Ifc${schema}-definitions.h
    )
endforeach()

list(APPEND IFCPARSE_SCHEMA_H_FILES
    schemas/Header_section_schema.h
)
list(APPEND IFCPARSE_CPP_FILES
    schemas/Header_section_schema.cpp
)
if(USE_JSON_SCHEMA_METADATA)
    list(APPEND IFCPARSE_CPP_FILES schema_json.cpp)
    # Keep the built-in adapter's schema macros off the rest of IfcParse and
    # its WASM import interface. Plugins supply their own target definitions.
    set_source_files_properties(schema_json.cpp PROPERTIES COMPILE_DEFINITIONS
        "$<$<STREQUAL:$<TARGET_PROPERTY:NAME>,IfcParse>:IfcSchema=Header_section_schema>;$<$<STREQUAL:$<TARGET_PROPERTY:NAME>,IfcParse>:IfcSchema_UPPER=HEADER_SECTION_SCHEMA>")
else()
    list(APPEND IFCPARSE_CPP_FILES schemas/Header_section_schema-schema.cpp)
endif()

set(IFCPARSE_FILES ${IFCPARSE_CPP_FILES} ${IFCPARSE_H_FILES} ${IFCPARSE_SCHEMA_H_FILES})

add_library(IfcParse ${IFCPARSE_FILES})
if(USE_JSON_SCHEMA_METADATA)
    target_link_libraries(IfcParse PRIVATE nlohmann_json::nlohmann_json)
endif()
set_target_properties(IfcParse PROPERTIES
        OUTPUT_NAME "ifcopenshell_parse"
)
target_include_directories(IfcParse PUBLIC
    $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/..>
    $<INSTALL_INTERFACE:${CMAKE_INSTALL_INCLUDEDIR}>
)

if((NOT WIN32) AND BUILD_SHARED_LIBS AND NOT WASM_BUILD AND NOT CREATE_BUNDLE AND NOT CMAKE_INSTALL_RPATH AND COMMAND SET_INSTALL_SELF_RPATH)
    SET_INSTALL_SELF_RPATH(IfcParse)
endif()
target_compile_definitions(IfcParse PUBLIC ${SCHEMA_DEFINITIONS})
if(USE_MMAP)
    target_compile_definitions(IfcParse PUBLIC USE_MMAP)
endif()
if(WITH_ROCKSDB)
    target_compile_definitions(IfcParse PUBLIC IFOPSH_WITH_ROCKSDB)
    set(SWIG_DEFINES ${SWIG_DEFINES} -DIFOPSH_WITH_ROCKSDB PARENT_SCOPE)
endif()
set_target_properties(IfcParse PROPERTIES COMPILE_FLAGS -DIFC_PARSE_EXPORTS)
if (NOT CREATE_BUNDLE)
    set_target_properties(IfcParse PROPERTIES VERSION "${PROJECT_VERSION}" SOVERSION "${PROJECT_VERSION_MAJOR}.${PROJECT_VERSION_MINOR}")
endif()
if(WASM_BUILD)
    # No Boost link libraries for wasm, but the headers are still needed.
    target_link_libraries(IfcParse PUBLIC plugin Boost::headers)
else()
    target_link_libraries(IfcParse PUBLIC plugin ${Boost_LIBRARIES})
endif()

if(WITH_ROCKSDB)
    target_link_libraries(IfcParse PUBLIC ${IFCOPENSHELL_ROCKSDB_TARGETS})
endif()

if(WASM_BUILD)
    ifcopenshell_wasm_define_main_import_target(IfcParse INTERFACE_LINK_LIBRARIES Boost::headers)
endif()

ifcopenshell_wasm_plugin_dependency(plugin_when_not_wasm)

# Keep data beside its owning module in build trees and native installations.
# An always-run copy target also handles JSON edits that require no relinking.
function(ifcopenshell_schema_json TARGET SCHEMA_NAME)
    set(schema_json "${CMAKE_CURRENT_SOURCE_DIR}/schemas/${SCHEMA_NAME}.json")
    set_property(TARGET ${TARGET} PROPERTY IFCOPENSHELL_PLUGIN_SCHEMA_JSON "${schema_json}")
    add_custom_target(${TARGET}_json
        COMMAND ${CMAKE_COMMAND} -E make_directory "$<TARGET_FILE_DIR:${TARGET}>"
        COMMAND ${CMAKE_COMMAND} -E copy_if_different "${schema_json}" "$<TARGET_FILE_DIR:${TARGET}>/${SCHEMA_NAME}.json"
        VERBATIM)
    add_dependencies(${TARGET} ${TARGET}_json)
    if(WIN32)
        set(destination "${CMAKE_INSTALL_BINDIR}")
    else()
        set(destination "${CMAKE_INSTALL_LIBDIR}")
    endif()
    install(FILES "${schema_json}" DESTINATION "${destination}")
endfunction()

if(USE_JSON_SCHEMA_METADATA)
    ifcopenshell_schema_json(IfcParse Header_section_schema)
    set(schema_json_files "${CMAKE_CURRENT_SOURCE_DIR}/schemas/Header_section_schema.json")
endif()

foreach(schema ${SCHEMA_VERSIONS})
    set(SCHEMA_PLUGIN_TARGET parse_schema_ifc${schema})
    set(SCHEMA_PLUGIN_SOURCES
        schema_plugin.cpp
        hierarchy_helper.i
        schemas/Ifc${schema}.cpp
    )
    if(USE_JSON_SCHEMA_METADATA)
        list(APPEND SCHEMA_PLUGIN_SOURCES schema_json.cpp)
    else()
        list(APPEND SCHEMA_PLUGIN_SOURCES schemas/Ifc${schema}-schema.cpp)
    endif()
    if(schema STREQUAL "4x3_add2")
        list(APPEND SCHEMA_PLUGIN_SOURCES alignment_helper.cpp)
    endif()

    add_library(${SCHEMA_PLUGIN_TARGET} SHARED ${SCHEMA_PLUGIN_SOURCES})
    string(TOUPPER "Ifc${schema}" schema_upper)
    target_compile_definitions(${SCHEMA_PLUGIN_TARGET} PRIVATE
        IFC_SCHEMA_EXPORTS
        BOOST_DLL_USE_STD_FS
        IfcSchema=Ifc${schema}
        IfcSchema_UPPER=${schema_upper}
    )
    set_target_properties(${SCHEMA_PLUGIN_TARGET} PROPERTIES
        OUTPUT_NAME "ifcopenshell_parse_schema_ifc${schema}"
    )
    ifcopenshell_plugin_target(${SCHEMA_PLUGIN_TARGET})
    if(USE_JSON_SCHEMA_METADATA)
        ifcopenshell_schema_json(${SCHEMA_PLUGIN_TARGET} Ifc${schema})
        list(APPEND schema_json_files "${CMAKE_CURRENT_SOURCE_DIR}/schemas/Ifc${schema}.json")
    endif()
    if(WASM_BUILD)
        ifcopenshell_wasm_configure_plugin_target(
            ${SCHEMA_PLUGIN_TARGET}
            KIND schema
            ID "ifc${schema}"
            SYMBOL_ID "ifc${schema}"
            EXPORT_SYMBOL "ifcopenshell_emscripten_register_schema_ifc${schema}"
        )
        ifcopenshell_wasm_plugin_link_options(${SCHEMA_PLUGIN_TARGET} ifcopenshell_register_schema_plugin_v1 EXPORT_DYNAMIC)
        ifcopenshell_wasm_plugin_target_link(${SCHEMA_PLUGIN_TARGET}
            MAIN_TARGETS IfcParse
            PRIVATE ${plugin_when_not_wasm}
        )
    else()
        ifcopenshell_wasm_plugin_target_link(${SCHEMA_PLUGIN_TARGET}
            MAIN_TARGETS IfcParse
            PRIVATE ${plugin_when_not_wasm}
        )
    endif()

    list(APPEND schema_libraries ${SCHEMA_PLUGIN_TARGET})
endforeach()

# CMake installation targets
install(FILES third_party/xxhash.LICENSE
    DESTINATION ${INCLUDEDIR}/ifcparse/third_party
)

install(FILES ${IFCPARSE_H_FILES}
    DESTINATION ${INCLUDEDIR}/ifcparse
)

install(FILES ${IFCPARSE_SCHEMA_H_FILES}
    DESTINATION ${INCLUDEDIR}/ifcparse/schemas
)

install(
    TARGETS IfcParse ${schema_libraries}
    EXPORT ${IFCOPENSHELL_EXPORT_TARGETS}
)

set(schema_libraries ${schema_libraries} PARENT_SCOPE)
set(schema_json_files ${schema_json_files} PARENT_SCOPE)
