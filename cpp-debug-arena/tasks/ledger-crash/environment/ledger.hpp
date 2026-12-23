// Account ledger: replays a transaction log and reports balances.
#pragma once
#include <istream>
#include <ostream>
#include <string>
#include <unordered_map>
#include <vector>

struct Account {
    std::string name;
    long long balance = 0;
    Account* parent = nullptr;  // every posting is also added to the parent
};

class Ledger {
public:
    void replay(std::istream& log);
    void report(std::ostream& out) const;

private:
    void open(const std::string& name, const std::string& parent);
    void post(const std::string& name, long long amount);

    std::vector<Account> accounts_;
    std::unordered_map<std::string, Account*> by_name_;
};
