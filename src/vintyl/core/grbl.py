"""
Plotters on a GRBL or FluidNC board over USB (a serial port): connect,
stream a job's G-code, stop, home ($H), unlock ($X), jog ($J=).

    board = Grbl("/dev/ttyUSB0", tool_up=["M5"])
    board.connect()                       # greeting, settings ($$), state
    board.stream(job.text.splitlines(), progress, stop)
    board.close()

Streaming is GRBL's "character counting" (doc/markdown/interface.md in
gnea/grbl): as many lines go out as fit in the board's receive buffer (128
bytes; 127 used), each "ok" frees its line's bytes. FluidNC speaks the same
protocol (its greeting is "Grbl 3.x [FluidNC ...]") and has a larger buffer,
so the same count is safe there. An "ok" means a line was taken in, not
done: the job ends with a dwell (G4), which GRBL answers only when every
move before it is finished, then the state is checked to be Idle.

Stop: a feed hold (!) first, and only when the machine has come to rest
(Hold:0) a soft reset (Ctrl-X), which empties the board's buffers. A reset
while moving loses the position (alarm 3); at rest the position is kept,
so the pen can then be lifted with the profile's tool_up. An error in a
line stops the same way: with character counting the board already has the
lines after it and would go on drawing them.

Adapted from Kerfly (kerfly/core/grbl.py, branch 2.0, commit e290ecd), its
GRBL laser controller: the greeting, the settings, the status report, the
character counting and the meaning of the errors and alarms. Changed for
plotters: the stop waits for the hold before the reset and lifts the pen,
an error stops the machine, the end of a job is a dwell, no laser.

No GUI toolkit here; pyserial is imported only to open a real port.

Copyright (C) 2026 Kerfly contributors, Vintyl contributors
Licensed under the GNU General Public License v3 or later. See LICENSE.
"""
import collections
import time

from ..i18n import N_, _
from .transport import SendStopped, TransportError, access_problem

RX_BUFFER = 127               # GRBL's receive buffer is 128 bytes
BAUD = 115200
LINE_MAX = 79                 # GRBL takes up to 80 characters a line with its newline (error 11)
STALL_S = 10.0                # the board answers nothing, not even "?", this long: give up
END_DWELL = "G4 P0.01"        # answered only when every move before it is done

ERRORS = {
    "1": N_("a G-code word needs a letter and a number"),
    "2": N_("a number is not written right"),
    "3": N_("unknown $ command"),
    "8": N_("a $ command only works when the machine is idle"),
    "9": N_("G-code is locked during an alarm or a jog: unlock ($X) or home ($H)"),
    "11": N_("the line is too long"),
    "15": N_("the jog goes beyond the machine's travel"),
    "20": N_("unknown or unsupported G-code command"),
    "22": N_("no feed rate set yet"),
    "33": N_("the move's target is not valid"),
}
ALARMS = {
    "1": N_("a limit switch was hit: the position is lost, home again"),
    "2": N_("the move goes beyond the machine's travel (soft limits)"),
    "3": N_("reset while moving: the position is lost, home again"),
    "8": N_("homing failed: the limit switch was not found"),
    "9": N_("homing failed: the limit switch was not found"),
}


class GrblError(TransportError):
    """Talking to the board failed; the message is safe to show the user."""


def open_serial(port, baud):
    """The serial port (pyserial); replaced by a stand-in board in the tests."""
    try:
        import serial
    except ImportError:
        raise GrblError(_("The pyserial library is missing (needed for GRBL boards).")) from None
    try:
        return serial.serial_for_url(port, baudrate=int(baud), timeout=0.05, write_timeout=2)
    except (serial.SerialException, OSError) as e:
        text = str(e)
        if "ermission" in text or "Errno 13" in text:
            raise GrblError(access_problem(port) or _("No permission to use %s.") % port) from None
        if "No such file" in text or "Errno 2" in text:
            raise GrblError(_("%s is not there. Is the plotter connected by USB and switched on?") % port) from None
        raise GrblError(_("Cannot open %s: %s") % (port, text)) from None


def _clean(line):
    """A line as it goes to the board: without a ; comment and the spaces round it."""
    return line.split(";", 1)[0].strip()


