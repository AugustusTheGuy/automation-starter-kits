cmake_minimum_required(VERSION 3.16)
project(cpp_debug_arena LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
if(NOT CMAKE_BUILD_TYPE AND NOT CMAKE_CONFIGURATION_TYPES)
  set(CMAKE_BUILD_TYPE Debug CACHE STRING "Build type" FORCE)
endif()

set(ARENA_SANITIZER "none" CACHE STRING "none | address | thread")
set_property(CACHE ARENA_SANITIZER PROPERTY STRINGS none address thread)

add_library(arena_flags INTERFACE)
target_compile_options(arena_flags INTERFACE -Wall -Wextra -Wpedantic -g -O1)
if(ARENA_SANITIZER STREQUAL "address")
  target_compile_options(arena_flags INTERFACE -fsanitize=address,undefined -fno-omit-frame-pointer)
  target_link_options(arena_flags INTERFACE -fsanitize=address,undefined)
elseif(ARENA_SANITIZER STREQUAL "thread")
  target_compile_options(arena_flags INTERFACE -fsanitize=thread -fno-omit-frame-pointer)
  target_link_options(arena_flags INTERFACE -fsanitize=thread)
endif()

find_package(Threads REQUIRED)
enable_testing()

# Each case: <dir> <selector passed to the test driver>
set(CASES
  01_off_by_one:sum
  02_iterator_invalidation:erase
  03_signed_overflow:mid
  04_dangling_reference:label
  05_data_race:race)

foreach(entry IN LISTS CASES)
  string(REPLACE ":" ";" parts "${entry}")
  list(GET parts 0 dir)
  list(GET parts 1 sel)
  foreach(kind buggy fixed)
    add_executable(${dir}_${kind} tests/test_fixed.cpp cases/${dir}/${kind}.cpp)
    target_link_libraries(${dir}_${kind} PRIVATE arena_flags)
    string(TOUPPER ${sel} SEL)
    target_compile_definitions(${dir}_${kind} PRIVATE ARENA_${SEL})
    find_package(Threads REQUIRED)
    target_link_libraries(${dir}_${kind} PRIVATE Threads::Threads)
  endforeach()
  add_test(NAME ${dir}_fixed COMMAND ${dir}_fixed ${sel})
endforeach()


# Sanitizer builds also assert that each seeded bug is actually caught.
set(EXPECT ${CMAKE_CURRENT_SOURCE_DIR}/tests/expect_bug.cmake)
if(ARENA_SANITIZER STREQUAL "address")
  add_test(NAME 01_off_by_one_buggy_caught COMMAND ${CMAKE_COMMAND} -DPROG=$<TARGET_FILE:01_off_by_one_buggy> "-DPATTERN=AddressSanitizer|runtime error" -P ${EXPECT})
  add_test(NAME 02_iterator_invalidation_buggy_caught COMMAND ${CMAKE_COMMAND} -DPROG=$<TARGET_FILE:02_iterator_invalidation_buggy> "-DPATTERN=AddressSanitizer" -P ${EXPECT})
  add_test(NAME 03_signed_overflow_buggy_caught COMMAND ${CMAKE_COMMAND} -DPROG=$<TARGET_FILE:03_signed_overflow_buggy> "-DPATTERN=runtime error: signed integer overflow" -P ${EXPECT})
  add_test(NAME 04_dangling_reference_buggy_caught COMMAND ${CMAKE_COMMAND} -DPROG=$<TARGET_FILE:04_dangling_reference_buggy> "-DPATTERN=AddressSanitizer|runtime error" -P ${EXPECT})
elseif(ARENA_SANITIZER STREQUAL "thread")
  add_test(NAME 05_data_race_buggy_caught COMMAND ${CMAKE_COMMAND} -DPROG=$<TARGET_FILE:05_data_race_buggy> "-DPATTERN=ThreadSanitizer: data race" -P ${EXPECT})
else()
  add_test(NAME 03_signed_overflow_buggy_wrong_answer COMMAND ${CMAKE_COMMAND} -DPROG=$<TARGET_FILE:03_signed_overflow_buggy> "-DPATTERN=CHECK failed" -P ${EXPECT})
endif()
