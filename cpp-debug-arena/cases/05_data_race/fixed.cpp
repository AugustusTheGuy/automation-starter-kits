// Fixed: std::atomic gives well-defined concurrent increments; each thread is
// joined (RAII-safe here because join happens before counter is read).
#include <atomic>
#include <thread>
#include <vector>

long parallel_count(int threads, long per_thread) {
    std::atomic<long> counter{0};
    std::vector<std::thread> ts;
    for (int t = 0; t < threads; ++t)
        ts.emplace_back([&counter, per_thread] {
            for (long i = 0; i < per_thread; ++i) counter.fetch_add(1, std::memory_order_relaxed);
        });
    for (auto& t : ts) t.join();
    return counter.load();
}
