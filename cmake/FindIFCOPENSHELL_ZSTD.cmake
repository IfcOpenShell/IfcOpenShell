# The module named is `FindIFCOPENSHELL_ZSTD`, though actual zstd package is `zstd`,
# to avoid conflicts with other `Findzstd.cmake` modules - e.g. `RocksDBConfig.cmake` is relying on one.
#
# Output targets:
# - `IFCOPENSHELL_ZSTD`
#
# Known distribution that miss zstd cmake configs:
# - Fedora 43 (EOL Dec 2027)

set(IFCOPENSHELL_ZSTD_FOUND TRUE)
if(TARGET IFCOPENSHELL_ZSTD)
  return()
endif()

# 1.5.5 is the version shipped with Ubuntu 24.04.
# Not referencing the zstd/RocksDB versions from 22.04 as they lack CMake configs.
set(ZSTD_MIN_VERSION 1.5.5)

find_package(zstd CONFIG QUIET)
if(zstd_FOUND)
  message(STATUS "zstd: found at '${zstd_DIR}'.")
  # Same exact-major-version caveat as for RocksDB, so using `check_min_version`.
  check_min_version(zstd "${zstd_VERSION}" "${ZSTD_MIN_VERSION}")
  if(TARGET zstd::libzstd_shared)
    set(zstd_target "zstd::libzstd_shared")
  else()
    set(zstd_target "zstd::libzstd_static")
  endif()
else()
  find_package(PkgConfig REQUIRED)
  pkg_check_modules(ZSTD REQUIRED IMPORTED_TARGET libzstd>=${ZSTD_MIN_VERSION})
  set(zstd_target "PkgConfig::ZSTD")
endif()

add_library(IFCOPENSHELL_ZSTD INTERFACE)
target_link_libraries(IFCOPENSHELL_ZSTD INTERFACE ${zstd_target})
install(TARGETS IFCOPENSHELL_ZSTD EXPORT ${IFCOPENSHELL_EXPORT_TARGETS})
