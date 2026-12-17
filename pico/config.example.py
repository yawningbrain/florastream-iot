# FloraStream - Pico W configuration template
#
# Copy this file to `config.py`, fill in your own values and upload BOTH
# `config.py` and `main.py` to the root of the Pico W's filesystem.
# `config.py` is listed in .gitignore so your credentials never get committed.

# Wi-Fi network the Pico W joins
WIFI_SSID = "<your-wifi-ssid>"
WIFI_PASSWORD = "<your-wifi-password>"

# HTTP endpoint on the receiver (e.g. a Raspberry Pi 4B on the same LAN)
# that accepts the sensor readings as a JSON POST.
SERVER_URL = "http://<receiver-host>:<receiver-port>/receive"

# TCP port the Pico W listens on for "WATER <plant_name>" commands.
COMMAND_PORT = 5050
