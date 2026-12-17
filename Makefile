# FloraStream helper commands. Needs mpremote (pip install mpremote) for
# deploy/repl and pytest for test.

FIRMWARE := air_sensor.py command_server.py config.py hardware.py main.py \
            ms8607.py network_setup.py readings.py sensors.py settings.py \
            uploader.py watering.py

.PHONY: help test deploy repl receiver

help:
	@echo "make test      run the tests (no hardware needed)"
	@echo "make deploy    copy the firmware to a Pico W over USB and restart it"
	@echo "make repl      open the Pico W's console"
	@echo "make receiver  start the test receiver on port 8000"

test:
	python3 -m pytest -q

deploy:
	@test -f firmware/config.py || { echo "Create firmware/config.py first (see firmware/config.example.py)"; exit 1; }
	cd firmware && mpremote cp $(FIRMWARE) : + reset

repl:
	mpremote repl

receiver:
	python3 examples/print_receiver.py
