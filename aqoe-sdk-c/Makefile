CC      = gcc
CFLAGS  = -Wall -Wextra -std=c99 -Wno-unused-parameter

.PHONY: all test clean

all: aqoe.o

aqoe.o: aqoe.c aqoe.h
	$(CC) $(CFLAGS) -c aqoe.c -o aqoe.o

tests/test_aqoe.exe: tests/test_aqoe.c aqoe.c aqoe.h
	$(CC) $(CFLAGS) tests/test_aqoe.c aqoe.c -o tests/test_aqoe.exe -lm

test: tests/test_aqoe.exe
	tests/test_aqoe.exe

clean:
	-del /Q aqoe.o tests\test_aqoe.exe 2>nul
