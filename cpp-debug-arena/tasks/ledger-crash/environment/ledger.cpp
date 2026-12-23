#include "ledger.hpp"

#include <algorithm>
#include <sstream>
#include <stdexcept>

void Ledger::open(const std::string& name, const std::string& parent) {
    if (by_name_.count(name)) throw std::runtime_error("duplicate account " + name);
    Account account{name, 0, nullptr};
    if (!parent.empty()) account.parent = by_name_.at(parent);
    accounts_.push_back(account);
    by_name_[name] = &accounts_.back();
}

void Ledger::post(const std::string& name, long long amount) {
    for (Account* a = by_name_.at(name); a != nullptr; a = a->parent) a->balance += amount;
}

void Ledger::replay(std::istream& log) {
    std::string line;
    while (std::getline(log, line)) {
        std::istringstream fields(line);
        std::string op, name;
        if (!(fields >> op >> name)) continue;
        if (op == "OPEN") {
            std::string parent;
            fields >> parent;
            open(name, parent);
        } else if (op == "POST") {
            long long amount = 0;
            if (!(fields >> amount)) throw std::runtime_error("bad amount: " + line);
            post(name, amount);
        } else {
            throw std::runtime_error("unknown operation: " + line);
        }
    }
}

void Ledger::report(std::ostream& out) const {
    std::vector<const Account*> order;
    for (const Account& a : accounts_) order.push_back(&a);
    // Largest balance first; accounts with equal balances in name order.
    std::sort(order.begin(), order.end(), [](const Account* a, const Account* b) {
        if (a->balance >= b->balance) return true;
        return a->name < b->name;
    });
    for (const Account* a : order) out << a->name << ' ' << a->balance << '\n';
}
