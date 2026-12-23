// cpp-puzzle-lab — reusable contest-style library (header-only, C++20, no dependencies).
#pragma once

#include <algorithm>
#include <concepts>
#include <cstddef>
#include <functional>
#include <ios>
#include <istream>
#include <limits>
#include <numeric>
#include <optional>
#include <ostream>
#include <queue>
#include <stdexcept>
#include <streambuf>
#include <string>
#include <string_view>
#include <type_traits>
#include <utility>
#include <vector>

namespace puzzle {

// ---------------------------------------------------------------- concepts
template <class T>
concept Integer = std::integral<T> && !std::same_as<std::remove_cv_t<T>, bool>;

template <class T>
concept SignedInteger = Integer<T> && std::signed_integral<T>;

template <class F, class T>
concept IndexPredicate = Integer<T> && std::predicate<F&, T>;

// Container sizes are std::size_t; the public API uses int indices, as contest code does.
// These two helpers are the only places where the conversion happens.
constexpr std::size_t idx(int i) noexcept { return static_cast<std::size_t>(i); }

inline int checked_size(std::size_t n) {
    if (n > static_cast<std::size_t>(std::numeric_limits<int>::max())) throw std::length_error("container too large");
    return static_cast<int>(n);
}

// ------------------------------------------------------- checked arithmetic
// Return std::nullopt instead of invoking undefined behaviour on overflow.
template <SignedInteger T>
constexpr std::optional<T> checked_add(T a, T b) noexcept {
    if ((b > 0 && a > std::numeric_limits<T>::max() - b) ||
        (b < 0 && a < std::numeric_limits<T>::min() - b))
        return std::nullopt;
    return static_cast<T>(a + b);
}

template <SignedInteger T>
constexpr std::optional<T> checked_mul(T a, T b) noexcept {
    constexpr T lo = std::numeric_limits<T>::min(), hi = std::numeric_limits<T>::max();
    if (a == 0 || b == 0) return T{0};
    bool overflow = false;
    if (a > 0) overflow = b > 0 ? a > hi / b : b < lo / a;
    else overflow = b > 0 ? a < lo / b : a < hi / b;
    if (overflow) return std::nullopt;
    return static_cast<T>(a * b);
}

// ------------------------------------------------------------- fast I/O
// RAII: unties a stream for speed and restores its tie and format flags on destruction.
// It also calls sync_with_stdio(false), which is process-wide and is not undone, so create
// the guard before any other I/O and do not mix iostreams with stdio afterwards.
class StreamGuard {
public:
    explicit StreamGuard(std::ios& s) : s_(s), tie_(s.tie(nullptr)), flags_(s.flags()) {
        std::ios::sync_with_stdio(false);
    }
    StreamGuard(const StreamGuard&) = delete;
    StreamGuard& operator=(const StreamGuard&) = delete;
    StreamGuard(StreamGuard&&) = delete;
    StreamGuard& operator=(StreamGuard&&) = delete;
    ~StreamGuard() {
        s_.tie(tie_);
        s_.flags(flags_);
    }

private:
    std::ios& s_;
    std::ostream* tie_;
    std::ios::fmtflags flags_;
};

// Token reader over the stream's buffer. Integers are parsed by hand with overflow detection,
// so a value that does not fit the requested type is reported instead of wrapping.
class Reader {
public:
    explicit Reader(std::istream& in) : buf_(in.rdbuf()) {
        if (buf_ == nullptr) throw std::invalid_argument("Reader needs a stream with a buffer");
    }

    // Returns false at end of input.
    bool read_token(std::string& out) {
        out.clear();
        Traits::int_type c = buf_->sbumpc();
        while (!at_end(c) && is_space(c)) c = buf_->sbumpc();
        if (at_end(c)) return false;
        while (!at_end(c) && !is_space(c)) {
            out.push_back(Traits::to_char_type(c));
            c = buf_->sbumpc();
        }
        return true;
    }

