# Passes only if the buggy program fails and its output shows the expected diagnosis.
#   cmake -DPROG=<exe> -DPATTERN=<regex> -P expect_bug.cmake
if(NOT PROG OR NOT PATTERN)
  message(FATAL_ERROR "usage: cmake -DPROG=<exe> -DPATTERN=<regex> -P expect_bug.cmake")
endif()
execute_process(COMMAND "${PROG}" TIMEOUT 60 RESULT_VARIABLE rc OUTPUT_VARIABLE out ERROR_VARIABLE err)
set(all "${out}${err}")
if(rc STREQUAL "0")
  message(FATAL_ERROR "expected the buggy build to fail, but it exited 0:\n${all}")
endif()
if(NOT all MATCHES "${PATTERN}")
  message(FATAL_ERROR "the buggy build failed (${rc}) but its output did not match '${PATTERN}':\n${all}")
endif()
message(STATUS "the buggy build failed as expected (${rc}): ${CMAKE_MATCH_0}")
