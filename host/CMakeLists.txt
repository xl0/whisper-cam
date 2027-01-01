# SPDX-License-Identifier: MIT
cmake_minimum_required(VERSION 3.20)
project(wcam CXX)
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
if(NOT CMAKE_BUILD_TYPE)
    set(CMAKE_BUILD_TYPE Release)
endif()
option(WCAM_NATIVE "optimise for this machine's CPU" ON)
option(WCAM_VIEWER "build the SDL2 viewer" ON)

find_package(Vulkan REQUIRED)
find_package(OpenMP REQUIRED)
find_package(Threads REQUIRED)
find_program(GLSLANG glslangValidator REQUIRED)

set(SPV)
function(shader name source width)
    set(out ${CMAKE_BINARY_DIR}/shaders/${name}${width}.h)
    set(defs)
    if(width EQUAL 16)
        set(defs -DFP16)
    endif()
    add_custom_command(OUTPUT ${out}
        COMMAND ${GLSLANG} --target-env vulkan1.2 ${defs} --vn ${name}${width} -o ${out}
                ${CMAKE_SOURCE_DIR}/shaders/${source}.comp
        DEPENDS shaders/${source}.comp shaders/common.glsl shaders/sum.glsl VERBATIM)
    set(SPV ${SPV} ${out} PARENT_SCOPE)
endfunction()
foreach(name direct blocks combine)
    shader(${name} ${name} 32)
    shader(${name} ${name} 16)
endforeach()
shader(resample resample 32)

find_package(PkgConfig)
if(PKG_CONFIG_FOUND)
    pkg_check_modules(USB IMPORTED_TARGET libusb-1.0)     # the small board at USB; left out if not there
endif()

add_library(wcam_engine STATIC
    src/engine/engine.cpp src/engine/beam.cpp src/engine/dsp.cpp src/engine/array.cpp
    src/engine/vk.cpp src/engine/listen.cpp src/engine/sources.cpp src/engine/platform_linux.cpp ${SPV})
target_include_directories(wcam_engine PUBLIC src/engine PRIVATE ${CMAKE_BINARY_DIR}/shaders)
target_link_libraries(wcam_engine PRIVATE Vulkan::Vulkan OpenMP::OpenMP_CXX Threads::Threads)
target_compile_options(wcam_engine PRIVATE -O3 -ffp-contract=fast -fno-math-errno -Wall -Wextra
    -Wno-missing-field-initializers)
if(USB_FOUND)
    target_sources(wcam_engine PRIVATE src/engine/usb.cpp)
    target_link_libraries(wcam_engine PRIVATE PkgConfig::USB)
    target_compile_definitions(wcam_engine PUBLIC WCAM_USB)
    add_library(fakeusb SHARED EXCLUDE_FROM_ALL fakeusb.cpp)      # for test.py
    target_include_directories(fakeusb PRIVATE src/engine ${USB_INCLUDE_DIRS})
else()
    message(STATUS "libusb-1.0 not found: without the small board at USB")
endif()
if(WCAM_NATIVE)
    target_compile_options(wcam_engine PRIVATE -march=native)
endif()

add_executable(wcam src/app/main.cpp)
target_link_libraries(wcam PRIVATE wcam_engine)
target_compile_definitions(wcam PRIVATE WCAM_ARRAYS="${CMAKE_SOURCE_DIR}/../docs/array-")
target_compile_options(wcam PRIVATE -Wall -Wextra -Wno-missing-field-initializers)
if(WCAM_VIEWER)
    find_package(SDL2 REQUIRED)
    target_sources(wcam PRIVATE src/app/view.cpp src/app/camera.cpp)
    target_include_directories(wcam PRIVATE ${SDL2_INCLUDE_DIRS})
    target_link_libraries(wcam PRIVATE ${SDL2_LIBRARIES})
    target_compile_definitions(wcam PRIVATE WCAM_VIEWER)
endif()
