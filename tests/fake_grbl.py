"""
A stand-in GRBL 1.1 board for the tests (vintyl.core.grbl's opener).

Adapted from Kerfly (tests/fakes.py, FakeGrbl, branch 2.0, commit 8b04760).
Changed: the board takes in its lines when it is read from, one line a
read, like a real board that is busy drawing, so the receive buffer really
fills up (more than 128 bytes in it is an overflow); a soft reset while
running is alarm 3, at rest after a hold it keeps the position; errors and
alarms on chosen lines; FluidNC's greeting.

Copyright (C) 2026 Kerfly contributors, Vintyl contributors
Licensed under the GNU General Public License v3 or later. See LICENSE.
"""


class FakeGrbl:
    """Greets on opening (greets=False: only after a Ctrl-X), answers each
    line "ok" when read from ("error:20" for an unknown command, "error:N"
    for a line in errors={line: N}, "ALARM:N" for alarms={line: N}),
    reports its state to "?", holds on "!" (Hold:1 for hold_reports reports,
    then Hold:0), resumes on "~", resets on Ctrl-X. A move keeps it Run for
    busy_reads reads; a dwell (G4) is taken in only when it is not Run,
    as GRBL answers a dwell when every move before it is done."""

    def __init__(self, greets=True, settings=None, busy_reads=0, hold_reports=1, errors=None, alarms=None,
                 fluidnc=False, state="Idle"):
        self.settings = {"$22": "1", "$30": "1000", "$32": "0"}
        self.settings.update(settings or {})
        self.fluidnc = fluidnc
        self.out = b""
        self.lines = []             # every line taken in, in order
        self.realtime = []          # "?", "!", "~", "reset"
        self.state = state
        self.overflow = False
        self.closed = False
        self.busy_reads = busy_reads
        self.hold_reports = hold_reports
        self.errors = errors or {}
        self.alarms = alarms or {}
        self.max_rx = 0             # the most bytes ever waiting in the receive buffer
        self._busy = 0
        self._holding = 0
        self._rx = b""              # received, not taken in yet
        self.pos = [0.0, 0.0]       # machine coordinates
        self.wco = [0.0, 0.0]       # the work zero in machine coordinates (G10 L20 P1)
        if greets:
            self._greet()

    def _greet(self):
        if self.fluidnc:
            self.out += b"\r\nGrbl 3.7 [FluidNC v3.7.8 (noradio) '$' for help]\r\n"
        else:
            self.out += b"\r\nGrbl 1.1h ['$' for help]\r\n"

    # pyserial's methods vintyl.core.grbl uses
    def write(self, data):
        for byte in data:
            c = bytes([byte])
            if c == b"?":
                self.realtime.append("?")
                self.out += ("<%s|MPos:%.3f,%.3f,0.000|FS:0,0|WCO:%.3f,%.3f,0.000>\r\n"
                             % (self._report(), *self.pos, *self.wco)).encode()
            elif c == b"!":
                self.realtime.append("!")
                if self.state == "Run":
                    self.state = "Hold"
                    self._holding = self.hold_reports
            elif c == b"~":
                self.realtime.append("~")
                if self.state == "Hold":
                    self.state = "Run"
            elif c == b"\x18":
                self.realtime.append("reset")
                # moving at the reset: the position is lost (alarm 3); at rest it is kept
                self.state = "Alarm" if self.state == "Run" or (self.state == "Hold" and self._holding) else "Idle"
                self._rx = b""
                self._busy = 0
                self._greet()
                if self.state == "Alarm":
                    self.out += b"ALARM:3\r\n"
            else:
                self._rx += c
                self.max_rx = max(self.max_rx, len(self._rx))
                if len(self._rx) > 128:
                    self.overflow = True
        return len(data)

    def _report(self):
        if self.state == "Hold":
            if self._holding > 0:
                self._holding -= 1
                return "Hold:1"
            return "Hold:0"
        return self.state

    def _take_line(self):
        if b"\n" not in self._rx or self.state == "Hold":
            return
        line = self._rx.split(b"\n", 1)[0].decode().strip()
        if line.startswith("G4") and self.state == "Run":
            return
        self._rx = self._rx.split(b"\n", 1)[1]
        self.lines.append(line)
        if line in self.errors:
            self.out += b"error:%d\r\n" % self.errors[line]
            return
        if line in self.alarms:
            self.state = "Alarm"
            self.out += b"ALARM:%d\r\n" % self.alarms[line]
            return
        if self.state == "Alarm" and line not in ("$X", "$H", "$$") and not line.startswith("$J"):
            self.out += b"error:9\r\n"
            return
        if line == "$$":
            for k, v in self.settings.items():
                self.out += ("%s=%s\r\n" % (k, v)).encode()
        elif line == "$X":
            self.state = "Idle"
        elif line == "$H":
            self.pos = [0.0, 0.0]
            self.state = "Idle"
        elif line.startswith("$J="):
            words = dict((w[0], float(w[1:])) for w in line[3:].split() if w[0] in "XY")
            self.pos[0] += words.get("X", 0.0)
            self.pos[1] += words.get("Y", 0.0)
        elif line[:1] in ("G", "M"):
            tokens = line.split()
            words = dict((w[0], float(w[1:])) for w in tokens if w[:1] in "XY")
            if tokens[:2] == ["G10", "L20"]:              # this place becomes the work zero
                self.wco = [self.pos[0] - words.get("X", 0.0), self.pos[1] - words.get("Y", 0.0)]
            elif ("G0" in tokens or "G1" in tokens) and words:
                self.pos = [self.wco[0] + words.get("X", self.pos[0] - self.wco[0]),
                            self.wco[1] + words.get("Y", self.pos[1] - self.wco[1])]
                if self.busy_reads:
                    self._busy = self.busy_reads
                    self.state = "Run"
        else:
            self.out += b"error:20\r\n"
            return
        self.out += b"ok\r\n"

    def read(self, n=1):
        if self.state == "Run":
            self._busy -= 1
            if self._busy <= 0:
                self.state = "Idle"
        if not self.out:
            self._take_line()
        data, self.out = self.out[:n], self.out[n:]
        return data

    def close(self):
        self.closed = True


def opener(board):
    """An opener for vintyl.core.grbl.Grbl that gives this board."""
    return lambda port, baud: board
