cmake_minimum_required(VERSION 3.21)

project(SvgPlayground VERSION 0.1.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
set(CMAKE_AUTOMOC ON)

find_package(Qt6 6.5 REQUIRED COMPONENTS Widgets Svg)

add_library(svg-conversion STATIC
    src/rastertovector.cpp
    src/rastertovector.h
    src/vectortoraster.cpp
    src/vectortoraster.h
)

target_include_directories(svg-conversion PUBLIC src)
target_link_libraries(svg-conversion PUBLIC Qt6::Gui Qt6::Svg)

qt_add_executable(svg-playground
    src/main.cpp
    src/mainwindow.cpp
    src/mainwindow.h
    src/svgcanvas.cpp
    src/svgcanvas.h
)

target_link_libraries(svg-playground PRIVATE Qt6::Widgets Qt6::Svg svg-conversion)

set_target_properties(svg-playground PROPERTIES
    WIN32_EXECUTABLE TRUE
    MACOSX_BUNDLE TRUE
    MACOSX_BUNDLE_BUNDLE_NAME "SVG Playground"
    MACOSX_BUNDLE_GUI_IDENTIFIER "dev.svgplayground.app"
)

install(TARGETS svg-playground
    BUNDLE DESTINATION .
    RUNTIME DESTINATION bin
)

include(CTest)

if(BUILD_TESTING)
    find_package(GTest REQUIRED)
    include(GoogleTest)

    add_executable(svg-conversion-tests
        tests/conversion_tests.cpp
    )

    target_link_libraries(svg-conversion-tests PRIVATE
        GTest::gtest_main
        svg-conversion
    )

    gtest_discover_tests(svg-conversion-tests)
endif()