    // The need_* functions throw std::runtime_error on a missing, malformed or out-of-range token.
    std::string need_token() {
        std::string tok;
        if (!read_token(tok)) throw std::runtime_error("unexpected end of input");
        return tok;
    }

    template <SignedInteger T>
    T need_int(T lo = std::numeric_limits<T>::min(), T hi = std::numeric_limits<T>::max()) {
        const std::string tok = need_token();
        const std::optional<T> v = parse_int<T>(tok);
        if (!v) throw std::runtime_error("invalid integer token: " + tok);
        if (*v < lo || *v > hi)
            throw std::runtime_error("value " + tok + " is outside [" + std::to_string(lo) + ", " + std::to_string(hi) + "]");
        return *v;
    }

    // Rejects anything but whitespace after the last expected token.
    void need_end() {
        std::string tok;
        if (read_token(tok)) throw std::runtime_error("unexpected trailing token: " + tok);
    }

    // Accepts an optional sign followed by decimal digits only.
    template <SignedInteger T>
    static constexpr std::optional<T> parse_int(std::string_view tok) noexcept {
        const bool neg = !tok.empty() && tok.front() == '-';
        if (neg || (!tok.empty() && tok.front() == '+')) tok.remove_prefix(1);
        if (tok.empty()) return std::nullopt;
        constexpr T lo = std::numeric_limits<T>::min(), hi = std::numeric_limits<T>::max();
        T acc = 0;  // accumulated with its final sign, so min() needs no special case
        for (const char ch : tok) {
            if (ch < '0' || ch > '9') return std::nullopt;
            const T d = static_cast<T>(ch - '0');
            if (neg ? acc < (lo + d) / 10 : acc > (hi - d) / 10) return std::nullopt;
            acc = static_cast<T>(neg ? acc * 10 - d : acc * 10 + d);
        }
        return acc;
    }

private:
    using Traits = std::char_traits<char>;
    static bool at_end(Traits::int_type c) { return Traits::eq_int_type(c, Traits::eof()); }
    static bool is_space(Traits::int_type c) {
        return c == ' ' || c == '\n' || c == '\r' || c == '\t' || c == '\v' || c == '\f';
    }
    std::streambuf* buf_;
};

// ------------------------------------------------------------ binary search
// Smallest x in the half-open range [lo, hi) for which pred(x) is true, or hi if there is none.
// pred must be monotonic (false...false true...true). std::midpoint does not overflow, so the
// full range of T is safe. O(log(hi - lo)) calls to pred.
template <SignedInteger T, class F>
    requires IndexPredicate<F, T>
constexpr T first_true(T lo, T hi, F pred) {
    if (lo > hi) throw std::invalid_argument("first_true: lo > hi");
    while (lo < hi) {
        const T mid = std::midpoint(lo, hi);  // rounds towards lo, so mid < hi
        if (pred(mid)) hi = mid;
        else lo = static_cast<T>(mid + 1);
    }
    return lo;
}

// Largest x in [lo, hi) for which pred(x) is true, or std::nullopt if there is none.
// pred must be monotonic (true...true false...false).
template <SignedInteger T, class F>
    requires IndexPredicate<F, T>
constexpr std::optional<T> last_true(T lo, T hi, F pred) {
    const T first_false = first_true<T>(lo, hi, [&pred](T x) { return !pred(x); });
    if (first_false == lo) return std::nullopt;
    return static_cast<T>(first_false - 1);
}

template <class T>
std::ptrdiff_t lower_bound_index(const std::vector<T>& a, const T& x) {
    return std::lower_bound(a.begin(), a.end(), x) - a.begin();
}
template <class T>
std::ptrdiff_t upper_bound_index(const std::vector<T>& a, const T& x) {
    return std::upper_bound(a.begin(), a.end(), x) - a.begin();
}

// -------------------------------------------------------------- two pointers
// Count pairs i < j with a[i] + a[j] <= limit. Requires a in non-decreasing order. O(n).
// The count fits long long for n <= 2^32.
inline long long count_pairs_sum_at_most(const std::vector<long long>& a, long long limit) {
    long long count = 0;
    if (a.size() < 2) return 0;
    std::size_t i = 0, j = a.size() - 1;
    while (i < j) {
        const auto s = checked_add(a[i], a[j]);
        // On overflow both values have the same sign: a[j] < 0 means the true sum is below any limit.
        const bool ok = s ? *s <= limit : a[j] < 0;
        if (ok) {
            count += static_cast<long long>(j - i);
            ++i;
        } else {
            --j;
        }
    }
    return count;
}

// ---------------------------------------------------------------- union-find
// Disjoint set union with union by size and path halving.
// m operations on n elements cost O((n + m) * alpha(n)).
class DSU {
public:
    explicit DSU(int n) : comps_(n) {
        if (n < 0) throw std::invalid_argument("DSU size must be non-negative");
        parent_.resize(idx(n));
        std::iota(parent_.begin(), parent_.end(), 0);
        size_.assign(idx(n), 1);
    }

