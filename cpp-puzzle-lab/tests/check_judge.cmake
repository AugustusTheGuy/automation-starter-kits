# The judge must accept exactly the correct cases in tests/judge_cases and name each failure.
#   cmake -DJUDGE=<exe> -DCASES=<dir> -DBINARIES=<dir> -P check_judge.cmake
execute_process(COMMAND "${JUDGE}" "${CASES}" "${BINARIES}" 1
  RESULT_VARIABLE rc OUTPUT_VARIABLE out ERROR_VARIABLE err)
if(NOT rc STREQUAL "1")
  message(FATAL_ERROR "expected exit code 1, got '${rc}':\n${out}${err}")
endif()
foreach(line IN ITEMS
    "[ OK ] judge_stub/right.in"
    "[ OK ] judge_stub/rejected.bad"
    "[FAIL] judge_stub/accepted.bad: malformed input was not rejected with exit code 2: exit code 0"
    "[FAIL] judge_stub/crash.in: killed by signal"
    "[FAIL] judge_stub/hang.in: time limit exceeded"
    "[FAIL] judge_stub/long.in: wrong answer at token 4: expected end of output, got '4'"
    "[FAIL] judge_stub/no_expected.in: cannot read the expected output"
    "[FAIL] judge_stub/reject.in: exit code 2"
    "[FAIL] judge_stub/short.in: wrong answer at token 3: expected '3', got end of output"
    "[FAIL] judge_stub/wrong.in: wrong answer at token 3: expected '3', got '4'"
    "[FAIL] missing_program: no such program"
    "judge: 2 passed, 9 failed")
  string(FIND "${out}" "${line}" at)
  if(at EQUAL -1)
    message(FATAL_ERROR "missing from the judge's report: ${line}\n${out}${err}")
  endif()
endforeach()
