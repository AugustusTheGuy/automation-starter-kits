// Fixed: return the string by value. The object is constructed directly in the caller
// (guaranteed copy elision), so this costs nothing over the reference.
#include <string>

std::string label(int code) {
    return code == 0 ? "status-ok-with-a-long-enough-text" : "status-failed-with-a-long-text";
}

std::string describe(int code) {
    return "[" + label(code) + "]";
}