class Grbl:
    """One GRBL or FluidNC board. tool_up: the commands that lift the pen
    (the profile's), sent after a stop."""

    GREETING_S = 2.5          # an Arduino restarts when its port is opened: this long to greet

    def __init__(self, port, baud=BAUD, tool_up=(), opener=None, clock=time.monotonic, sleep=time.sleep):
        self.port = port
        self.baud = baud
        self.tool_up = [_clean(l) for l in tool_up if _clean(l)]
        self.opener = opener or open_serial
        self.clock = clock
        self.sleep = sleep
        self.ser = None
        self.version = ""             # "Grbl 1.1h", "Grbl 3.7 [FluidNC v3.7.8 ..."
        self.settings = {}            # "$32": "0", ... (what the board says to $$)
        self.state = ""               # "Idle", "Alarm", "Hold:0", ...
        self.log = []                 # the last lines both ways, for the diagnostic report
        self.lifted = None            # after a halt: was the pen lifted
        self.position = None          # (x, y) of the head from its work zero, mm (the last status report)
        self._wco = (0.0, 0.0)        # the work zero in machine coordinates (GRBL says it now and then)
        self._buffer = b""

    def use_profile(self, profile):
        """Lift the pen after a stop with this profile's tool_up."""
        self.tool_up = [_clean(l) for l in profile.tool_up.splitlines() if _clean(l)]

    # ---- the connection ---------------------------------------------------------------
    @property
    def connected(self):
        return self.ser is not None

    @property
    def fluidnc(self):
        return "FluidNC" in self.version

    def connect(self):
        """Open the port, wait for the board's greeting, read its settings and its state."""
        self.close()
        if not self.port:
            raise GrblError(_("No port is set. Choose the cutter's port in the panel."))
        self.ser = self.opener(self.port, self.baud)
        self._buffer = b""
        try:
            greeting = self._wait_for(lambda l: l.startswith("Grbl"), self.GREETING_S)
            if greeting is None:
                self._write(b"\x18")              # a board that did not restart: a reset makes it greet
                greeting = self._wait_for(lambda l: l.startswith("Grbl"), self.GREETING_S)
            if greeting is None:
                raise GrblError(_("No GRBL or FluidNC board answered on %(port)s. Is the port right and its "
                                  "speed %(baud)d?") % {"port": self.port, "baud": self.baud})
            self.version = greeting.split("['$'")[0].strip()
            self.settings = {}
            try:
                for line in self.command("$$", timeout=3.0):
                    if line.startswith("$") and "=" in line:
                        key, value = line.split("=", 1)
                        self.settings[key.strip()] = value.split()[0] if value.split() else ""
            except GrblError:
                pass                              # in an alarm $$ still works; a board without it: no settings
            st = self.status()
            self.state = st[0] if st else ""
        except Exception:
            self.close()
            raise
        return self.version

    def close(self):
        if self.ser is not None:
            try:
                self.ser.close()
            finally:
                self.ser = None

    def _require(self):
        if self.ser is None:
            raise GrblError(_("The plotter is not connected."))
        return self.ser

    def warnings(self, profile):
        """What on this board does not go with the profile (texts for the user)."""
        out = []
        servo_on_spindle = any(_clean(l)[:2].upper() in ("M3", "M4")
                               for l in (profile.tool_up + "\n" + profile.tool_down).splitlines())
        if servo_on_spindle and self.settings.get("$32") == "1":
            out.append(_("The board is in laser mode ($32=1): a pen on the spindle output (M3) does not lift "
                         "between strokes, and on a laser board M3 switches the LASER on. If this is a pen "
                         "plotter, set $32=0."))
        return out

    # ---- lines ---------------------------------------------------------------------------
    def _write(self, data):
        try:
            self._require().write(data)
        except GrblError:
            raise
        except Exception as e:                                  # the cable pulled out, ...
            raise GrblError(_("Writing to %s failed: %s") % (self.port, e)) from None
        if data != b"?":
            self._remember(">" + data.decode("ascii", "replace").strip())

    def _remember(self, text):
        self.log = (self.log + [text])[-60:]

    def _read_line(self, timeout):
        """The next line from the board, or None after timeout seconds."""
        end = self.clock() + timeout
        while True:
            if b"\n" in self._buffer:
                line, self._buffer = self._buffer.split(b"\n", 1)
                text = line.decode("ascii", "replace").strip()
                if text:
                    if not text.startswith("<"):
                        self._remember("<" + text)
                    return text
                continue
            try:
                chunk = self._require().read(256)
            except GrblError:
                raise
            except Exception as e:
                raise GrblError(_("Reading from %s failed: %s") % (self.port, e)) from None
            if chunk:
                self._buffer += chunk
            elif self.clock() >= end:
                return None

    def _wait_for(self, wanted, timeout):
        end = self.clock() + timeout
        while True:
            line = self._read_line(max(0.0, end - self.clock()))
            if line is None:
                return None
            if wanted(line):
                return line

    @staticmethod
    def problem(line):
        """The user's text for an "error:n" or "ALARM:n" line, else None."""
        if line.startswith("error:"):
            code = line[6:].strip()
            meaning = _(ERRORS[code]) if code in ERRORS else line
            return _("The board refused a line (error %(code)s: %(text)s).") % {"code": code, "text": meaning}
        if line.startswith("ALARM:"):
            code = line[6:].strip()
            meaning = _(ALARMS[code]) if code in ALARMS else line
            return _("The board is in alarm %(code)s: %(text)s. Unlock or home the machine.") % {
                "code": code, "text": meaning}
        return None

    def command(self, text, timeout=5.0):
        """Send one line and wait for its "ok"; returns the lines the board
        answered before it. Raises GrblError on an error or an alarm."""
        self._write(text.encode("ascii") + b"\n")
        answer = []
        end = self.clock() + timeout
        while True:
            line = self._read_line(max(0.05, end - self.clock()))
            if line is None:
                raise GrblError(_("The board did not answer \"%s\".") % text)
            if line == "ok":
                return answer
            problem = self.problem(line)
            if problem:
                raise GrblError(problem)
            if not line.startswith("<"):
                answer.append(line)

    def status(self, timeout=1.0):
        """The board's status report: (state, {"MPos": "x,y,z", ...}) or None."""
        self._write(b"?")
        line = self._wait_for(lambda l: l.startswith("<"), timeout)
        if line is None:
            return None
        parts = line.strip("<>").split("|")
        fields = dict(p.split(":", 1) for p in parts[1:] if ":" in p)
        self.state = parts[0]
        self._position(fields)
        return parts[0], fields

    def _position(self, fields):
        """The head's place from work zero: WPos, or MPos less the last WCO."""
        def xy(text):
            try:
                v = [float(n) for n in text.split(",")]
                return v[0], v[1]
            except (ValueError, IndexError):
                return None
        if "WCO" in fields and xy(fields["WCO"]):
            self._wco = xy(fields["WCO"])
        if "WPos" in fields and xy(fields["WPos"]):
            self.position = xy(fields["WPos"])
        elif "MPos" in fields and xy(fields["MPos"]):
            mx, my = xy(fields["MPos"])
            self.position = (mx - self._wco[0], my - self._wco[1])

    # ---- a job ---------------------------------------------------------------------------
    def stream(self, lines, progress=None, stop=None):
        """Send G-code lines as fast as the board takes them and wait until it
        has done them all. progress(done, total) when lines are taken in;
        stop: a threading.Event, set: the machine is stopped (halt) and
        SendStopped(lines done) raised. Returns the number of lines."""
        self._require()
        lines = [_clean(l) for l in lines]
        lines = [l for l in lines if l] + [END_DWELL]
        for n, line in enumerate(lines, 1):
            if len(line) > LINE_MAX:
                raise GrblError(_("Line %(n)d is too long for GRBL (%(len)d characters, %(max)d at most): %(line)s")
                                % {"n": n, "len": len(line), "max": LINE_MAX, "line": line})
        data = [l.encode("ascii") + b"\n" for l in lines]
        total = len(data)
        pending = collections.deque()             # bytes of the lines not answered yet
        queued = sent = done = 0
        heard = asked = self.clock()
        while done < total:
            if stop is not None and stop.is_set():
                self.halt()
                raise SendStopped(done)
            while sent < total and queued + len(data[sent]) <= RX_BUFFER:
                self._write(data[sent])
                pending.append(len(data[sent]))
                queued += len(data[sent])
                sent += 1
            line = self._read_line(0.1)
            now = self.clock()
            if line is None:
                # a long move: no "ok" until the planner has room. Ask how it is
                # going once a second; nothing at all for STALL_S: the board is gone
                if now - heard > STALL_S:
                    raise GrblError(_("The board has answered nothing for %d s. Is the USB cable still in "
                                      "and the board switched on?") % STALL_S)
                if now - heard > 1.0 and now - asked > 1.0:
                    self._write(b"?")
                    asked = now
                continue
            heard = now
            if line == "ok":
                queued -= pending.popleft() if pending else 0
                done += 1
                if progress is not None:
                    progress(min(done, total - 1), total - 1)       # the closing dwell is not a line of the job
                continue
            if line.startswith("<"):
                self.state = line.strip("<>").split("|")[0]
                if self.state.startswith("Alarm"):
                    raise GrblError(_("The board went into alarm. Unlock or home the machine."))
                continue
            problem = self.problem(line)
            if problem:
                if line.startswith("error:"):
                    # the board already has the lines after this one: stop it
                    bad = lines[done] if done < total else ""
                    self.halt()
                    raise GrblError(_("%(problem)s The plotter was stopped at line %(n)d: %(line)s")
                                    % {"problem": problem, "n": done + 1, "line": bad})
                self.state = "Alarm"
                raise GrblError(problem)
        self.wait_idle(stop, total - 1)
        return total - 1

    def wait_idle(self, stop=None, lines_done=0):
        """Until the board reports Idle (the moves it took in are done).
        Stopped: SendStopped(lines_done)."""
        silent_since = self.clock()
        while True:
            if stop is not None and stop.is_set():
                self.halt()
                raise SendStopped(lines_done)
            st = self.status(timeout=0.5)
            if st is None:
                if self.clock() - silent_since > STALL_S:
                    raise GrblError(_("The board has answered nothing for %d s. Is the USB cable still in "
                                      "and the board switched on?") % STALL_S)
                continue
            silent_since = self.clock()
            if st[0].startswith("Idle"):
                return
            if st[0].startswith("Alarm"):
                raise GrblError(_("The board went into alarm. Unlock or home the machine."))
            self.sleep(0.2)

    def halt(self):
        """Stop now: feed hold, at rest a soft reset (the buffers emptied, the
        position kept), then the pen up. Returns True when the pen was lifted;
        False when the board is in alarm (moving at the reset) or did not
        answer: the pen may still be down. Kept in self.lifted."""
        self.lifted = self._halt()
        return self.lifted

    def _halt(self):
        self._write(b"!")
        end = self.clock() + STALL_S
        while self.clock() < end:
            st = self.status(timeout=0.5)
            if st is not None and (st[0] == "Hold:0" or st[0].startswith(("Idle", "Alarm"))):
                break
            self.sleep(0.05)
        self._write(b"\x18")
        self._wait_for(lambda l: l.startswith("Grbl"), 3.0)
        st = self.status()
        if st is None or st[0].startswith("Alarm"):
            return False
        try:
            for line in self.tool_up:
                self.command(line)
        except GrblError:
            return False
        return True

    # ---- the machine's buttons -------------------------------------------------------------
    def home(self):
        """Home ($H): to the limit switches; the board must have homing on ($22=1)."""
        if self.settings.get("$22") == "0":
            raise GrblError(_("Homing is switched off on this board ($22=0)."))
        self.command("$H", timeout=120.0)
        self.state = "Idle"

    def unlock(self):
        """Unlock ($X) after an alarm, without homing."""
        self.command("$X")
        st = self.status()
        self.state = st[0] if st else ""

    def jog(self, dx, dy, feed_mm_min):
        """Move the head by (dx, dy) mm of the board's own axes."""
        # + 0.0: no "-0.000" for an axis that does not move (a turned axis gives -0.0)
        self.command("$J=G91 G21 X%.3f Y%.3f F%.0f" % (dx + 0.0, dy + 0.0, feed_mm_min))

    def zero_here(self):
        """The head's place becomes the work zero (X and Y; G54, kept by the board)."""
        self.command("G10 L20 P1 X0 Y0")
        self.position = (0.0, 0.0)

    def to_zero(self):
        """The pen up, then the head to the work zero."""
        for line in self.tool_up:
            self.command(line)
        self.command("G90 G0 X0 Y0")

    def tool(self, commands):
        """Send the pen's commands (the profile's tool_up or tool_down), one a line."""
        for line in commands.splitlines():
            if _clean(line):
                self.command(_clean(line))
