cmake_minimum_required(VERSION 3.20)
project(cpp_puzzle_lab LANGUAGES CXX)

if(NOT UNIX)
  message(FATAL_ERROR "cpp-puzzle-lab needs a POSIX system (the judge uses fork/exec). On Windows, use WSL.")
endif()

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
if(NOT CMAKE_BUILD_TYPE AND NOT CMAKE_CONFIGURATION_TYPES)
  set(CMAKE_BUILD_TYPE Release CACHE STRING "Build type" FORCE)
endif()

option(PUZZLE_SANITIZE "Build with AddressSanitizer + UndefinedBehaviorSanitizer" OFF)
option(PUZZLE_WERROR "Treat compiler warnings as errors" ON)

add_library(puzzle_options INTERFACE)
target_compile_options(puzzle_options INTERFACE -Wall -Wextra -Wpedantic -Wconversion -Wsign-conversion -Wshadow)
if(PUZZLE_WERROR)
  target_compile_options(puzzle_options INTERFACE -Werror)
endif()
if(PUZZLE_SANITIZE)
  # Without -fno-sanitize-recover, UBSan prints a report and the program still exits 0.
  target_compile_options(puzzle_options INTERFACE
    -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer -g)
  target_link_options(puzzle_options INTERFACE -fsanitize=address,undefined)
endif()

add_library(puzzlelab INTERFACE)
target_include_directories(puzzlelab INTERFACE include)
target_link_libraries(puzzlelab INTERFACE puzzle_options)

set(PROBLEMS maze_escape toll_route score_ranges signal_groups vault_packing pair_budget first_slot)
foreach(problem IN LISTS PROBLEMS)
  add_executable(${problem} problems/${problem}.cpp)
  target_link_libraries(${problem} PRIVATE puzzlelab)
endforeach()

add_executable(puzzle_judge judge/judge.cpp)
target_link_libraries(puzzle_judge PRIVATE puzzle_options)

add_executable(test_lib tests/test_lib.cpp)
target_link_libraries(test_lib PRIVATE puzzlelab)
foreach(tool oracle make_limit_cases judge_stub)
  add_executable(${tool} tests/${tool}.cpp)
  target_link_libraries(${tool} PRIVATE puzzle_options)
endforeach()

enable_testing()
set(DATA ${CMAKE_CURRENT_SOURCE_DIR}/testdata)
set(LIMITS ${CMAKE_CURRENT_BINARY_DIR}/limit_cases)
set(BINARIES $<TARGET_FILE_DIR:puzzle_judge>)

add_test(NAME library_unit_tests COMMAND test_lib)
add_test(NAME expected_outputs_confirmed COMMAND oracle ${DATA})
add_test(NAME judge_self_test COMMAND ${CMAKE_COMMAND} -DJUDGE=$<TARGET_FILE:puzzle_judge>
  -DCASES=${CMAKE_CURRENT_SOURCE_DIR}/tests/judge_cases -DBINARIES=${BINARIES}
  -P ${CMAKE_CURRENT_SOURCE_DIR}/tests/check_judge.cmake)
add_test(NAME solutions COMMAND puzzle_judge ${DATA} ${BINARIES})
add_test(NAME make_limit_cases COMMAND make_limit_cases ${LIMITS})
add_test(NAME solutions_at_limits COMMAND puzzle_judge ${LIMITS} ${BINARIES})
set_tests_properties(make_limit_cases PROPERTIES FIXTURES_SETUP limits)
set_tests_properties(solutions_at_limits PROPERTIES FIXTURES_REQUIRED limits)
set_tests_properties(library_unit_tests expected_outputs_confirmed judge_self_test solutions make_limit_cases
  solutions_at_limits PROPERTIES TIMEOUT 300)
