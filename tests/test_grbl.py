"""
Tests of the GRBL / FluidNC connection (vintyl.core.grbl) with a stand-in
board (tests/fake_grbl.py): the greeting, the settings, character counting
within the receive buffer, the end of a job, errors, alarms and Stop.

Copyright (C) 2026 Vintyl contributors
Licensed under the GNU General Public License v3 or later. See LICENSE.
"""
import os
import sys
import threading

import pytest

sys.path.insert(0, os.path.dirname(__file__))
from fake_grbl import FakeGrbl, opener  # noqa: E402

from vintyl.core import grbl  # noqa: E402
from vintyl.core.grbl import Grbl, GrblError  # noqa: E402
from vintyl.core.job import build_job  # noqa: E402
from vintyl.core.profile import Profile  # noqa: E402
from vintyl.core.transport import SendStopped  # noqa: E402


def board_and_grbl(**fake):
    board = FakeGrbl(**fake)
    g = Grbl("/dev/ttyUSB0", tool_up=["M5"], opener=opener(board))
    g.GREETING_S = 0.2
    return board, g


def plotter(**changes):
    values = dict(name="plotter", width_mm=200, length_mm=200, language="gcode", tool_up="M5",
                  tool_down="M3 S90", tool_delay_s=0.1, speed_cm_s=5)
    values.update(changes)
    return Profile(**values).validate()


def a_job(paths=40):
    """Many short paths: far more than the receive buffer holds."""
    polys = [[(10 + i, 10), (10 + i, 30), (11 + i, 30)] for i in range(paths)]
    return build_job(polys, plotter()).text.splitlines()


# ---- connecting -------------------------------------------------------------------------

def test_connect_reads_the_greeting_the_settings_and_the_state():
    board, g = board_and_grbl(settings={"$32": "1"})
    assert g.connect() == "Grbl 1.1h" and g.connected and not g.fluidnc
    assert g.settings["$32"] == "1" and g.settings["$22"] == "1"
    assert g.state == "Idle" and board.lines == ["$$"]
    g.close()
    assert board.closed and not g.connected


def test_fluidnc_is_known_by_its_greeting():
    board, g = board_and_grbl(fluidnc=True)
    assert g.connect().startswith("Grbl 3.7 [FluidNC") and g.fluidnc


def test_a_board_that_did_not_restart_is_reset_to_greet():
    board, g = board_and_grbl(greets=False)
    g.connect()
    assert board.realtime[0] == "reset" and g.version == "Grbl 1.1h"


def test_no_board_says_which_port_and_speed():
    class Silent:
        def write(self, data):
            return len(data)

        def read(self, n=1):
            return b""

        def close(self):
            pass
    g = Grbl("/dev/ttyUSB3", opener=lambda port, baud: Silent())
    g.GREETING_S = 0.05
    with pytest.raises(GrblError, match="ttyUSB3.*115200"):
        g.connect()
    assert not g.connected


def test_an_alarm_at_the_start_is_seen():
    board, g = board_and_grbl(state="Alarm")
    g.connect()
    assert g.state == "Alarm"


def test_laser_mode_is_pointed_out_for_a_pen_on_the_spindle_output():
    board, g = board_and_grbl(settings={"$32": "1"})
    g.connect()
    assert "$32=0" in g.warnings(plotter())[0]
    assert g.warnings(plotter(tool_up="G0 Z5", tool_down="G1 Z0 F500")) == []
    board, g = board_and_grbl(settings={"$32": "0"})
    g.connect()
    assert g.warnings(plotter()) == []


def test_a_missing_port_says_so():
    with pytest.raises(GrblError, match="not there"):
        grbl.open_serial("/dev/ttyUSB-vintyl-none", 115200)


# ---- streaming -----------------------------------------------------------------------------

def test_the_whole_job_arrives_in_order_without_overflowing_the_buffer():
    board, g = board_and_grbl(busy_reads=3)
    g.connect()
    lines = a_job()
    seen = []
    assert g.stream(lines, progress=lambda done, total: seen.append((done, total))) == len(lines)
    assert board.lines[1:] == lines + [grbl.END_DWELL]
    assert not board.overflow and 100 < board.max_rx <= 128      # the buffer is really used
    assert seen[-1] == (len(lines), len(lines))
    assert board.state == "Idle"


def test_the_end_waits_until_the_board_has_done_every_move():
    """The dwell is answered only when the moves before it are done, and Idle is checked after it."""
    board, g = board_and_grbl(busy_reads=50)
    g.connect()
    g.stream(a_job(3))
    assert board.lines[-1] == grbl.END_DWELL and board.state == "Idle"
    assert "?" in board.realtime


def test_comments_and_blank_lines_are_not_sent():
    board, g = board_and_grbl()
    g.connect()
    g.stream(["G21 ; millimetres", "", "   ", "; only a comment", "G90"])
    assert board.lines[1:] == ["G21", "G90", grbl.END_DWELL]


def test_a_too_long_line_is_refused_before_anything_is_sent():
    board, g = board_and_grbl()
    g.connect()
    with pytest.raises(GrblError, match="Line 2 is too long"):
        g.stream(["G21", "G1 X1 " + "Y1 " * 40])
    assert board.lines == ["$$"]


