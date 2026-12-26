"""VICE's text monitor, for the tools that step the game frame by frame."""
import re, socket, time

PROMPT = re.compile(rb"\(C:\$\w+\) $")
STOPPED = re.compile(rb"#\d+ \(Stop on.*\(C:\$\w+\) $", re.S)


class Monitor:
    """VICE's text monitor, with the machine stopped between commands."""
    def __init__(self, port):
        for _ in range(100):
            try: self.s = socket.create_connection(("127.0.0.1", port), 8); break
            except OSError: time.sleep(.1)
        else: raise SystemExit("VICE does not answer")
        self.cmd("")

    def cmd(self, line, until=PROMPT):
        """-> everything up to the next prompt"""
        self.s.sendall(line.encode() + b"\n"); buf = b""
        while not until.search(buf): buf += self.s.recv(65536)
        return buf.decode("latin1")

    def go(self):
        """Runs to the next breakpoint. Prompts left over from earlier commands do not count."""
        return self.cmd("x", STOPPED)