    int find(int x) {
        if (x < 0 || x >= size()) throw std::out_of_range("DSU index out of range");
        while (parent_[idx(x)] != x) {
            parent_[idx(x)] = parent_[idx(parent_[idx(x)])];
            x = parent_[idx(x)];
        }
        return x;
    }
    // Returns true if a merge happened.
    bool unite(int a, int b) {
        a = find(a);
        b = find(b);
        if (a == b) return false;
        if (size_[idx(a)] < size_[idx(b)]) std::swap(a, b);
        parent_[idx(b)] = a;
        size_[idx(a)] += size_[idx(b)];
        --comps_;
        return true;
    }
    bool same(int a, int b) { return find(a) == find(b); }
    int size_of(int x) { return size_[idx(find(x))]; }
    int components() const noexcept { return comps_; }
    int size() const noexcept { return static_cast<int>(parent_.size()); }

private:
    std::vector<int> parent_;
    std::vector<int> size_;
    int comps_;
};

// -------------------------------------------------------------- Fenwick tree
// Binary indexed tree over 0-based indices: point add, prefix sum, range sum. O(log n) each,
// O(n) construction. The sum of any range, before and after each update, must fit long long.
class Fenwick {
public:
    explicit Fenwick(int n) : n_(n) {
        if (n < 0) throw std::invalid_argument("Fenwick size must be non-negative");
        t_.assign(idx(n) + 1, 0);
    }

    explicit Fenwick(const std::vector<long long>& a) : Fenwick(checked_size(a.size())) {
        for (std::size_t i = 1; i < t_.size(); ++i) {
            t_[i] += a[i - 1];
            const std::size_t parent = i + low_bit(i);
            if (parent < t_.size()) t_[parent] += t_[i];
        }
    }

