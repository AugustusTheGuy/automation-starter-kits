// A program that misbehaves in a chosen way, used to test the judge itself.
#include <cstdlib>
#include <iostream>
#include <string>

int main() {
    std::string mode;
    std::cin >> mode;
    if (mode == "right") std::cout << "1 2 3\n";
    else if (mode == "wrong") std::cout << "1 2 4\n";
    else if (mode == "short") std::cout << "1 2\n";
    else if (mode == "long") std::cout << "1 2 3 4\n";
    else if (mode == "crash") std::abort();
    else if (mode == "reject") return 2;
    else if (mode == "hang")
        for (volatile bool forever = true; forever;) {}
    return 0;
}
