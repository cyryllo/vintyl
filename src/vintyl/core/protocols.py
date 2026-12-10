"""
Cutter command languages: HPGL, DMPL and G-code (GRBL, FluidNC).

An encoder turns moves in whole machine units into the text the cutter
reads. It knows nothing about millimetres or the working area; job.py does
that and asks the encoder for its units per millimetre.

Written for Vintyl; the command sets follow the HP-GL reference and the
DMPL dialects as used by Inkcut (Jairus Martin and contributors) and
CutScape (jetpax). No code was copied from them.

Copyright (C) 2026 Vintyl contributors
Licensed under the GNU General Public License v3 or later. See LICENSE.
"""
from .profile import ProfileError, gcode_lines


def _num(v):
    """A speed or force as the cutter reads it: a whole number when it is one."""
    v = float(v)
    return "%d" % v if v == int(v) else ("%.1f" % v)


class Encoder:
    """Base class. Subclasses fill in the command text."""

    #: file extension for "save to file"
    extension = ".plt"

    def __init__(self, profile):
        self.profile = profile

    @property
    def units_per_mm(self):
        return self.profile.units_per_mm

    def begin(self):
        """Commands before the first move."""
        raise NotImplementedError

    def move(self, x, y, down):
        """Move to (x, y) machine units; down=True cuts, False travels."""
        raise NotImplementedError

    def end(self, x, y):
        """Commands after the last cut; (x, y) is where the knife is now.

        The knife is ALWAYS lifted where it stands before the travel home,
        and the job ends at the origin with the knife up. Lifting first
        matters: a travel home sent while the knife is down would cut a
        line straight across the material."""
        raise NotImplementedError


class HPGL(Encoder):
    extension = ".hpgl"

    def begin(self):
        # IN; resets the cutter to known defaults (absolute coordinates,
        # knife up). SP selects the tool; VS and FS only when the profile
        # sets them, otherwise the values on the cutter's panel stay.
        p = self.profile
        out = "IN;"
        if p.pen:
            out += "SP%d;" % p.pen
        if p.send_speed_force and p.speed_cm_s is not None:
            out += "VS%s;" % _num(p.speed_cm_s)
        if p.send_speed_force and p.force_g is not None:
            out += "FS%s;" % _num(p.force_g)
        return out

    def move(self, x, y, down):
        return "%s%d,%d;" % ("PD" if down else "PU", x, y)

    def end(self, x, y):
        # "PU x,y;" at the current point lifts the knife without moving.
        # A bare "PU;" would too, but some cutters misread it in long
        # streams (RedsailCut notes this for Redsail firmware), so the
        # coordinates are always given.
        return "PU%d,%d;PU0,0;" % (x, y)


class DMPL(Encoder):
    """Houston Instrument DMPL, as used by many vinyl cutters.

    Mode 1 starts with ";:HAEC1": EC1 sets the unit to 0.001 inch, so the
    units are fixed at 1000 per inch whatever the profile says (Inkcut
    keeps its HPGL scale here and cuts 2% too big). Mode 3 starts with
    " ;:H A L0 " and leaves the cutter's own unit, taken from the profile.
    """
    extension = ".dmpl"

    INIT = {1: ";:HAEC1 ", 3: " ;:H A L0 "}

    @property
    def units_per_mm(self):
        if self.profile.dmpl_mode == 1:
            return 1000.0 / 25.4
        return self.profile.units_per_mm

    def begin(self):
        p = self.profile
        out = self.INIT[p.dmpl_mode]
        if p.pen and p.pen != 1:
            out += "P%d " % p.pen
        if p.send_speed_force and p.speed_cm_s is not None:
            out += "V%s " % _num(p.speed_cm_s)
        if p.send_speed_force and p.force_g is not None:
            out += "BP%s " % _num(p.force_g)
        return out

    def move(self, x, y, down):
        return "%s%d,%d " % ("D" if down else "U", x, y)

    def end(self, x, y):
        return "U%d,%d U0,0 " % (x, y)


class GCode(Encoder):
    """G-code for plotters on a GRBL or FluidNC board (sent in step 3, saved
    as a file now): millimetres, absolute (G21 G90), travels G0, drawing G1
    at the profile's speed as F in mm/min.

    The pen (or the knife) goes up and down with the profile's own commands
    (tool_up, tool_down: a servo on the spindle output, the Z axis, a
    solenoid), each followed by a pause G4 P<seconds> when tool_delay_s is
    set. F is written on the first G1 after every lowering: a tool_down such
    as "G1 Z0 F1000" sets its own feed, which would stay for the drawing.

    Coordinates come in micrometres (units_per_mm 1000, whatever the
    profile's units say) and are written as mm with up to 3 decimals.

    The encoder keeps where the tool is and whether it is down, so a lift
    where it stands (job.py lifts before every travel) gives no empty move.
    """
    extension = ".gcode"

    def __init__(self, profile):
        super().__init__(profile)
        self._down = None            # not known yet: the first move says
        self._pos = None
        self._feed_due = True

    @property
    def units_per_mm(self):
        return 1000.0

    @staticmethod
    def _mm(v):
        text = "%d.%03d" % divmod(int(v), 1000) if v >= 0 else "-" + GCode._mm(-v)
        return text.rstrip("0").rstrip(".")

    def _lines(self, lines):
        return "".join(line + "\n" for line in lines)

    def _tool(self, down):
        p = self.profile
        lines = gcode_lines(p.tool_down if down else p.tool_up)
        if p.tool_delay_s > 0:
            lines.append("G4 P%s" % _num_g(p.tool_delay_s))
        self._down = down
        if down:
            self._feed_due = True
        return self._lines(lines)

    def begin(self):
        # the tool up first of all: a pen left down would draw the first travel
        return self._lines(["G21", "G90"] + gcode_lines(self.profile.gcode_start)) + self._tool(False)

    def move(self, x, y, down):
        out = ""
        if down != self._down:
            out += self._tool(down)
        if (x, y) == self._pos:
            return out
        self._pos = (x, y)
        if not down:
            return out + "G0 X%s Y%s\n" % (self._mm(x), self._mm(y))
        line = "G1 X%s Y%s" % (self._mm(x), self._mm(y))
        if self._feed_due:
            line += " F%s" % _num_g(self.profile.speed_cm_s * 600.0)
            self._feed_due = False
        return out + line + "\n"

    def end(self, x, y):
        out = self.move(x, y, False)            # up where it stands, then home
        if self._pos != (0, 0):
            out += "G0 X0 Y0\n"
            self._pos = (0, 0)
        return out + self._lines(gcode_lines(self.profile.gcode_end))


def _num_g(v):
    """A G-code number: no needless decimals (3000, 0.25)."""
    return ("%.3f" % float(v)).rstrip("0").rstrip(".")


ENCODERS = {"hpgl": HPGL, "dmpl": DMPL, "gcode": GCode}


def encoder_for(profile):
    try:
        return ENCODERS[profile.language](profile)
    except KeyError:
        raise ProfileError("Unknown language \"%s\"." % profile.language) from None
