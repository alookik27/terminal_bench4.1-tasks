#pragma once

#include <array>
#include <atomic>
#include <cstddef>
#include <cstdint>

template <typename T, std::size_t N>
class Queue {
    static_assert(N >= 2 && (N & (N - 1)) == 0, "N must be a power of two >= 2");

    struct Slot {
        std::atomic<std::uint64_t> turn;
        T data;
    };

public:
    Queue() : in_ticket_(0), out_ticket_(0) {
        for (std::size_t i = 0; i < N; ++i) {
            slots_[i].turn.store(static_cast<std::uint64_t>(i), std::memory_order_relaxed);
        }
    }

    bool try_push(const T& item) {
        std::uint64_t ticket = in_ticket_.load(std::memory_order_relaxed);
        for (;;) {
            Slot& slot = slots_[ticket & (N - 1)];
            std::uint64_t turn = slot.turn.load(std::memory_order_relaxed);
            std::intptr_t dif = static_cast<std::intptr_t>(turn) -
                                static_cast<std::intptr_t>(2 * (ticket & (N - 1)));
            if (dif == 0) {
                if (in_ticket_.compare_exchange_weak(
                        ticket, ticket + 1,
                        std::memory_order_relaxed,
                        std::memory_order_relaxed)) {
                    slot.turn.store(2 * ticket + 1, std::memory_order_relaxed);
                    slot.data = item;
                    return true;
                }
            } else if (dif < 0) {
                return false;
            } else {
                ticket = in_ticket_.load(std::memory_order_relaxed);
            }
        }
    }

    bool try_pop(T& out) {
        std::uint64_t ticket = out_ticket_.load(std::memory_order_relaxed);
        Slot& slot = slots_[ticket & (N - 1)];
        std::uint64_t turn = slot.turn.load(std::memory_order_relaxed);
        if (turn != 2 * ticket + 1) {
            return false;
        }
        out_ticket_.store(ticket + 1, std::memory_order_relaxed);
        slot.turn.store(2 * (ticket + 1), std::memory_order_relaxed);
        out = slot.data;
        return true;
    }

private:
    std::atomic<std::uint64_t> in_ticket_;
    std::atomic<std::uint64_t> out_ticket_;
    std::array<Slot, N> slots_;
};
