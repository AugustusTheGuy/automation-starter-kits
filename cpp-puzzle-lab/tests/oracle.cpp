// Independent check of the committed expected outputs. Each problem is solved again with the
// most direct method available (no code shared with the library or the solutions), and the
// answer is compared with every testdata/<problem>/*.out file.
//
// Usage: oracle <testdata-dir>
#include <algorithm>
#include <cstddef>
#include <exception>
#include <filesystem>
#include <fstream>
#include <functional>
#include <iostream>
#include <map>
#include <numeric>
#include <optional>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

namespace fs = std::filesystem;

namespace {

using Long = long long;

Long next(std::istream& in) {
    Long x = 0;
    if (!(in >> x)) throw std::runtime_error("oracle: malformed input");
    return x;
}

std::vector<Long> list(std::istream& in, Long n) {
    std::vector<Long> a;
    for (Long i = 0; i < n; ++i) a.push_back(next(in));
    return a;
}

// Linear scan per query.
void first_slot(std::istream& in, std::ostream& out) {
    const Long n = next(in), q = next(in);
    const auto a = list(in, n);
    for (Long k = 0; k < q; ++k) {
        const Long x = next(in);
        const auto it = std::find_if(a.begin(), a.end(), [&](Long v) { return v >= x; });
        out << (it - a.begin()) + 1 << '\n';
    }
}

// Relax every cell until nothing changes (Bellman-Ford on the grid).
void maze_escape(std::istream& in, std::ostream& out) {
    const Long rows = next(in), cols = next(in), unreached = rows * cols;
    std::map<std::pair<Long, Long>, Long> dist;
    std::pair<Long, Long> exit_cell;
    for (Long r = 0; r < rows; ++r) {
        std::string row;
        in >> row;
        Long c = 0;
        for (const char ch : row) {
            if (ch == 'E') exit_cell = {r, c};
            if (ch != '#') dist[{r, c}] = ch == 'S' ? 0 : unreached;
            ++c;
        }
    }
    for (bool changed = true; changed;) {
        changed = false;
        for (auto& [cell, d] : dist)
            for (const auto& [dr, dc] : {std::pair<Long, Long>{0, 1}, {0, -1}, {1, 0}, {-1, 0}}) {
                const auto it = dist.find({cell.first + dr, cell.second + dc});
                if (it != dist.end() && it->second + 1 < d) {
                    d = it->second + 1;
                    changed = true;
                }
            }
    }
    const Long d = dist.at(exit_cell);
    out << (d == unreached ? -1 : d) << '\n';
}

// Every pair. a <= budget - b is exact: both sides stay within 2e18.
void pair_budget(std::istream& in, std::ostream& out) {
    const Long n = next(in), budget = next(in);
    const auto a = list(in, n);
    Long count = 0;
    for (std::size_t i = 0; i < a.size(); ++i)
        for (std::size_t j = i + 1; j < a.size(); ++j) count += a[i] <= budget - a[j];
    out << count << '\n';
}

// Plain array, linear scan per query.
void score_ranges(std::istream& in, std::ostream& out) {
    const Long n = next(in), q = next(in);
    auto a = list(in, n);
    for (Long k = 0; k < q; ++k) {
        const Long type = next(in), x = next(in), y = next(in);
        if (type == 1) {
            a[static_cast<std::size_t>(x - 1)] += y;
            continue;
        }
        const auto first = a.begin() + (x - 1), last = a.begin() + y;
        out << (type == 2 ? std::accumulate(first, last, Long{0}) : *std::max_element(first, last)) << '\n';
    }
}

// One label per station; linking relabels a whole group.
void signal_groups(std::istream& in, std::ostream& out) {
    const Long n = next(in), q = next(in);
    std::vector<Long> label(static_cast<std::size_t>(n));
    std::iota(label.begin(), label.end(), Long{0});
    for (Long k = 0; k < q; ++k) {
        const Long type = next(in);
        if (type == 3) {
            auto distinct = label;
            std::sort(distinct.begin(), distinct.end());
            out << std::unique(distinct.begin(), distinct.end()) - distinct.begin() << '\n';
            continue;
        }
        const Long a = label[static_cast<std::size_t>(next(in) - 1)], b = label[static_cast<std::size_t>(next(in) - 1)];
        if (type == 1) std::replace(label.begin(), label.end(), a, b);
        else out << (a == b ? "YES" : "NO") << '\n';
    }
}

// Bellman-Ford over the raw edge list.
void toll_route(std::istream& in, std::ostream& out) {
    const Long n = next(in), m = next(in), s = next(in), t = next(in);
    std::vector<std::vector<Long>> edges;
    for (Long i = 0; i < m; ++i) edges.push_back(list(in, 3));
    std::vector<std::optional<Long>> dist(static_cast<std::size_t>(n) + 1);
    dist[static_cast<std::size_t>(s)] = 0;
    for (bool changed = true; changed;) {
        changed = false;
        const auto relax = [&](Long from, Long to, Long w) {
            const auto& f = dist[static_cast<std::size_t>(from)];
            auto& d = dist[static_cast<std::size_t>(to)];
            if (f && (!d || *f + w < *d)) {
                d = *f + w;
                changed = true;
            }
        };
        for (const auto& e : edges) {
            relax(e[0], e[1], e[2]);
            relax(e[1], e[0], e[2]);
        }
    }
    out << dist[static_cast<std::size_t>(t)].value_or(-1) << '\n';
}

// All (weight, value) sums reachable, with dominated ones dropped. No table indexed by weight.
void vault_packing(std::istream& in, std::ostream& out) {
    const Long n = next(in), capacity = next(in);
    std::map<Long, Long> best{{0, 0}};  // weight -> value, both strictly increasing
    for (Long i = 0; i < n; ++i) {
        const Long w = next(in), v = next(in);
        auto merged = best;
        for (const auto& [weight, value] : best)
            if (weight + w <= capacity) {
                Long& slot = merged[weight + w];
                slot = std::max(slot, value + v);
            }
        best.clear();
        Long top = -1;
        for (const auto& [weight, value] : merged)
            if (value > top) best[weight] = top = value;
    }
    out << best.rbegin()->second << '\n';
}

std::string words(std::istream& in) {
    std::string all;
    for (std::string t; in >> t;) all += t + '\n';
    return all;
}

}  // namespace

