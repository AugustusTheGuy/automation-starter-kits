# Runs a buggy build and passes only if it fails in the expected way.
#   cmake -DPROG=<exe> -DPATTERN=<regex> -P expect_bug.cmake
# PATTERN empty means "any non-zero exit (including a crash) is the expected failure".
execute_process(COMMAND "${PROG}" RESULT_VARIABLE rc OUTPUT_VARIABLE out ERROR_VARIABLE err)
set(all "${out}${err}")
if(rc STREQUAL "0")
  message(FATAL_ERROR "expected the buggy build to fail, but it exited 0:\n${all}")
endif()
if(NOT PATTERN STREQUAL "" AND NOT all MATCHES "${PATTERN}")
  message(FATAL_ERROR "buggy build failed (rc=${rc}) but output did not match '${PATTERN}':\n${all}")
endif()
message(STATUS "buggy build failed as expected (rc=${rc})")
