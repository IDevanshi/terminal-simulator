#!/bin/env python3


import argparse
import base64
import pathlib
import socket
import secrets
import subprocess
from common import *
from hashlib import sha256
import os
import shlex
import string


def parse_args():
    """parses command line arguments"""
    parser = argparse.ArgumentParser(
        prog="server", description="server that the client connects to"
    )
    parser.add_argument("port", type=int, help="port where server listens")
    parser.add_argument(
        "-d", "--debug", action="store_true", help="enable debugging output"
    )
    return parser.parse_args()


# Performs handshake between server and client. 
def handshake(lsock: LineSocket, secret: str):
    dbg("executing handshake")

    challenge = secrets.token_hex(8)
    lsock.send(challenge)
    expected_answer = challenge + secret
    final_expected_answer = sha256((expected_answer).encode("ascii")).hexdigest()
    dbg("expecting reply", final_expected_answer)
    line = lsock.recv()

    if line != final_expected_answer:
        lsock.send("incorrect challenge response")
        lsock._sock.close()
        dbg("handshake failure")
        raise ConnectionAbortedError

    lsock.send("OK")
    dbg("handshake succeess")


# Checks if the file/dir name is valid (all printable ascii characters except forward slash (/)).
def is_valid_name(name: str):
    if "/" in name:
        return False
    for ch in name:
        if ch not in string.printable or ch in "\r\n":
            return False
    return True

def send_ok(lsock, lines):              # Made this function to help me organize accepted vs not-accepted responses. 
    lsock.send(f"OK {len(lines)}")
    for line in lines:
        lsock.send(line)

def send_err(lsock, msg):               # Error message for the not-accepted responses, and not sending anything but the error  
    lsock.send(f"ERR {msg}")            # message, without crashing since that section is also worth a lot of marks. 

