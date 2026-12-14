# Host tests for the pure parts of the RP2040 firmware:  make -C firmware/rp2040/test
SRC = ../src/chanmap.c ../src/proto.c ../src/hvctl.c ../src/bme280_comp.c ../src/evbuild.c ../src/link.c ../src/ledpat.c
test_host: test_host.c $(SRC) ../src/*.h
	$(CC) -std=c11 -Wall -Wextra -Werror -O1 -o $@ test_host.c $(SRC) -lm
	./test_host
clean:
	rm -f test_host
.PHONY: clean
