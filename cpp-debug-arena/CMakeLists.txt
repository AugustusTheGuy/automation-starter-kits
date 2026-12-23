cmake_minimum_required(VERSION 3.20)
project(cpp_debug_arena LANGUAGES CXX)

if(NOT CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
  message(FATAL_ERROR "cpp-debug-arena needs GCC or Clang for its sanitizer builds")
endif()

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
if(NOT CMAKE_BUILD_TYPE AND NOT CMAKE_CONFIGURATION_TYPES)
  set(CMAKE_BUILD_TYPE Debug CACHE STRING "Build type" FORCE)
endif()

option(ARENA_WERROR "Treat compiler warnings as errors" ON)
set(ARENA_SANITIZER "none" CACHE STRING "none | address | thread")
set_property(CACHE ARENA_SANITIZER PROPERTY STRINGS none address thread)

add_library(arena_options INTERFACE)
target_compile_options(arena_options INTERFACE
  -Wall -Wextra -Wpedantic -Wconversion -Wsign-conversion -Wshadow -g -O1)
if(ARENA_WERROR)
  target_compile_options(arena_options INTERFACE -Werror)
endif()
if(ARENA_SANITIZER STREQUAL "address")
  target_compile_options(arena_options INTERFACE
    -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer)
  target_link_options(arena_options INTERFACE -fsanitize=address,undefined)
elseif(ARENA_SANITIZER STREQUAL "thread")
  target_compile_options(arena_options INTERFACE -fsanitize=thread -fno-omit-frame-pointer)
  target_link_options(arena_options INTERFACE -fsanitize=thread)
elseif(NOT ARENA_SANITIZER STREQUAL "none")
  message(FATAL_ERROR "ARENA_SANITIZER must be none, address or thread, not '${ARENA_SANITIZER}'")
endif()

find_package(Threads REQUIRED)
enable_testing()

# <case directory>:<ARENA_* macro that selects its checks in tests/test_case.cpp>
set(CASES
  01_off_by_one:SUM
  02_iterator_invalidation:ERASE
  03_signed_overflow:MID
  04_dangling_reference:LABEL
  05_data_race:RACE)

foreach(entry IN LISTS CASES)
  string(REPLACE ":" ";" parts "${entry}")
  list(GET parts 0 case)
  list(GET parts 1 macro)
  foreach(kind buggy fixed)
    add_executable(${case}_${kind} tests/test_case.cpp cases/${case}/${kind}.cpp)
    target_link_libraries(${case}_${kind} PRIVATE arena_options Threads::Threads)
    target_compile_definitions(${case}_${kind} PRIVATE ARENA_${macro})
  endforeach()
  add_test(NAME ${case}_fixed COMMAND ${case}_fixed)
  set_tests_properties(${case}_fixed PROPERTIES TIMEOUT 60)
endforeach()

# The compiler already sees bug 04. Keep that warning visible, but do not let it stop the build.
if(CMAKE_CXX_COMPILER_ID STREQUAL "GNU")
  target_compile_options(04_dangling_reference_buggy PRIVATE -Wno-error=return-local-addr)
else()
  target_compile_options(04_dangling_reference_buggy PRIVATE -Wno-error=return-stack-address)
endif()

# Asserts that a seeded bug is detected, with the diagnosis given as a regular expression.
function(expect_bug case pattern)
  add_test(NAME ${case}_buggy_caught COMMAND ${CMAKE_COMMAND}
    -DPROG=$<TARGET_FILE:${case}_buggy> "-DPATTERN=${pattern}"
    -P ${CMAKE_CURRENT_SOURCE_DIR}/tests/expect_bug.cmake)
endfunction()

if(ARENA_SANITIZER STREQUAL "address")
  expect_bug(01_off_by_one "AddressSanitizer: (heap-buffer|container)-overflow")
  expect_bug(02_iterator_invalidation "AddressSanitizer: (heap-buffer|container)-overflow")
  expect_bug(03_signed_overflow "runtime error: signed integer overflow")
  # GCC returns a null reference (UBSan); Clang returns the dead stack slot (ASan).
  expect_bug(04_dangling_reference
    "runtime error: reference binding to null pointer|AddressSanitizer: (stack-use-after|heap-use-after-free)")
elseif(ARENA_SANITIZER STREQUAL "thread")
  expect_bug(05_data_race "ThreadSanitizer: data race")
else()
  # Overflow is undefined, so a plain build may do anything. -fwrapv defines it as wrap-around,
  # which makes the wrong answer reproducible.
  target_compile_options(03_signed_overflow_buggy PRIVATE -fwrapv)
  expect_bug(03_signed_overflow "CHECK failed: midpoint\\(INT_MAX - 1, INT_MAX\\) == INT_MAX - 1")
endif()
