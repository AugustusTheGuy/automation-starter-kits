#include <exception>
#include <fstream>
#include <iostream>

#include "ledger.hpp"

int main(int argc, char** argv) {
    if (argc != 2) {
        std::cerr << "usage: ledger <log file>\n";
        return 2;
    }
    std::ifstream log(argv[1]);
    if (!log) {
        std::cerr << "cannot open " << argv[1] << '\n';
        return 2;
    }
    try {
        Ledger ledger;
        ledger.replay(log);
        ledger.report(std::cout);
    } catch (const std::exception& e) {
        std::cerr << "error: " << e.what() << '\n';
        return 1;
    }
}
