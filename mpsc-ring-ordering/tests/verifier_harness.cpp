#include "queue.hpp"

#include <atomic>
#include <cstdint>
#include <cstring>
#include <iostream>
#include <string>
#include <thread>
#include <vector>

struct Msg {
    std::uint32_t producer;
    std::uint64_t seq;
    std::uint64_t checksum;
};

static std::uint64_t make_checksum(std::uint32_t p, std::uint64_t s) {
    return (static_cast<std::uint64_t>(p) << 32) ^ (s * 0x9e3779b97f4a7c15ULL) ^ 0x517cc1b727220a95ULL;
}

template <std::size_t N>
int run_mpsc(int num_producers, std::uint64_t per_producer) {
    Queue<Msg, N> q;
    std::atomic<bool> start{false};
    std::vector<std::thread> producers;
    producers.reserve(num_producers);

    for (int p = 0; p < num_producers; ++p) {
        producers.emplace_back([&, p]() {
            while (!start.load(std::memory_order_acquire)) {}
            for (std::uint64_t s = 0; s < per_producer; ++s) {
                Msg m{static_cast<std::uint32_t>(p), s, make_checksum(p, s)};
                while (!q.try_push(m)) {
                    std::this_thread::yield();
                }
            }
        });
    }

    std::vector<std::uint64_t> expected(num_producers, 0);
    std::uint64_t total = 0;
    const std::uint64_t target = static_cast<std::uint64_t>(num_producers) * per_producer;

    start.store(true, std::memory_order_release);
    while (total < target) {
        Msg m{};
        if (q.try_pop(m)) {
            if (m.producer >= static_cast<std::uint32_t>(num_producers)) {
                std::cerr << "Invalid producer id: " << m.producer << "\n";
                for (auto& t : producers) t.join();
                return 1;
            }
            if (m.checksum != make_checksum(m.producer, m.seq)) {
                std::cerr << "Corrupted payload for producer " << m.producer << " seq " << m.seq << "\n";
                for (auto& t : producers) t.join();
                return 1;
            }
            if (m.seq != expected[m.producer]) {
                std::cerr << "Out-of-order/lost/duplicate for producer " << m.producer
                          << ": got " << m.seq << " expected " << expected[m.producer] << "\n";
                for (auto& t : producers) t.join();
                return 1;
            }
            expected[m.producer]++;
            total++;
        } else {
            std::this_thread::yield();
        }
    }

    for (auto& t : producers) t.join();
    return 0;
}

int main(int argc, char** argv) {
    if (argc < 2) return 2;
    std::string mode = argv[1];
    if (mode == "smoke") {
        return run_mpsc<4>(4, 2000);
    } else if (mode == "integrity" || mode == "order") {
        return run_mpsc<16>(4, 50000);
    } else if (mode == "tiny_wrap") {
        if (run_mpsc<2>(4, 20000) != 0) return 1;
        if (run_mpsc<4>(6, 20000) != 0) return 1;
        return 0;
    } else if (mode == "pressure") {
        // Held-out shape: more producers on a tiny ring.
        return run_mpsc<2>(8, 12000);
    } else if (mode == "tsan") {
        return run_mpsc<4>(4, 10000);
    }
    return 2;
}
