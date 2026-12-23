// Fixed: return the string by value. The move/copy is cheap (and usually elided).
#include <string>

std::string label(int code) {
    return code == 0 ? "status-ok-with-a-long-enough-text" : "status-failed-with-a-long-text";
}

std::string describe(int code) {
    const std::string l = label(code);
    return "[" + l + "]";
}
