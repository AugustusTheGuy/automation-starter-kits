// Bug: dangling reference. label() returns a reference to a local std::string,
// which is destroyed when the function returns.
#include <string>

const std::string& label(int code) {
    std::string s = code == 0 ? "status-ok-with-a-long-enough-text" : "status-failed-with-a-long-text";
    return s;  // BUG: reference to a local variable
}

std::string describe(int code) {
    const std::string& l = label(code);
    return "[" + l + "]";  // reads freed memory
}
