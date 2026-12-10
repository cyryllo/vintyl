"""
Sending a job in a background thread, so the window stays responsive and
Stop can be pressed. All the work is vintyl.core.transport (cutters) and
vintyl.core.grbl (GRBL and FluidNC boards); this only moves it off the
window's thread and reports back with Qt signals.

Copyright (C) 2026 Vintyl contributors
Licensed under the GNU General Public License v3 or later. See LICENSE.
"""
import threading

from PySide6.QtCore import QThread, Signal

from vintyl.core import grbl, transport
from vintyl.gui import _


class SendWorker(QThread):
    progress = Signal(int, int)          # bytes sent, bytes in all
    finished_send = Signal(bool, str)    # ok, message for the user

    def __init__(self, text, profile, port, units_per_mm, parent=None):
        super().__init__(parent)
        self.text = text
        self.profile = profile
        self.port = port
        self.units_per_mm = units_per_mm
        self.stop_event = threading.Event()

    def request_stop(self):
        """Called from the window: stop at the next piece and lift the knife."""
        self.stop_event.set()

    def run(self):
        out = None
        try:
            out = transport.open_output(self.profile, self.port)
            sent = transport.send(self.text, out, self.profile,
                                  progress=lambda a, b: self.progress.emit(a, b),
                                  stop=self.stop_event, units_per_mm=self.units_per_mm)
            out.close()
            out = None
            self.finished_send.emit(True, _("Sent %d bytes to %s. The cutter cuts from its own memory "
                                            "at the speed set on its panel.") % (sent, self.port))
        except transport.SendStopped as e:
            self.finished_send.emit(False, _("Stopped after %d bytes; the knife was lifted. The cutter still "
                                             "cuts what it already has: press Test (pause) or Reset on its "
                                             "panel to stop it at once.") % e.args[0])
        except transport.TransportError as e:
            self.finished_send.emit(False, str(e))
        except Exception as e:                       # never leave the window waiting
            self.finished_send.emit(False, _("Sending failed: %s") % e)
        finally:
            if out is not None:
                try:
                    out.close()
                except Exception:
                    pass


class GrblSendWorker(QThread):
    """A job for a GRBL or FluidNC board (vintyl.core.grbl.Grbl), the same
    signals as SendWorker; the progress is in lines. The board stays
    connected after the job (the window keeps it): opening its port again
    restarts an Arduino board, which forgets where its head is."""
    progress = Signal(int, int)          # lines taken in, lines in all
    finished_send = Signal(bool, str)

    def __init__(self, text, profile, board, parent=None):
        super().__init__(parent)
        self.text = text
        self.profile = profile
        self.board = board
        self.stop_event = threading.Event()

    def request_stop(self):
        self.stop_event.set()

    def run(self):
        from vintyl.core import diag
        board = self.board
        try:
            board.use_profile(self.profile)
            if not board.connected:
                board.connect()
                diag.log.info("GRBL: connected on %s: %s, settings %s", board.port, board.version,
                              {k: board.settings.get(k) for k in ("$22", "$30", "$32") if k in board.settings})
            warnings = board.warnings(self.profile)
            if warnings:
                self.finished_send.emit(False, _("Nothing was sent. %s") % " ".join(warnings))
                return
            if board.state.startswith("Alarm"):
                self.finished_send.emit(False, _("Nothing was sent: the board is in alarm (as after switching on "
                                                 "with homing, or after a limit switch). Home or unlock the "
                                                 "machine first."))
                return
            lines = board.stream(self.text.splitlines(), progress=lambda a, b: self.progress.emit(a, b),
                                 stop=self.stop_event)
            self.finished_send.emit(True, _("Done: the plotter has finished the job (%(lines)d lines, %(port)s).")
                                    % {"lines": lines, "port": board.port})
        except transport.SendStopped:
            if board.lifted:
                message = _("Stopped: the plotter was held and the pen lifted. The position is kept.")
            else:
                message = _("Stopped, but the board did not come to rest in time and went into alarm: the pen "
                            "may still be down. Home or unlock the machine.")
            self.finished_send.emit(False, message)
        except grbl.GrblError as e:
            self._drop_if_gone()
            self.finished_send.emit(False, str(e))
        except Exception as e:                       # never leave the window waiting
            self._drop_if_gone()
            self.finished_send.emit(False, _("Sending failed: %s") % e)
        finally:
            diag.log.info("GRBL: last lines: %s", " | ".join(board.log[-12:]))

    def _drop_if_gone(self):
        """A board that does not answer any more (the cable out): closed, so
        the next Start connects again. One that answers stays connected."""
        if not self.board.connected:
            return
        try:
            alive = self.board.status() is not None
        except Exception:
            alive = False
        if not alive:
            self.board.close()
