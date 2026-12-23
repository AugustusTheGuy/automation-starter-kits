// Writes one input at the maximum constraints for every problem, together with an expected
// output that follows from how the input is built. Running the judge on them checks that the
// stated complexity holds in practice and that nothing overflows at the limits.
//
// Usage: make_limit_cases <output-dir>
#include <exception>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <string>

namespace fs = std::filesystem;

namespace {

constexpr long long N = 200'000;

struct Case {
    std::ofstream in, out;
    Case(const fs::path& root, const std::string& problem) {
        fs::create_directories(root / problem);
        in.exceptions(std::ios::failbit | std::ios::badbit);
        out.exceptions(std::ios::failbit | std::ios::badbit);
        in.open(root / problem / "limit.in");
        out.open(root / problem / "limit.out");
    }
};

// Slots 1..N; the answer to query x is x itself.
void first_slot(Case c) {
    c.in << N << ' ' << N << '\n';
    for (long long i = 1; i <= N; ++i) c.in << i << ' ';
    for (long long i = N; i >= 1; --i) {
        c.in << '\n' << i;
        c.out << i << '\n';
    }
}

// Serpentine corridor: every other row is a wall with one gap, alternately right and left.
// The only route walks all 500 open rows (999 moves each) and takes two moves per wall.
void maze_escape(Case c) {
    constexpr int SIDE = 1000;
    c.in << SIDE << ' ' << SIDE << '\n';
    for (int r = 0; r < SIDE; ++r) {
        std::string row(SIDE, r % 2 == 0 ? '.' : '#');
        if (r % 4 == 1) row.back() = '.';
        if (r % 4 == 3) row.front() = '.';
        if (r == 0) row.front() = 'S';
        if (r == SIDE - 2) row.front() = 'E';  // row 998 is walked right to left
        c.in << row << '\n';
    }
    c.out << 500 * 999 + 499 * 2 << '\n';
}

// All prices equal the budget's half: every pair qualifies.
void pair_budget(Case c) {
    c.in << N << " 1000000000000000000\n";
    for (long long i = 0; i < N; ++i) c.in << "500000000000000000 ";
    c.out << N * (N - 1) / 2 << '\n';
}

// All scores 1e9; add 1e9 to each of the first N/2 players, reading the full sum after each.
void score_ranges(Case c) {
    constexpr long long V = 1'000'000'000;
    c.in << N << ' ' << N << '\n';
    for (long long i = 0; i < N; ++i) c.in << V << ' ';
    for (long long i = 1; i <= N / 2; ++i) {
        c.in << "\n1 " << i << ' ' << V << '\n' << (i % 2 == 0 ? 2 : 3) << " 1 " << N;
        c.out << (i % 2 == 0 ? (N + i) * V : 2 * V) << '\n';
    }
}

// Link neighbours into one chain, reading the group count after each link.
void signal_groups(Case c) {
    c.in << N << ' ' << N;
    for (long long i = 1; i <= N / 2; ++i) {
        c.in << "\n1 " << i << ' ' << i + 1 << "\n3";
        c.out << N - i << '\n';
    }
}

// A chain of N cities at 1e9 per road, listed after a free self-loop for every city.
void toll_route(Case c) {
    c.in << N << ' ' << 2 * N - 1 << " 1 " << N;
    for (long long i = 1; i <= N; ++i) c.in << '\n' << i << ' ' << i << " 0";
    for (long long i = 1; i < N; ++i) c.in << '\n' << i << ' ' << i + 1 << " 1000000000";
    c.out << (N - 1) * 1'000'000'000 << '\n';
}

// 500 items of weight 20 fill the vault exactly.
void vault_packing(Case c) {
    c.in << "500 10000";
    for (int i = 0; i < 500; ++i) c.in << "\n20 1000000000";
    c.out << 500'000'000'000 << '\n';
}

}  // namespace

int main(int argc, char** argv) {
    if (argc != 2) {
        std::cerr << "usage: make_limit_cases <output-dir>\n";
        return 2;
    }
    try {
        const fs::path root = argv[1];
        fs::remove_all(root);
        first_slot({root, "first_slot"});
        maze_escape({root, "maze_escape"});
        pair_budget({root, "pair_budget"});
        score_ranges({root, "score_ranges"});
        signal_groups({root, "signal_groups"});
        toll_route({root, "toll_route"});
        vault_packing({root, "vault_packing"});
    } catch (const std::exception& ex) {
        std::cerr << "make_limit_cases: " << ex.what() << '\n';
        return 1;
    }
}
