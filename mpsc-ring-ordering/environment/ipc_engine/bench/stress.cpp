#include "../queue.hpp"

#include <atomic>
#include <cstdint>
#include <iostream>
#include <thread>
#include <vector>

struct Msg {
    std::uint32_t producer;
    std::uint64_t seq;
    std::uint64_t checksum;
};

static std::uint64_t make_checksum(std::uint32_t p, std::uint64_t s) {
    return (static_cast<std::uint64_t>(p) << 32) ^ (s * 0x9e3779b97f4a7c15ULL);
}

int main() {
    constexpr int kProducers = 4;
    constexpr std::uint64_t kPerProducer = 50000;
    Queue<Msg, 16> q;

    std::atomic<bool> start{false};
    std::vector<std::thread> producers;
    for (int p = 0; p < kProducers; ++p) {
        producers.emplace_back([&, p]() {
            while (!start.load(std::memory_order_acquire)) {}
            for (std::uint64_t s = 0; s < kPerProducer; ++s) {
                Msg m{static_cast<std::uint32_t>(p), s, make_checksum(p, s)};
                while (!q.try_push(m)) {
                    std::this_thread::yield();
                }
            }
        });
    }

    std::vector<std::uint64_t> expected(kProducers, 0);
    std::uint64_t total = 0;
    const std::uint64_t target = kProducers * kPerProducer;

    start.store(true, std::memory_order_release);
    while (total < target) {
        Msg m{};
        if (q.try_pop(m)) {
            if (m.producer >= kProducers || m.checksum != make_checksum(m.producer, m.seq)) {
                std::cerr << "CORRUPT message\n";
                return 1;
            }
            if (m.seq != expected[m.producer]) {
                std::cerr << "ORDER/LOSS error for producer " << m.producer
                          << ": got " << m.seq << " expected " << expected[m.producer] << "\n";
                return 1;
            }
            expected[m.producer]++;
            total++;
        } else {
            std::this_thread::yield();
        }
    }

    for (auto& t : producers) t.join();
    std::cout << "OK: popped " << total << " messages\n";
    return 0;
}
