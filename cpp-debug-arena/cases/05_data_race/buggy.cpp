// Bug: data race. Several threads do ++counter on a plain long with no
// synchronisation, which is undefined behaviour and can lose updates.
#include <thread>
#include <vector>

long parallel_count(int threads, long per_thread) {
    long counter = 0;
    std::vector<std::thread> ts;
    for (int t = 0; t < threads; ++t)
        ts.emplace_back([&counter, per_thread] {
            for (long i = 0; i < per_thread; ++i) ++counter;  // BUG: unsynchronised
        });
    for (auto& t : ts) t.join();
    return counter;
}
