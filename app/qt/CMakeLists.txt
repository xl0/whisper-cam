# SPDX-License-Identifier: MIT
# The screen: Qt 6.8 over ui_core. Built from ../CMakeLists.txt with -DWCAM_QT=ON; Qt is linked
# dynamically and only its LGPL modules are used.
find_package(Qt6 6.8 REQUIRED COMPONENTS Quick Multimedia Network OpenGL)
find_library(TURBOJPEG turbojpeg REQUIRED)
qt_standard_project_setup(REQUIRES 6.8)

qt_add_library(wcam_view STATIC)
qt_add_qml_module(wcam_view URI Wcam VERSION 1.0
    OUTPUT_DIRECTORY ${CMAKE_CURRENT_BINARY_DIR}/Wcam
    SOURCES view.cpp view.h report.cpp report.h video.cpp video.h
    QML_FILES Scene.qml Panel.qml Bezel.qml)
# the exporter reads clips as the service does
target_sources(wcam_view PRIVATE ../service/player.cpp ../service/store.cpp)
target_include_directories(wcam_view PUBLIC ${CMAKE_CURRENT_SOURCE_DIR} ${CMAKE_CURRENT_SOURCE_DIR}/../service)
target_link_libraries(wcam_view PUBLIC ui_core Qt6::Quick Qt6::Multimedia Qt6::Network PRIVATE ${TURBOJPEG})

qt_add_executable(wcam-ui main.cpp)
target_link_libraries(wcam-ui PRIVATE wcam_view wcam_viewplugin)

qt_add_executable(ui_qt_test test.cpp)
target_link_libraries(ui_qt_test PRIVATE wcam_view wcam_viewplugin Qt6::OpenGL ${TURBOJPEG})

# Qt is linked dynamically and finds its QML plugins at run time: nothing to import at link time.
set_target_properties(wcam-ui ui_qt_test PROPERTIES QT_QML_MODULE_NO_IMPORT_SCAN TRUE)