def execute_command(lsock, cmd0):       # I added the lsock parameter so I can send any return message cleanly using the helpers ^.
                                        # And because upload command needed to receive info, and it would not work the other way.
    try:
        # For the shlex module usage, I got the inspiration from here: https://edstem.org/us/courses/92393/discussion/7675357
        # as I searched it up to see its usage, and decided to use it.
        args = shlex.split(cmd0)
    except ValueError:
        send_err(lsock, "Invalid syntax.")
        return

    if not args:
        send_err(lsock, "empty line? really?")
        return

    cmd = args[0]       # First argument of the client input is the command itself. 

    if cmd == "ls":
        try:
            result = subprocess.run(
                ["ls"] + args[1:], capture_output=True, text=True
            )
            output = (result.stdout + result.stderr).splitlines()
            send_ok(lsock, output if output else [""])
        except Exception as e:
            send_err(lsock, str(e))

    elif cmd == "pwd":
        send_ok(lsock, [str(pathlib.Path.cwd())])

    elif cmd == "cd":
        if len(args) != 2:
            send_err(lsock, "Expected format (get it right): cd <dirname>")
            return

        dirname = args[1]

        # allow absolute paths like "/" but still block weird characters
        if dirname != "/" and not is_valid_name(dirname):
            send_err(lsock, "Invalid directory name")
            return
        try:
            os.chdir(dirname)
            send_ok(lsock, [str(pathlib.Path.cwd())])
        except Exception as e:
            send_err(lsock, str(e))

    elif cmd == "cat":
        if len(args) != 2:
            send_err(lsock, "Expected format (get it right): cat <filename>")
            return
        filename = args[1]
        if not is_valid_name(filename):
            send_err(lsock, "Invalid filename, maybe a typo?")
            return
        if not os.path.isfile(filename):
            send_err(lsock, "File does not exist, maybe a typo?")
            return
        try:
            with open(filename, "rb") as f:
                data = f.read()
            text = data.decode("ascii", errors="replace").splitlines()
            send_ok(lsock, text)
        except Exception as e:
            send_err(lsock, str(e))

    elif cmd == "sha256":
        if len(args) != 2:
            send_err(lsock, "Expected format: sha256 <filename>")
            return
        
        filename = args[1]

        if not os.path.isfile(filename):
            send_err(lsock, "File does not exist, maybe a typo?")
            return
        
        try:
            h = sha256()
            with open(filename, "rb") as f:
                for block in iter(lambda: f.read(4096), b""):
                    h.update(block)
            send_ok(lsock, [h.hexdigest()])                     # Sends the hash digest to send_ok. 
        except Exception as e:
            send_err(lsock, str(e))

    elif cmd == "download":
        if len(args) != 2:
            send_err(lsock, "Expected format: download <filename>")
            return
        
        filename = args[1]

        if not os.path.isfile(filename):                            # Checks if the file exists or not (in that path). 
            send_err(lsock, "File does not exist, maybe a typo?")
            return
        
        try:    # Read bytes mode so we can encode and decode the data. 
            with open(filename, "rb") as f:
                data = f.read()
            encoded = base64.b64encode(data).decode("ascii")
            send_ok(lsock, [str(len(data)), encoded])
        except Exception as e:
            send_err(lsock, str(e))

    elif cmd == "upload":
        if len(args) != 2:
            send_err(lsock, "Expected format: upload <filename>")
            return
        
        filename = args[1]

        if not is_valid_name(filename):
            send_err(lsock, "Invalid filename, maybe a typo?")
            return

        try:
            encoded = lsock.recv()
            if not encoded:
                send_err(lsock, "No data received.")
                return

            data = base64.b64decode(encoded)

            # If file already exists, compare contents.
            local_file = pathlib.Path(filename)
            if local_file.is_file():
                h_existing = sha256()
                with open(filename, "rb") as f:
                    for block in iter(lambda: f.read(4096), b""):
                        h_existing.update(block)

                h_incoming = sha256(data).hexdigest()

                if h_existing.hexdigest() == h_incoming:
                    send_ok(lsock, ["Already up to date."])
                    return

            with open(filename, "wb") as f:          # Writing to the file (the encoded bytes). 
                f.write(data)

            send_ok(lsock, [f"{filename}: {len(data)} bytes uploaded."])

        except Exception as e:
            send_err(lsock, str(e))
    
    elif cmd == "clear":
        lsock.send("\033[2J\033[H")         # I found this way of clearing a terminal from a reddit post as os.system("clear") wasn't
                                            # working here for reasons I don't get: 
        # https://www.reddit.com/r/C_Programming/comments/1ez0vhl/whats_the_most_efficient_way_to_clear_the_terminal/

        # send_ok(lsock, ["CLI cleared."])

    else:
        send_err(lsock, f"Unknown command {cmd}")


def serve_client(sock, secret):
    lsock = LineSocket(sock)
    try:
        handshake(lsock, secret)
        while True:
            cmd = lsock.recv()
            if not cmd:
                raise ConnectionError
            execute_command(lsock, cmd)
    except ConnectionError:
        pass
    finally:
        sock.close()


# main function
# - parses command line arguments
# - starts a server socket and listens for incoming connections
# - for each incoming connection, it performs a handshake,
# - then enters a loop where it reads requests from the client, executes them, and sends
#   responses back to the client
# - if connection is lost, it prints an error message and waits for the next connection
# - Can cleanly exit by pressing CTRL + C (keyboard interrupt). 
def main():
    args = parse_args()
    dbg.enabled = args.debug
    secret = get_secret()
    dbg(f"using {secret=}")
    my_hostname = socket.gethostname()
    dbg(f"starting server on port {args.port}")

    try:
        with socket.create_server(("", args.port), backlog=1, reuse_port=True) as ss:
            while True:
                dbg("")
                dbg(
                    "=== listening =========================================================="
                )
                dbg("connect with:")
                dbg(f"  SECRET526={secret} ./client.py {my_hostname} {args.port}")
                dbg(f"  nc {my_hostname} {args.port}")

                client_socket, client_addr = ss.accept()
                dbg(f"client connected from {client_addr}")

                serve_client(client_socket, secret)

    except KeyboardInterrupt:
        print("\nServer shutting down...")


if __name__ == "__main__":
    main()
