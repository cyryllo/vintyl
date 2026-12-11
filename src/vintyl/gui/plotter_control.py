"""
The plotter's control window, for a GRBL or FluidNC board (G-code
profiles): connect, the board's state and the head's place, home ($H),
unlock ($X), move the head with arrows (as the screen shows the material),
make its place the zero, back to zero, the pen up and down.

Every command runs in a thread of its own (BoardTask): homing takes up to
two minutes, a board that does not answer up to a few seconds, and the
window must not freeze meanwhile. One command at a time, and none while a
job is being sent to the board (the job's thread has it then).

The window does not own the board: the main window keeps it connected for
the jobs too (MainWindow._board).

Copyright (C) 2026 Vintyl contributors
Licensed under the GNU General Public License v3 or later. See LICENSE.
"""
from PySide6.QtCore import QThread, QTimer, Signal
from PySide6.QtWidgets import (QDialog, QDoubleSpinBox, QGridLayout, QHBoxLayout, QLabel, QPushButton, QToolButton,
                               QVBoxLayout)

from vintyl.core import grbl
from vintyl.core.job import machine_delta
from vintyl.gui import N_, _, icons, theme, widgets
from vintyl.i18n import decimal

STEPS_MM = (0.1, 1.0, 10.0, 50.0)
POLL_MS = 700                  # how often the board is asked how it is (GRBL: at most 5 times a second)
STATES = {"Idle": N_("idle"), "Run": N_("drawing"), "Hold": N_("held"), "Jog": N_("moving"), "Home": N_("homing"),
          "Alarm": N_("alarm"), "Door": N_("door open"), "Check": N_("checking G-code"), "Sleep": N_("asleep")}


class BoardTask(QThread):
    """One command for the board in a thread: done(ok, message, result)."""
    done = Signal(bool, str, object)

    def __init__(self, fn, parent=None):
        super().__init__(parent)
        self.fn = fn

    def run(self):
        try:
            result = self.fn()
        except grbl.GrblError as e:
            self.done.emit(False, str(e), None)
        except Exception as e:                        # never leave the window waiting
            self.done.emit(False, _("The plotter did not do it: %s") % e, None)
        else:
            self.done.emit(True, "", result)


def state_text(board):
    """"Grbl 1.1h · idle · X 12.00 Y 40.50 mm" (or "Not connected")."""
    if board is None or not board.connected:
        return _("Not connected")
    parts = [board.version]
    if board.state:
        word = board.state.split(":")[0]
        parts.append(_(STATES[word]) if word in STATES else board.state)
    if board.position is not None:
        parts.append(_("X %(x).2f Y %(y).2f mm") % {"x": board.position[0], "y": board.position[1]})
    return " · ".join(parts)


