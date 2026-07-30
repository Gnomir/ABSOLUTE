CXX      = g++
CXXFLAGS = -Wall -Wextra -std=c++17 -Wno-unused-parameter

.PHONY: all test clean

all: aqoe.hpp

tests/test_aqoe.exe: tests/test_aqoe.cpp aqoe.hpp
	$(CXX) $(CXXFLAGS) tests/test_aqoe.cpp -o tests/test_aqoe.exe

test: tests/test_aqoe.exe
	tests/test_aqoe.exe

clean:
	-del /Q tests\test_aqoe.exe 2>nul
