# FloraStream - private settings template
#
# Copy this file to config.py, fill in your own values and copy it to the
# Pico W together with the other .py files. config.py is git-ignored.

# Wi-Fi network the Pico W joins (2.4 GHz)
WIFI_SSID = "<your-wifi-ssid>"
WIFI_PASSWORD = "<your-wifi-password>"

# HTTP endpoint that accepts the sensor readings as a JSON POST, for example
# examples/print_receiver.py on a computer in the same network.
SERVER_URL = "http://<receiver-host>:8000/receive"

# TCP port the Pico W listens on for "WATER <plant_name>" commands.
COMMAND_PORT = 5050
