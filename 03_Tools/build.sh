#!/bin/bash
# Build only. Does not enable services, power motors or call any APIs.
set -euo pipefail
cd "$(dirname "$0")/.."
cmake -S 01_Body -B 01_Body/build -DCMAKE_BUILD_TYPE=Debug
cmake --build 01_Body/build -j2
ctest --test-dir 01_Body/build --output-on-failure
g++ -std=c++20 -O2 -Wall -I01_Body/include 02_Dashboard/head.cpp \
  01_Body/build/libkino_body_lib.a -pthread -o 02_Dashboard/head
