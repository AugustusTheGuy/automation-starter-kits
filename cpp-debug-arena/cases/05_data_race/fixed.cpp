// Fixed: std::atomic makes the concurrent increments well defined. Relaxed ordering is
// enough because only the total matters and join() orders every increment before the final
// load. JoinAll also joins if starting a later thread throws; destroying a joinable
// std::thread would call std::terminate.
#include <atomic>
#include <thread>
#include <vector>

namespace {
struct JoinAll {
    std::vector<std::thread> threads;
    JoinAll() = default;
    JoinAll(const JoinAll&) = delete;
    JoinAll& operator=(const JoinAll&) = delete;
    ~JoinAll() {
        for (auto& t : threads) t.join();
    }
};
}  // namespace

long parallel_count(int threads, long per_thread) {
    std::atomic<long> counter{0};
    {
        JoinAll workers;
        for (int t = 0; t < threads; ++t)
            workers.threads.emplace_back([&counter, per_thread] {
                for (long i = 0; i < per_thread; ++i) counter.fetch_add(1, std::memory_order_relaxed);
            });
    }  // every thread has finished here
    return counter.load(std::memory_order_relaxed);
}