int main(int argc, char** argv) {
    if (argc != 2) {
        std::cerr << "usage: oracle <testdata-dir>\n";
        return 2;
    }
    const std::map<std::string, std::function<void(std::istream&, std::ostream&)>> solvers{
        {"first_slot", first_slot},       {"maze_escape", maze_escape},     {"pair_budget", pair_budget},
        {"score_ranges", score_ranges},   {"signal_groups", signal_groups}, {"toll_route", toll_route},
        {"vault_packing", vault_packing},
    };
    int confirmed = 0, wrong = 0;
    try {
        for (const auto& [name, solve] : solvers)
            for (const auto& entry : fs::directory_iterator(fs::path(argv[1]) / name)) {
                if (entry.path().extension() != ".in") continue;
                std::ifstream in(entry.path()), expected(fs::path(entry.path()).replace_extension(".out"));
                std::stringstream answer;
                solve(in, answer);
                const bool ok = expected && words(answer) == words(expected);
                ++(ok ? confirmed : wrong);
                if (!ok) std::cout << "expected output is wrong or missing: " << entry.path().string() << '\n';
            }
    } catch (const std::exception& ex) {
        std::cerr << ex.what() << '\n';
        return 2;
    }
    std::cout << "oracle: " << confirmed << " expected outputs confirmed, " << wrong << " wrong\n";
    return wrong == 0 && confirmed > 0 ? 0 : 1;
}
