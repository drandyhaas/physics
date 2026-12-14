# Host tests for the pure parts of the RP2040 firmware:  make -C firmware/rp2040/test
# Runs them twice: for the full unit's readout board (22 x 21 strips) and for the Mini's (8 x 8, MUON_MINI).
SRC = ../src/chanmap.c ../src/proto.c ../src/hvctl.c ../src/evbuild.c ../src/link.c ../src/ledpat.c
all: test_host test_host_mini
test_host: test_host.c $(SRC) ../src/*.h
	$(CC) -std=c11 -Wall -Wextra -Werror -O1 -o $@ test_host.c $(SRC) -lm
	./test_host
test_host_mini: test_host.c $(SRC) ../src/*.h
	$(CC) -std=c11 -Wall -Wextra -Werror -O1 -DMUON_MINI -o $@ test_host.c $(SRC) -lm
	./test_host_mini
clean:
	rm -f test_host test_host_mini
.PHONY: all clean