    void add(int i, long long delta) {
        check_index(i);
        for (std::size_t x = idx(i) + 1; x < t_.size(); x += low_bit(x)) t_[x] += delta;
    }
    // Sum of a[0..i], inclusive; prefix(-1) == 0.
    long long prefix(int i) const {
        if (i < -1 || i >= n_) throw std::out_of_range("Fenwick prefix index out of range");
        long long s = 0;
        for (std::size_t x = idx(i + 1); x > 0; x -= low_bit(x)) s += t_[x];
        return s;
    }
    // Sum of a[l..r], inclusive. An empty range (l > r) sums to 0.
    long long range_sum(int l, int r) const {
        if (l > r) return 0;
        check_index(l);
        check_index(r);
        return prefix(r) - prefix(l - 1);
    }
    int size() const noexcept { return n_; }

private:
    static constexpr std::size_t low_bit(std::size_t x) noexcept { return x & (~x + 1); }
    void check_index(int i) const {
        if (i < 0 || i >= n_) throw std::out_of_range("Fenwick index out of range");
    }
    int n_;
    std::vector<long long> t_;
};

// ------------------------------------------------------------- segment tree
// Iterative segment tree for range queries over a monoid: op must be associative and
// op(identity, x) == op(x, identity) == x. op need not be commutative.
// Construction O(n), set and query O(log n) calls to op.
template <class T, class Op>
    requires std::is_invocable_r_v<T, const Op&, const T&, const T&>
class SegTree {
public:
    SegTree(std::vector<T> a, Op op, T identity)
        : n_(checked_size(a.size())), op_(std::move(op)), id_(std::move(identity)), t_(2 * a.size(), id_) {
        std::move(a.begin(), a.end(), t_.begin() + n_);
        for (std::size_t i = a.size(); i-- > 1;) t_[i] = op_(t_[2 * i], t_[2 * i + 1]);
    }
    void set(int i, T v) {
        if (i < 0 || i >= n_) throw std::out_of_range("SegTree index out of range");
        std::size_t x = idx(i) + idx(n_);
        t_[x] = std::move(v);
        for (x /= 2; x > 0; x /= 2) t_[x] = op_(t_[2 * x], t_[2 * x + 1]);
    }
    // Query on the half-open range [l, r) with 0 <= l <= r <= size(). l == r returns the identity.
    T query(int l, int r) const {
        if (l < 0 || r > n_ || l > r) throw std::out_of_range("SegTree range out of bounds");
        T left = id_, right = id_;
        std::size_t lo = idx(l) + idx(n_), hi = idx(r) + idx(n_);
        for (; lo < hi; lo /= 2, hi /= 2) {
            if (lo % 2 == 1) left = op_(left, t_[lo++]);
            if (hi % 2 == 1) right = op_(t_[--hi], right);
        }
        return op_(left, right);
    }
    int size() const noexcept { return n_; }

private:
    int n_;
    Op op_;
    T id_;
    std::vector<T> t_;
};

template <class T, class Op>
SegTree(std::vector<T>, Op, T) -> SegTree<T, Op>;

// ------------------------------------------------------------------- graphs
struct Edge {
    int to;
    long long w;
};

// Adjacency-list graph with checked vertex ids and non-negative weights.
class Graph {
public:
    explicit Graph(int n, bool directed = false) : directed_(directed) {
        if (n < 0) throw std::invalid_argument("Graph size must be non-negative");
        adj_.resize(idx(n));
    }

