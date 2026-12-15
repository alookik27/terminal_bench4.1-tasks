CXX = clang++
CXXFLAGS = -std=c++20 -O2 -Wall -Wextra -pthread

.PHONY: all tsan clean

all: stress
	./stress

stress: stress.cpp ../queue.hpp
	$(CXX) $(CXXFLAGS) stress.cpp -o stress

tsan: stress.cpp ../queue.hpp
	$(CXX) $(CXXFLAGS) -fsanitize=thread -g stress.cpp -o stress_tsan
	./stress_tsan

clean:
	rm -f stress stress_tsan
