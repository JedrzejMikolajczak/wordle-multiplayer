CXX = g++
CXXFLAGS = -std=c++17 -Wall -Wextra -O2 -g -pthread

server: server.cpp
	$(CXX) $(CXXFLAGS) -o $@ $<

clean:
	rm -f server

.PHONY: clean
