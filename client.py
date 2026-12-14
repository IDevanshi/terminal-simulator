#!/usr/bin/env python3

import argparse
import base64
import socket
import sys
import os
import shlex
from hashlib import sha256
from common import *
import select


# parses command line arguments
def parse_args():
    parser = argparse.ArgumentParser(
        prog="client", description="client connects to server"
    )
    parser.add_argument("hostname", help="hostname of the server")
    parser.add_argument("port", type=int, help="port where server listens")
    parser.add_argument(
        "-d", "--debug", action="store_true", help="enable debugging output"
    )
    return parser.parse_args()


# Performs handshake between server and client. 
def handshake(lsock, secret):
    try:
        challenge = lsock.recv()
    except ConnectionError:
        print("Connection failed. Is the server dead?")
        sys.exit(-1)
    
    response = challenge + secret
    final_response = sha256((response).encode("ascii")).hexdigest()
    lsock.send(final_response)

    ack = lsock.recv()

    if ack == "incorrect challenge response":
        print("incorrect challenge response")
        sys.exit(1)

    if ack != "OK":
        print("Failed to connect:" + ack)
        sys.exit(1)

    print("Connected.")

# quiet=True suppresses printing of ERR messages (used for the sha256 pre-check
# before an upload, where "file does not exist" on the server is expected).
def read_response(lsock, quiet=False):
    first = lsock.recv()

    if not first:
        raise ConnectionError("Connection failed. Is the server dead?")
    if first.startswith("ERR "):
        if not quiet:
            print(first[4:])
        return None
    if not first.startswith("OK "):
        print("Protocol error")
        sys.exit(1)

    count = int(first.split()[1])

    return [lsock.recv() for _ in range(count)]


def handle_command(lsock, cmd0):
    try:
        args = shlex.split(cmd0)
    except ValueError:
        print("Invalid syntax.")
        return

    if not args:
        print("Empty command, please enter something.")
        return
    
    cmd = args[0]

    if cmd == "upload" and len(args) == 2:
        filename = args[1]

        if not os.path.isfile(filename):
            print("Local file does not exist")
            return

        with open(filename, "rb") as f:
            data = f.read()
        local_digest = sha256(data).hexdigest()

        lsock.send(f"sha256 {cmd0[len(cmd)+1:]}")
        resp = read_response(lsock, quiet=True)

        if resp and resp[0] == local_digest:
            print("Already up to date.")
            return

        lsock.send(f"upload {cmd0[len(cmd)+1:]}")
        lsock.send(base64.b64encode(data).decode("ascii"))

        resp = read_response(lsock)
        if resp:
            print(resp[0])

    elif cmd == "download" and len(args) == 2:
        filename = args[1]

        lsock.send(f"sha256 {cmd0[len(cmd)+1:]}")
        resp = read_response(lsock)

        if not resp:
            return
        remote_digest = resp[0]

        local_digest = None
        if os.path.isfile(filename):
            with open(filename, "rb") as f:
                local_digest = sha256(f.read()).hexdigest()

        if remote_digest and remote_digest == local_digest:     # Comparing the remote and local digests to see 
            print("Already up to date.")                        # if we need to download.
            return

        lsock.send(cmd0)
        resp = read_response(lsock)
        if resp:
            size = int(resp[0])
            data = base64.b64decode(resp[1])
            with open(filename, "wb") as f:
                f.write(data)
            print(f"{filename}: {size} bytes downloaded.")

    elif cmd == "clear":
        os.system("clear")

    else:
        lsock.send(cmd0)
        resp = read_response(lsock)
        if resp:
            for line in resp:
                print(line)


# main function
# - parses command line arguments
# - connects to server
# - performs handshake
# - enters a loop where it reads commands from user and sends them to server
# - if connection is lost, it prints an error message and exits
# - Can cleanly exit by pressing CTRL + C (keyboard interrupt). 
def main():
    args = parse_args()
    dbg.enabled = args.debug
    secret = get_secret()
    
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

    try:
        sock.connect((args.hostname, args.port))
        dbg("connected")
        lsock = LineSocket(sock)

        handshake(lsock, secret)

        while True:
            print("> ", end="", flush=True) 
            ready, _, _ = select.select([sys.stdin, sock], [], [])  # Wait for either user input (stdin - standard input) 
                                                                    # or server disconnect.
            if sock in ready:
                # Check if server sent anything (or disconnected), and if it disconnects, raise appropriate errors. 
                try:
                    # Peek a single byte to check connection without consuming it.
                    data = sock.recv(1, socket.MSG_PEEK)
                    if not data:
                        print("Connection failed. Is the server dead?")
                        break
                except ConnectionError:
                    print("Connection failed. Is the server dead?")
                    break
                except OSError:
                    print("Connection error.")
                    break

            if sys.stdin in ready:
                cmd = sys.stdin.readline()
                if not cmd:
                    break
                cmd = cmd.strip()
                if cmd:
                    handle_command(lsock, cmd)
                else:
                    print("Empty command, please enter something.")


    except KeyboardInterrupt:
        print("\nClient exiting...")
    except (ConnectionError, OSError) as e:
        print(f"Connection failed. Is the server dead? \n{e}")
    finally:
        sock.close()


if __name__ == "__main__":
    main()
