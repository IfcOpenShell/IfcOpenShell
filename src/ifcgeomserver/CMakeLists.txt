find_package(Boost REQUIRED)

file(GLOB CPP_FILES CONFIGURE_DEPENDS *.cpp)
set(SOURCE_FILES ${CPP_FILES})
add_executable(IfcGeomServer ${SOURCE_FILES})
target_link_libraries(IfcGeomServer IfcGeom ${OpenCASCADE_LIBRARIES})
if(WITH_OPENCASCADE)
    target_link_libraries(IfcGeomServer geometry_kernel_opencascade)
endif()
if(schema_libraries OR kernel_libraries OR mapping_libraries)
    add_dependencies(IfcGeomServer ${schema_libraries} ${kernel_libraries} ${mapping_libraries})
endif()

install(TARGETS IfcGeomServer EXPORT ${IFCOPENSHELL_EXPORT_TARGETS})
