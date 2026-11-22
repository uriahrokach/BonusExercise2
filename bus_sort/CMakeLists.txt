cmake_minimum_required(VERSION 3.28)
project(MovitEx2 C)

set(CMAKE_C_STANDARD 99)

add_executable(MovitEx2 c/main.c c/sort_bus_lines.c c/test_bus_lines.c)
