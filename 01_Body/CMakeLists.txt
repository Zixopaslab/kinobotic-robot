cmake_minimum_required(VERSION 3.16)

project(kino_body VERSION 0.1.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

find_package(Threads REQUIRED)

add_library(kino_body_lib
    src/body/HeadController.cpp
    src/camera/CameraRecorder.cpp
    src/core/Logger.cpp
    src/servo/DryRunServoBus.cpp
    src/servo/Pca9685ServoBus.cpp
    src/servo/Servo.cpp
)

target_include_directories(kino_body_lib PUBLIC include)
target_link_libraries(kino_body_lib PUBLIC Threads::Threads)

if(CMAKE_CXX_COMPILER_ID MATCHES "Clang|GNU")
    target_compile_options(kino_body_lib PRIVATE -Wall -Wextra -Wpedantic)
endif()

add_executable(kino_body src/main.cpp)
target_link_libraries(kino_body PRIVATE kino_body_lib)

include(CTest)

if(BUILD_TESTING)
    add_executable(kino_body_tests tests/ServoTests.cpp)
    target_link_libraries(kino_body_tests PRIVATE kino_body_lib)
    add_test(NAME kino_body_tests COMMAND kino_body_tests)
endif()