class PlotterControl(QDialog):
    """Not modal: the design can be worked on beside it. window: the main window."""

    def __init__(self, window):
        super().__init__(window)
        self.win = window
        self.task = None
        self._working = False             # from a command's start until its answer is handled
        self._loud = False                # ... and it greys the buttons (not a poll or an arrow)
        self._queue = []                  # pressed while a quiet command ran: (fn, waiting, quiet, after)
        self.setWindowTitle(_("Plotter control"))
        self.setMinimumWidth(480)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        body = QVBoxLayout()
        body.setContentsMargins(18, 16, 18, 16)
        body.setSpacing(12)
        outer.addLayout(body, 1)

        # -- the connection and the board's state
        card = widgets.Card(_("Board"))
        row = QHBoxLayout()
        row.setSpacing(8)
        self.state = QLabel()
        self.state.setWordWrap(True)
        row.addWidget(self.state, 1)
        self.btn_connect = QPushButton(icons.tabler("plug-connected"), _("Connect"))
        self.btn_connect.clicked.connect(self.toggle_connection)
        row.addWidget(self.btn_connect)
        card.body.addLayout(row)
        tools = QHBoxLayout()
        tools.setSpacing(8)
        self.btn_home = QPushButton(icons.tabler("home"), _("Home"))
        self.btn_home.setToolTip(_("To the limit switches ($H): the machine knows where it is again"))
        self.btn_home.clicked.connect(lambda: self.run(self.board.home, _("Homing…")))
        self.btn_unlock = QPushButton(icons.tabler("lock-open"), _("Unlock"))
        self.btn_unlock.setToolTip(_("Out of the alarm without homing ($X). Only when you know where the head is"))
        self.btn_unlock.clicked.connect(lambda: self.run(self.board.unlock))
        for b in (self.btn_home, self.btn_unlock):
            tools.addWidget(b)
        tools.addStretch(1)
        card.body.addLayout(tools)
        body.addWidget(card)

        # -- the head: arrows as the screen shows the material (up = away from the front)
        card = widgets.Card(_("Head"))
        pad = QGridLayout()
        pad.setSpacing(6)
        self.arrows = {}
        for key, icon, cell, tip in (("up", "arrow-up", (0, 1), N_("Away from the front")),
                                     ("left", "arrow-left", (1, 0), N_("Left")),
                                     ("right", "arrow-right", (1, 2), N_("Right")),
                                     ("down", "arrow-down", (2, 1), N_("Towards the front"))):
            b = QToolButton()
            b.setObjectName("square")
            b.setIcon(icons.tabler(icon))
            b.setFixedSize(44, 44)
            b.setToolTip(_(tip))
            b.clicked.connect(lambda _c=False, k=key: self.jog(k))
            pad.addWidget(b, *cell)
            self.arrows[key] = b
        self.btn_to_zero = QToolButton()
        self.btn_to_zero.setObjectName("square")
        self.btn_to_zero.setIcon(icons.tabler("current-location"))
        self.btn_to_zero.setFixedSize(44, 44)
        self.btn_to_zero.setToolTip(_("To zero: the pen up, then the head to the plotter's zero"))
        self.btn_to_zero.clicked.connect(lambda: self.run(self.board.to_zero))
        pad.addWidget(self.btn_to_zero, 1, 1)
        head = QHBoxLayout()
        head.setSpacing(16)
        head.addLayout(pad)
        side = QVBoxLayout()
        side.setSpacing(8)
        self.step = widgets.Segmented()
        self.step.setObjectName("segmented")
        for mm in STEPS_MM:
            self.step.addItem(decimal("%g" % mm), mm)
        settings = window.settings
        try:
            step = float(settings.value("plotter/jog_step", 10.0))
        except (TypeError, ValueError):
            step = 10.0
        self.step.setCurrentIndex(max(0, self.step.findData(step)))
        for k in range(self.step.count()):
            self.step.button(k).setMinimumHeight(30)
        self.step.setMinimumHeight(34)
        self.step.currentIndexChanged.connect(
            lambda _i: settings.setValue("plotter/jog_step", self.step.currentData()))
        self.feed = QDoubleSpinBox()
        self.feed.setRange(50.0, 30000.0)
        self.feed.setDecimals(0)
        self.feed.setSingleStep(500.0)
        self.feed.setSuffix(" mm/min")
        try:
            self.feed.setValue(float(settings.value("plotter/jog_feed", 3000.0)))
        except (TypeError, ValueError):
            self.feed.setValue(3000.0)
        self.feed.valueChanged.connect(lambda v: settings.setValue("plotter/jog_feed", v))
        step_label = QLabel(_("Step, mm"))
        step_label.setObjectName("muted")
        feed_label = QLabel(_("Speed"))
        feed_label.setObjectName("muted")
        side.addWidget(step_label)
        side.addWidget(self.step)
        side.addWidget(feed_label)
        side.addWidget(self.feed)
        side.addStretch(1)
        head.addLayout(side, 1)
        card.body.addLayout(head)
        self.btn_zero = QPushButton(_("Zero here"))
        self.btn_zero.setToolTip(_("The head's place becomes the plotter's zero (G10 L20 P1 X0 Y0): put it over "
                                   "the corner of the paper where the drawing starts"))
        self.btn_zero.clicked.connect(lambda: self.run(self.board.zero_here))
        card.body.addWidget(self.btn_zero)
        body.addWidget(card)

        # -- the pen
        card = widgets.Card(_("The pen"))
        pens = QHBoxLayout()
        pens.setSpacing(8)
        self.btn_pen_up = QPushButton(icons.tabler("arrow-up"), _("Pen up"))
        self.btn_pen_up.clicked.connect(lambda: self.run(lambda: self.board.tool(self.win.profile.tool_up)))
        self.btn_pen_down = QPushButton(icons.tabler("arrow-down"), _("Pen down"))
        self.btn_pen_down.setToolTip(_("With the profile's commands: check the servo's angle or the Z height"))
        self.btn_pen_down.clicked.connect(lambda: self.run(lambda: self.board.tool(self.win.profile.tool_down)))
        pens.addWidget(self.btn_pen_up)
        pens.addWidget(self.btn_pen_down)
        pens.addStretch(1)
        card.body.addLayout(pens)
        body.addWidget(card)

        self.message = QLabel()
        self.message.setWordWrap(True)
        self.message.setVisible(False)
        body.addWidget(self.message)
        body.addStretch(1)
        close = QPushButton(_("Close"))
        close.setObjectName("primary")
        close.clicked.connect(self.close)
        widgets.footer(outer, [close])

        self.timer = QTimer(self)
        self.timer.setInterval(POLL_MS)
        self.timer.timeout.connect(self.poll)
        self.update_state()
        self.resize(self.minimumWidth(), self.height())
        self._fit()

    # ---- the board ------------------------------------------------------------------------
    @property
    def board(self):
        """The main window's board for the chosen machine (connected or not)."""
        return self.win._board(self.win.profile)

    def busy(self):
        """A command is with the board, or waits for it. Not task.isRunning():
        the answer comes (done) while the thread is still finishing, and the
        buttons must be free again then."""
        return self._working or bool(self._queue)

    def run(self, fn, waiting=None, quiet=False, after=None):
        """Run a command for the board in a thread. False when it cannot now
        (a job is being sent, or a command that greys the buttons runs).

        quiet: a short one (the status, an arrow): no message, and the
        buttons stay as they are; they used to grey and light again with
        every poll, a blink each 0.7 s. What is pressed meanwhile waits in
        the queue and goes after it. after(ok, text, result): once it is
        done."""
        if getattr(self.win, "sending", False):
            return False
        if self._working:
            if self._loud:
                return False
            self._queue.append((fn, waiting, quiet, after))
            return True
        self._start(fn, waiting, quiet, after)
        return True

    def _start(self, fn, waiting, quiet, after):
        if self.task is not None:
            self.task.wait()                  # the one before: its answer is handled, its thread ends now
        self._working = True
        self._loud = not quiet
        self.task = BoardTask(fn, self)
        self.task.done.connect(lambda ok, text, result, q=quiet, a=after: self._done(ok, text, result, q, a))
        if not quiet:
            self.say(waiting or "")
            self.update_state()
        self.task.start()

    def _done(self, ok, text, result, quiet, after=None):
        self._working = self._loud = False
        if not ok:
            self.say(text, warn=True)
        elif not quiet:
            self.say("")
        if after is not None:
            after(ok, text, result)
        if self._queue and not getattr(self.win, "sending", False):
            self._start(*self._queue.pop(0))
        else:
            self._queue.clear()
        self.update_state()

    def say(self, text, warn=False):
        self.message.setText(text)
        self.message.setStyleSheet("color: %s" % theme.token("warn_ink" if warn else "muted"))
        self.message.setVisible(bool(text))
        self._fit()

    def _fit(self):
        """Tall enough for what is in it at its real width: Qt guesses the
        height of wrapped text (the message) from a narrower width and takes
        it from the cards (the arrows overlapped)."""
        lay = self.layout()
        lay.activate()
        need = lay.totalHeightForWidth(self.width())
        if self.height() < need:
            self.resize(self.width(), need)

    def toggle_connection(self):
        board = self.board
        if board.connected:
            if getattr(self.win, "sending", False):
                return
            if self.busy():                   # after the poll that is with the board now
                self.run(board.close, quiet=True)
                return
            board.close()
            self.say("")
            self.update_state()
            return

        def connect():
            board.connect()
            return board.warnings(self.win.profile)
        self.run(connect, _("Connecting to %s…") % board.port,
                 after=lambda ok, _t, warnings: self.say(" ".join(warnings), warn=True) if ok and warnings else None)

    def jog(self, key):
        step = self.step.currentData()
        along, across = {"up": (step, 0.0), "down": (-step, 0.0), "left": (0.0, step), "right": (0.0, -step)}[key]
        dx, dy = machine_delta(self.win.profile, along, across)
        board = self.board
        self.run(lambda: board.jog(dx, dy, self.feed.value()), quiet=True)

    def poll(self):
        """Ask the board how it is (quietly), when nothing else is going on."""
        board = getattr(self.win, "board", None)
        if board is None or not board.connected:
            self.update_state()
            return
        if self.busy():
            return
        self.run(board.status, quiet=True)

    # ---- what can be pressed -----------------------------------------------------------------
    def update_state(self):
        board = getattr(self.win, "board", None)
        connected = board is not None and board.connected
        free = not self._loud and not getattr(self.win, "sending", False)    # a poll or an arrow: no blink
        self.state.setText(state_text(board))
        self.btn_connect.setText(_("Disconnect") if connected else _("Connect"))
        self.btn_connect.setEnabled(free)
        for w in [self.btn_home, self.btn_unlock, self.btn_zero, self.btn_to_zero, self.btn_pen_up,
                  self.btn_pen_down] + list(self.arrows.values()):
            w.setEnabled(connected and free)

    def showEvent(self, event):
        super().showEvent(event)
        self.timer.start()
        self.update_state()

    def closeEvent(self, event):
        self.timer.stop()
        if self.task is not None:
            self.task.wait(5000)
        super().closeEvent(event)

    def hideEvent(self, event):
        self.timer.stop()
        super().hideEvent(event)
