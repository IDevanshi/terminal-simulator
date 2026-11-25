# ==============================================================================
# Copyright (C) 2026 Pavol Federl pfederl@ucalgary.ca
# Do not distribute.
# ==============================================================================

import os
import pathlib
import sys

# hardcode your secret here: (only for debugging though!)
_SECRET = None

# this file contains common code for both client and server, such as the
# LineSocket class, and the get_secret() function.
__all__ = ["dbg", "LineSocket", "get_secret"]


def dbg(*args, **kwargs):
    if not dbg.enabled:
        return
    print(dbg.prefix, *args, **kwargs)


dbg.prefix = "dbg:"
dbg.enabled = True


# returns the secret used for handshake, or exits with an error if no secret is configured
# the secret is looked up in three places, in this order:
# 1. the _SECRET variable in this file (only for debugging, do not hardcode
#    the secret in your final submission!)
# 2. the environment variable SECRET526
# 3. the .secret526 file in the source directory (the first line of the 
#    file is used as the secret)
def get_secret():
    # check if hardcoded secret is set
    if _SECRET:
        return _SECRET

    # check environment variable SECRET526
    try:
        return os.environ["SECRET526"]
    except Exception:
        pass

    # check the source directory for .secret526 file
    secret_fname = pathlib.Path(__file__).parent / ".secret526"
    try:
        with secret_fname.open() as fp:
            return fp.readline().strip()
    except Exception:
        pass

    print("No configured secret found.")
    print("Either hardcode one in common.py,")
    print("or use environment variable SECRET526,")
    print("or save one in", secret_fname)
    sys.exit(-1)

# this is a sample implementation of the LineSocket class, which provides a simple line-based 
# protocol on top of a socket. You can use this class in your client and server, # or you can
# implement your own protocol if you want. The LineSocket class has two methods: send() and recv().
# The send() method sends a string as a line to the socket, and the recv() method returns one line
# from the socket. The LineSocket class also handles buffering and line splitting, so you don't
# have to worry about that in your client and server code.  
class LineSocket:
    """Simple line based protocol.
    Only two methods: send() and recv()
    send(s) sends string s as a line to socket
    recv() returns one line from socket
    """

    MAX_LINE_LENGTH = 2**30
    MAX_READ_BUFF_SIZE = 4096

    def __init__(self, sock, *, max_line_size=120) -> None:
        self._sock = sock
        self._rbuff = ""

    def send(self, string) -> None:
        dbg(f"sending {repr(string)}")
        string += "\n"
        self._sock.sendall(string.encode("ascii", "ignore"))

    def recv(self) -> str:
        while True:
            # check if we have a full line in buffer
            first_line, sep, rest = self._rbuff.partition("\n")
            if sep:
                # full line found, remove it from buffer
                self._rbuff = rest
                if len(first_line) > self.MAX_LINE_LENGTH:
                    dbg(
                        f"received line is too long " f"(>{self.MAX_LINE_LENGTH} chars)"
                    )
                    raise ConnectionError("line too long")
                dbg(f"received line {repr(first_line)}")
                return first_line
            if len(self._rbuff) > self.MAX_LINE_LENGTH:
                dbg(f"incoming line is too long (>{self.MAX_LINE_LENGTH} chars)")
                raise ConnectionError("line too long")
            # read more data into buffer
            part = self._sock.recv(self.MAX_READ_BUFF_SIZE)
            if len(part) == 0:
                self._sock.close()
                dbg("unexpected client disconnect")
                raise ConnectionError
            dbg(f"received raw data {repr(part)}")
            self._rbuff += part.decode("ascii")
