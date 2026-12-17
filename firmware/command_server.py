# FloraStream - TCP server for "WATER <plant>" commands

import socket

try:
    import asyncio
except ImportError:  # Older MicroPython builds
    import uasyncio as asyncio

CLIENT_TIMEOUT_S = 2  # Give up on a client that connects but sends nothing
EAGAIN = 11           # errno for "no pending connection" on a non-blocking socket

USAGE = "ERROR: Invalid command format. Use 'WATER <Plant_Name>'."


def parse_command(message):
    """Return the plant name from 'WATER <plant>', or None if malformed."""
    parts = message.split()
    if len(parts) != 2 or parts[0].upper() != "WATER":
        return None
    return parts[1]


def handle_command(message, find_sensor, watering):
    """Validate a command, start watering if allowed, and return the reply."""
    plant_name = parse_command(message)
    if plant_name is None:
        return USAGE
    sensor = find_sensor(plant_name)
    if sensor is None:
        return "ERROR: Invalid plant name '{}'.".format(plant_name)
    started, reason = watering.start(sensor)
    if not started:
        return "ERROR: Cannot water {}: {}.".format(plant_name, reason)
    return "SUCCESS: Watering Plant {} initiated.".format(plant_name)


def reply_to(data, find_sensor, watering):
    """Decode raw bytes from a client and handle them as a command."""
    try:
        message = data.decode().strip()
    except ValueError:  # Not valid UTF-8 (UnicodeError is a ValueError)
        return USAGE
    print("Received message: '{}'".format(message))
    return handle_command(message, find_sensor, watering)


async def receive(client, timeout_s, poll_s=0.05):
    """Read one message without blocking the other tasks (b"" on timeout).

    A running watering cycle depends on the event loop to enforce its time
    limit, so a slow or silent client must never block it.
    """
    client.setblocking(False)
    waited_s = 0
    while waited_s < timeout_s:
        try:
            return client.recv(1024)
        except OSError as error:
            if error.args[0] != EAGAIN:
                raise
        await asyncio.sleep(poll_s)
        waited_s += poll_s
    print("Client sent nothing within {} s".format(timeout_s))
    return b""


async def serve(port, find_sensor, watering):
    """Accept one command per connection, forever."""
    address = socket.getaddrinfo("0.0.0.0", port)[0][-1]
    server = socket.socket()
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(address)
    server.listen(1)
    server.setblocking(False)
    print("TCP server listening on port {}...".format(port))

    while True:
        try:
            client, client_address = server.accept()
        except OSError as error:
            if error.args[0] != EAGAIN:
                print("TCP server error:", error)
            await asyncio.sleep(0.1)
            continue

        print("Accepted connection from", client_address)
        try:
            data = await receive(client, CLIENT_TIMEOUT_S)
            if data:
                reply = reply_to(data, find_sensor, watering)
                client.send(reply.encode())  # Short reply: fits the empty send buffer
                await asyncio.sleep(0.1)  # Let the client read the reply
        except Exception as error:  # One bad client must never stop the server
            print("Client error:", error)
        finally:
            client.close()
        await asyncio.sleep(0.1)
