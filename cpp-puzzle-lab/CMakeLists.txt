cmake_minimum_required(VERSION 3.16)
project(cpp_puzzle_lab LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
if(NOT CMAKE_BUILD_TYPE AND NOT CMAKE_CONFIGURATION_TYPES)
  set(CMAKE_BUILD_TYPE Release CACHE STRING "Build type" FORCE)
endif()

option(PUZZLE_SANITIZE "Build with AddressSanitizer + UndefinedBehaviorSanitizer" OFF)

add_library(puzzle_warnings INTERFACE)
if(MSVC)
  target_compile_options(puzzle_warnings INTERFACE /W4)
else()
  target_compile_options(puzzle_warnings INTERFACE -Wall -Wextra -Wpedantic -Wconversion -Wshadow)
endif()
if(PUZZLE_SANITIZE AND NOT MSVC)
  target_compile_options(puzzle_warnings INTERFACE -fsanitize=address,undefined -fno-omit-frame-pointer -g)
  target_link_options(puzzle_warnings INTERFACE -fsanitize=address,undefined)
endif()

add_library(puzzlelab INTERFACE)
target_include_directories(puzzlelab INTERFACE include)
target_link_libraries(puzzlelab INTERFACE puzzle_warnings)

set(PROBLEMS maze_escape toll_route score_ranges signal_groups vault_packing pair_budget first_slot)
foreach(p IN LISTS PROBLEMS)
  add_executable(${p} problems/${p}.cpp)
  target_link_libraries(${p} PRIVATE puzzlelab)
endforeach()

add_executable(test_lib tests/test_lib.cpp)
target_link_libraries(test_lib PRIVATE puzzlelab)

add_executable(puzzle_judge judge/judge.cpp)
target_link_libraries(puzzle_judge PRIVATE puzzle_warnings)

enable_testing()
add_test(NAME library_unit_tests COMMAND test_lib)
add_test(NAME local_judge COMMAND puzzle_judge ${CMAKE_CURRENT_SOURCE_DIR}/testdata $<TARGET_FILE_DIR:puzzle_judge>)