def test_an_error_stops_the_plotter_and_names_the_line():
    lines = a_job()
    n = next(i for i, l in enumerate(lines) if i >= 20 and lines.count(l) == 1)
    bad = lines[n]
    board, g = board_and_grbl(busy_reads=1000, errors={bad: 22})
    g.connect()
    with pytest.raises(GrblError) as e:
        g.stream(lines)
    text = str(e.value)
    assert "error 22" in text and "no feed rate" in text and bad in text and "line %d:" % (n + 1) in text
    # the board had the lines after it: it is stopped (hold, then a reset at rest) and the pen lifted
    assert board.realtime.index("!") < board.realtime.index("reset")
    assert board.state == "Idle" and board.lines[-1] == "M5"


def test_an_alarm_while_drawing_is_reported():
    lines = a_job(5)
    board, g = board_and_grbl(alarms={lines[8]: 1})
    g.connect()
    with pytest.raises(GrblError, match="alarm 1.*limit switch"):
        g.stream(lines)
    assert g.state == "Alarm"


def test_locked_by_an_alarm_says_what_to_do():
    board, g = board_and_grbl(state="Alarm")
    g.connect()
    with pytest.raises(GrblError, match=r"unlock \(\$X\) or home"):
        g.stream(a_job(2))


# ---- Stop ------------------------------------------------------------------------------------

def test_stop_holds_resets_at_rest_and_lifts_the_pen():
    board, g = board_and_grbl(busy_reads=10000, hold_reports=3)
    g.connect()
    stop = threading.Event()
    lines = a_job()

    def progress(done, total):
        if done == 10:
            stop.set()
    with pytest.raises(SendStopped) as e:
        g.stream(lines, progress=progress, stop=stop)
    assert e.value.args[0] == 10
    # the reset came only once the machine was at rest (Hold:0): no alarm, the position kept
    assert board.realtime.index("!") < board.realtime.index("reset")
    assert board.state == "Idle" and board.lines[-1] == "M5"
    assert grbl.END_DWELL not in board.lines


def test_stop_while_waiting_for_the_last_moves():
    board, g = board_and_grbl(busy_reads=100000)
    g.connect()
    stop = threading.Event()

    def progress(done, total):
        if done == total:
            stop.set()
    with pytest.raises(SendStopped):
        g.stream(a_job(2), progress=progress, stop=stop)
    assert "reset" in board.realtime and board.lines[-1] == "M5"


def test_a_reset_while_moving_is_an_alarm_and_the_pen_is_not_said_to_be_up():
    """A board that never comes to rest in the hold: reset anyway after the wait, alarm 3."""
    board, g = board_and_grbl(busy_reads=100000, hold_reports=10 ** 9)
    g.connect()
    board.state = "Run"
    grbl_stall, grbl.STALL_S = grbl.STALL_S, 0.3
    try:
        assert g.halt() is False
    finally:
        grbl.STALL_S = grbl_stall
    assert board.state == "Alarm"


# ---- the machine's buttons --------------------------------------------------------------------

def test_home_unlock_and_jog():
    board, g = board_and_grbl(state="Alarm")
    g.connect()
    g.unlock()
    assert g.state == "Idle"
    g.jog(5, -2.5, 3000)
    assert board.lines[-1] == "$J=G91 G21 X5.000 Y-2.500 F3000" and board.pos == [5.0, -2.5]
    g.home()
    assert board.lines[-1] == "$H" and board.pos == [0.0, 0.0]


def test_home_without_homing_says_so():
    board, g = board_and_grbl(settings={"$22": "0"})
    g.connect()
    with pytest.raises(GrblError, match=r"\$22=0"):
        g.home()


def test_zero_here_to_zero_and_the_head_from_work_zero():
    board, g = board_and_grbl()
    g.connect()
    g.jog(30, 40, 3000)
    g.zero_here()
    assert board.lines[-1] == "G10 L20 P1 X0 Y0" and board.wco == [30.0, 40.0]
    g.jog(5, 6, 3000)
    g.status()
    assert g.position == pytest.approx((5.0, 6.0))          # MPos 35,46 less the work zero 30,40
    g.to_zero()
    assert board.lines[-2:] == ["M5", "G90 G0 X0 Y0"] and board.pos == [30.0, 40.0]
    g.status()
    assert g.position == pytest.approx((0.0, 0.0))


def test_the_pen_goes_up_and_down_with_the_profiles_commands():
    board, g = board_and_grbl()
    g.connect()
    g.tool("M3 S90\nG4 P0.2\n")
    g.tool("M5")
    assert board.lines[-3:] == ["M3 S90", "G4 P0.2", "M5"]


def test_the_arrows_move_the_head_as_the_screen_shows_it():
    """The built-in plotters (origin at the front left): right on the screen
    (across the material, -y) is +X; up on the screen (away, +x) is +Y.
    A cutter (no swap, no turn): material and machine are the same."""
    from vintyl.core import profile as prof
    from vintyl.core.job import machine_delta
    p = prof.load_builtin("grbl-servo")
    assert machine_delta(p, 0, -10) == (10, 0)                # right
    assert machine_delta(p, 10, 0) == (0, 10)                 # up (away from the front)
    assert machine_delta(Profile(name="c"), 10, -5) == (10, -5)
