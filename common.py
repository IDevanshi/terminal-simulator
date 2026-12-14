import os
import sys


__all__ = ["dbg", "LineSocket", "get_secret"]


def dbg(*args, **kwargs):
    if not dbg.enabled:
        return
    print(dbg.prefix, *args, **kwargs)


dbg.prefix = "dbg:"
dbg.enabled = True


def get_secret():
    secret = os.environ.get("SECRET526")
    if secret:
        return secret

    print("No secret configured. Set the environment variable SECRET526, e.g.:")
    print("  SECRET526=mysecret ./server.py 5000")
    sys.exit(-1)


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
            first_line, sep, rest = self._rbuff.partition("\n")
            if sep:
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
            part = self._sock.recv(self.MAX_READ_BUFF_SIZE)
            if len(part) == 0:
                self._sock.close()
                dbg("unexpected client disconnect")
                raise ConnectionError
            dbg(f"received raw data {repr(part)}")
            try:
                self._rbuff += part.decode("ascii")
            except UnicodeDecodeError:
                raise ConnectionError("non-ascii data received")
