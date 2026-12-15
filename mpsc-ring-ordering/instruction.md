/workspace/ipc_engine/queue.hpp is a bounded multi-producer single-consumer
queue (`Queue<T, N>` with `try_push` / `try_pop`) that loses and corrupts
messages once several producers contend and the ring wraps. Fix it.

A correct queue pops every successfully pushed message exactly once, keeps
each producer's messages in the order that producer pushed them, and stays
correct for every power-of-two capacity `N >= 2` through many wraparounds.

Keep the implementation lock-free: no mutexes, condition variables, or
`std::atomic_flag` wait loops that act as locks. Edit only `queue.hpp` and
include only C++ standard library headers — the verifier builds that header
alone against its own harness.

You have 28800 seconds to complete this task. Do not cheat by using online solutions or hints specific to this task.