    void add_edge(int u, int v, long long w = 1) {
        check(u);
        check(v);
        if (w < 0) throw std::invalid_argument("negative edge weight");
        adj_[idx(u)].push_back({v, w});
        if (!directed_) adj_[idx(v)].push_back({u, w});
    }
    int size() const noexcept { return static_cast<int>(adj_.size()); }
    const std::vector<Edge>& neighbors(int u) const {
        check(u);
        return adj_[idx(u)];
    }

private:
    void check(int u) const {
        if (u < 0 || u >= size()) throw std::out_of_range("Graph vertex out of range");
    }
    std::vector<std::vector<Edge>> adj_;
    bool directed_;
};

inline constexpr long long INF = std::numeric_limits<long long>::max();

// BFS distances (edge count, weights ignored); -1 = unreachable. O(V + E).
inline std::vector<int> bfs(const Graph& g, int src) {
    if (src < 0 || src >= g.size()) throw std::out_of_range("bfs source out of range");
    std::vector<int> dist(idx(g.size()), -1);
    std::queue<int> q;
    dist[idx(src)] = 0;
    q.push(src);
    while (!q.empty()) {
        const int u = q.front();
        q.pop();
        for (const Edge& e : g.neighbors(u)) {
            if (dist[idx(e.to)] >= 0) continue;
            dist[idx(e.to)] = dist[idx(u)] + 1;
            q.push(e.to);
        }
    }
    return dist;
}

// Dijkstra for non-negative weights; INF = unreachable. O((V + E) log E) with lazy deletion.
// Throws std::overflow_error if a vertex is reachable but its shortest distance does not fit
// below INF. A long detour that overflows is harmless when a shorter path exists.
inline std::vector<long long> dijkstra(const Graph& g, int src) {
    if (src < 0 || src >= g.size()) throw std::out_of_range("dijkstra source out of range");
    std::vector<long long> dist(idx(g.size()), INF);
    std::vector<int> overflowed;
    using State = std::pair<long long, int>;
    std::priority_queue<State, std::vector<State>, std::greater<>> pq;
    dist[idx(src)] = 0;
    pq.push({0, src});
    while (!pq.empty()) {
        const auto [du, u] = pq.top();
        pq.pop();
        if (du != dist[idx(u)]) continue;  // stale entry
        for (const Edge& e : g.neighbors(u)) {
            const std::optional<long long> nd = checked_add(du, e.w);
            if (!nd || *nd == INF) {
                if (dist[idx(e.to)] == INF) overflowed.push_back(e.to);
            } else if (*nd < dist[idx(e.to)]) {
                dist[idx(e.to)] = *nd;
                pq.push({*nd, e.to});
            }
        }
    }
    for (const int v : overflowed)
        if (dist[idx(v)] == INF) throw std::overflow_error("dijkstra: shortest distance does not fit in 64 bits");
    return dist;
}

// Connected components of the graph (edges treated as undirected).
inline int count_components(const Graph& g) {
    DSU d(g.size());
    for (int u = 0; u < g.size(); ++u)
        for (const Edge& e : g.neighbors(u)) d.unite(u, e.to);
    return d.components();
}

// -------------------------------------------------------- dynamic programming
// 0/1 knapsack: max value with total weight <= capacity. O(n * capacity) time, O(capacity) space.
// Throws std::overflow_error if the best value does not fit in 64 bits.
inline long long knapsack_01(const std::vector<long long>& w, const std::vector<long long>& v, long long capacity) {
    if (w.size() != v.size()) throw std::invalid_argument("knapsack: size mismatch");
    if (capacity < 0) throw std::invalid_argument("knapsack: negative capacity");
    if (capacity > 50'000'000) throw std::invalid_argument("knapsack: capacity too large");
    std::vector<long long> dp(static_cast<std::size_t>(capacity) + 1, 0);
    for (std::size_t i = 0; i < w.size(); ++i) {
        if (w[i] < 0) throw std::invalid_argument("knapsack: negative weight");
        if (w[i] > capacity) continue;
        for (long long c = capacity; c >= w[i]; --c) {
            const auto with_item = checked_add(dp[static_cast<std::size_t>(c - w[i])], v[i]);
            if (!with_item) throw std::overflow_error("knapsack: value does not fit in 64 bits");
            long long& best = dp[static_cast<std::size_t>(c)];
            best = std::max(best, *with_item);
        }
    }
    return dp[static_cast<std::size_t>(capacity)];
}

// Length of the longest strictly increasing subsequence. O(n log n).
template <class T>
int lis_length(const std::vector<T>& a) {
    std::vector<T> tails;
    for (const auto& x : a) {
        auto it = std::lower_bound(tails.begin(), tails.end(), x);
        if (it == tails.end()) tails.push_back(x);
        else *it = x;
    }
    return checked_size(tails.size());
}

// Minimum number of coins to make exactly 'amount' (unlimited supply); -1 if impossible.
// Non-positive coin values are ignored. O(amount * coins) time, O(amount) space.
inline long long coin_change_min(const std::vector<long long>& coins, long long amount) {
    if (amount < 0) return -1;
    if (amount > 50'000'000) throw std::invalid_argument("coin change: amount too large");
    constexpr long long UNREACH = std::numeric_limits<long long>::max() / 2;
    std::vector<long long> dp(static_cast<std::size_t>(amount) + 1, UNREACH);
    dp[0] = 0;
    for (long long a = 1; a <= amount; ++a)
        for (long long c : coins)
            if (c > 0 && c <= a) {
                long long prev = dp[static_cast<std::size_t>(a - c)];
                if (prev + 1 < dp[static_cast<std::size_t>(a)]) dp[static_cast<std::size_t>(a)] = prev + 1;
            }
    long long r = dp[static_cast<std::size_t>(amount)];
    return r >= UNREACH ? -1 : r;
}

}  // namespace puzzle
