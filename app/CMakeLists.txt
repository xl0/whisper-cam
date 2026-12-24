# SPDX-License-Identifier: MIT
cmake_minimum_required(VERSION 3.20)
project(wcam_app CXX)
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
if(NOT CMAKE_BUILD_TYPE)
    set(CMAKE_BUILD_TYPE Release)
endif()
option(WCAM_SERVICE "build wcamd (needs the engine: Vulkan, SDL2, libturbojpeg)" ON)
option(WCAM_CLI "build wcamctl (needs libpng)" ON)
option(WCAM_QT "build the screen, wcam-ui (needs Qt 6.8, libturbojpeg)" OFF)
option(WCAM_WEB "build wcam-web, the phone page (needs libpng)" ${WCAM_CLI})
add_compile_options(-Wall -Wextra -Wno-missing-field-initializers)
enable_testing()

add_library(ui_core STATIC ui-core/ui.cpp ui-core/qr.cpp)        # no window library; the Qt view links this
target_include_directories(ui_core PUBLIC ui-core)

add_executable(ui_test ui-core/test.cpp)
target_link_libraries(ui_test PRIVATE ui_core)
add_test(NAME ui COMMAND ui_test)

if(WCAM_CLI)
    find_package(PNG REQUIRED)
    add_executable(wcamctl cli/wcamctl.cpp cli/render.cpp)
    target_link_libraries(wcamctl PRIVATE ui_core PNG::PNG)
endif()
if(WCAM_WEB)
    find_package(PNG REQUIRED)
    # the page's files, as strings in the binary: index_html, page_js, page_css
    set(PAGE "")
    foreach(file index.html page.js page.css)
        file(READ web/${file} text)
        string(MAKE_C_IDENTIFIER ${file} name)
        string(APPEND PAGE "static const char ${name}[] = R\"PAGE(${text})PAGE\";\n")
        set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS ${CMAKE_CURRENT_SOURCE_DIR}/web/${file})
    endforeach()
    file(CONFIGURE OUTPUT web/page.h CONTENT "${PAGE}" @ONLY)
    # ui-core's sources and not the library, so that the second build is sanitized all through
    set(WEB_SOURCES web/wcam-web.cpp cli/render.cpp service/store.cpp ui-core/ui.cpp ui-core/qr.cpp)
    foreach(web wcam-web wcam-web-asan)                     # -asan: what the tests attack
        add_executable(${web} ${WEB_SOURCES})
        target_include_directories(${web} PRIVATE ui-core cli service ${CMAKE_CURRENT_BINARY_DIR}/web)
        target_link_libraries(${web} PRIVATE PNG::PNG)
    endforeach()
    target_compile_options(wcam-web-asan PRIVATE -g -fsanitize=address,undefined -fno-sanitize-recover=all)
    target_link_options(wcam-web-asan PRIVATE -fsanitize=address,undefined)
endif()
if(WCAM_QT)
    add_subdirectory(qt)
endif()

if(WCAM_SERVICE)
    # host/ builds only as a top project (it finds its shaders from CMAKE_SOURCE_DIR): build it as one
    set(HOST_BUILD ${CMAKE_BINARY_DIR}/host)
    include(ExternalProject)
    ExternalProject_Add(host
        SOURCE_DIR ${CMAKE_CURRENT_SOURCE_DIR}/../host
        BINARY_DIR ${HOST_BUILD}
        CMAKE_ARGS -DWCAM_VIEWER=OFF -DCMAKE_BUILD_TYPE=Release
        BUILD_COMMAND ${CMAKE_COMMAND} --build . --parallel 2 --target wcam_engine
        BUILD_ALWAYS TRUE
        BUILD_BYPRODUCTS ${HOST_BUILD}/libwcam_engine.a
        INSTALL_COMMAND "")
    find_package(Vulkan REQUIRED)
    find_package(OpenMP REQUIRED)
    find_package(Threads REQUIRED)
    find_package(SDL2 REQUIRED)
    find_library(TURBOJPEG turbojpeg REQUIRED)
    add_executable(wcamd service/wcamd.cpp service/camera.cpp service/player.cpp service/store.cpp)
    add_dependencies(wcamd host)
    target_include_directories(wcamd PRIVATE ui-core ../host/src/engine ${SDL2_INCLUDE_DIRS})
    target_link_libraries(wcamd PRIVATE ${HOST_BUILD}/libwcam_engine.a Vulkan::Vulkan OpenMP::OpenMP_CXX
        Threads::Threads ${SDL2_LIBRARIES} ${TURBOJPEG})
    target_compile_definitions(wcamd PRIVATE WCAM_ARRAY="${CMAKE_CURRENT_SOURCE_DIR}/../docs/array-208.csv")
    find_program(PYTHON python3)        # the one on PATH: it must have numpy and matplotlib
    add_test(NAME e2e COMMAND ${PYTHON} ${CMAKE_CURRENT_SOURCE_DIR}/test_e2e.py ${CMAKE_BINARY_DIR})
    if(WCAM_WEB AND WCAM_CLI)
        add_test(NAME web COMMAND ${PYTHON} ${CMAKE_CURRENT_SOURCE_DIR}/test_web.py ${CMAKE_BINARY_DIR})
    endif()
endif()
