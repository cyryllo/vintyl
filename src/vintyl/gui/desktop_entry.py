"""
Linux AppImage: put Vintyl into the desktop's applications menu and make it
the program for .vintyl projects (an AppImage is a single file, nothing
installs that for it). Everything goes into the user's own folders
(~/.local/share), no administrator password needed; the menu entry runs this
AppImage file.

A new version is a new file (Vintyl-0.9.3-...AppImage): the entry keeps the
version it was written by (X-Vintyl-Version), and refresh() at each start
points it at the running AppImage when the entry's file is gone or older,
and takes it away when Vintyl runs from the .deb (/opt/vintyl, whose own
entry the user's one would hide) or its file is gone.

Adapted from Kerfly (kerfly/gui/desktop_entry.py, commit cf48565).

Copyright (C) 2026 Kerfly contributors, Vintyl contributors
Licensed under the GNU General Public License v3 or later. See LICENSE.
"""
import os
import shutil
import subprocess
import sys

MIME_TYPE = "application/x-vintyl"
DESKTOP_NAME = "vintyl.desktop"

MIME_XML = """<?xml version="1.0" encoding="UTF-8"?>
<mime-info xmlns="http://www.freedesktop.org/standards/shared-mime-info">
  <mime-type type="application/x-vintyl">
    <comment>Vintyl project</comment>
    <comment xml:lang="pl">Projekt Vintyl</comment>
    <comment xml:lang="de">Vintyl-Projekt</comment>
    <comment xml:lang="es">Proyecto de Vintyl</comment>
    <comment xml:lang="fr">Projet Vintyl</comment>
    <comment xml:lang="pt_BR">Projeto do Vintyl</comment>
    <icon name="vintyl"/>
    <glob pattern="*.vintyl"/>
  </mime-type>
</mime-info>
"""


def appimage_path():
    """The AppImage file Vintyl runs from, or None."""
    path = os.environ.get("APPIMAGE", "")
    return path if path and os.path.isfile(path) else None


def applies():
    return sys.platform.startswith("linux") and appimage_path() is not None


def data_home():
    return os.environ.get("XDG_DATA_HOME") or os.path.join(os.path.expanduser("~"), ".local", "share")


def desktop_text(program, version=None):
    if version is None:
        from vintyl import __version__ as version
    quoted = '"%s"' % program.replace('"', '\\"') if " " in program else program
    return "\n".join([
        "[Desktop Entry]",
        "Type=Application",
        "Name=Vintyl",
        "GenericName=Vinyl cutter",
        "GenericName[pl]=Ploter tnący",
        "GenericName[de]=Schneideplotter",
        "GenericName[es]=Plóter de corte",
        "GenericName[fr]=Plotter de découpe",
        "GenericName[pt_BR]=Plotter de recorte",
        "Comment=Cut with the knife or draw with a pen on a vinyl cutter",
        "Comment[pl]=Cięcie nożem i rysowanie pisakiem na ploterze tnącym",
        "Comment[de]=Mit dem Messer schneiden oder mit dem Stift zeichnen, auf dem Schneideplotter",
        "Comment[es]=Cortar con la cuchilla o dibujar con rotulador en un plóter de corte",
        "Comment[fr]=Découper au couteau ou dessiner au stylo sur un plotter de découpe",
        "Comment[pt_BR]=Recortar com a lâmina ou desenhar com caneta na plotter de recorte",
        "Exec=%s %%F" % quoted,
        "Icon=vintyl",
        "Terminal=false",
        "Categories=Graphics;Engineering;",
        "MimeType=%s;image/svg+xml;image/vnd.dxf;" % MIME_TYPE,
        "Keywords=vinyl;cutter;plotter;pen;drawing;HPGL;sticker;folia;ploter;pisak;rysowanie;",
        "StartupWMClass=Vintyl",
        "X-Vintyl-Version=%s" % version,          # which version wrote it (see refresh)
        "",
    ])


def entry_path():
    return os.path.join(data_home(), "applications", DESKTOP_NAME)


def _entry_field(key):
    try:
        with open(entry_path(), encoding="utf-8") as f:
            for line in f:
                if line.startswith(key + "="):
                    return line[len(key) + 1:].strip()
    except OSError:
        return None
    return None


def installed_for():
    """The program path of an existing menu entry, or None."""
    exec_line = _entry_field("Exec")
    return exec_line.rsplit(" %F", 1)[0].strip().strip('"') if exec_line else None


def installed_version():
    """The version that wrote the menu entry, or None (an entry from before
    0.9.4 does not say)."""
    return _entry_field("X-Vintyl-Version")


def _key(version):
    """A version as numbers to compare ("0.9.10" after "0.9.9"); None: oldest."""
    out = []
    for part in (version or "0").split("."):
        digits = "".join(c for c in part if c.isdigit())
        out.append(int(digits) if digits else 0)
    return tuple(out)


def from_deb():
    """True when this Vintyl is the .deb's (PyInstaller in /opt/vintyl)."""
    return os.path.realpath(sys.executable).startswith("/opt/vintyl/")


def refresh(version=None, run=subprocess.run):
    """Keep the user's menu entry pointing at the newest Vintyl (at each
    start): from an AppImage, an entry whose file is gone or is an older
    version is pointed at this AppImage; from the .deb, the user's entry
    (an AppImage's, it hides the .deb's own) is taken away when its file is
    gone or older; an entry whose file is gone is taken away anywhere else.
    A newer version's entry is left alone. Returns "updated", "removed" or
    None (nothing done)."""
    if version is None:
        from vintyl import __version__ as version
    program = installed_for()
    if program is None:
        return None
    gone = not os.path.isfile(program)
    older = _key(installed_version()) < _key(version)
    here = appimage_path()
    if here is not None:
        if program != here and (gone or older or _key(installed_version()) == _key(version)):
            install(here, run=run)
            return "updated"
        return None
    if gone or (from_deb() and older):
        try:
            os.remove(entry_path())
        except OSError:
            return None
        if shutil.which("update-desktop-database"):
            try:
                run(["update-desktop-database", os.path.join(data_home(), "applications")], timeout=30,
                    capture_output=True)
            except Exception:
                pass
        return "removed"
    return None


def install(program=None, icon_file=None, run=subprocess.run):
    """Write the menu entry, the .vintyl file type and the icon; make Vintyl
    the default program for .vintyl. Returns the files written. Tools that
    are missing (update-mime-database, xdg-mime) are skipped: the files
    alone work after a new login."""
    program = program or appimage_path()
    if not program:
        raise RuntimeError("not running from an AppImage")
    base = data_home()
    written = []
    for folder in ("applications", os.path.join("mime", "packages"),
                   os.path.join("icons", "hicolor", "256x256", "apps")):
        os.makedirs(os.path.join(base, folder), exist_ok=True)
    desktop = os.path.join(base, "applications", DESKTOP_NAME)
    with open(desktop, "w", encoding="utf-8") as f:
        f.write(desktop_text(program))
    written.append(desktop)
    mime = os.path.join(base, "mime", "packages", "vintyl.xml")
    with open(mime, "w", encoding="utf-8") as f:
        f.write(MIME_XML)
    written.append(mime)
    if icon_file is None:
        icon_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icons", "vintyl.png")
    if os.path.isfile(icon_file):
        icon = os.path.join(base, "icons", "hicolor", "256x256", "apps", "vintyl.png")
        shutil.copyfile(icon_file, icon)
        written.append(icon)
    for command in (["update-mime-database", os.path.join(base, "mime")],
                    ["update-desktop-database", os.path.join(base, "applications")],
                    ["xdg-mime", "default", DESKTOP_NAME, MIME_TYPE]):
        if shutil.which(command[0]):
            try:
                run(command, timeout=30, capture_output=True)
            except Exception:
                pass
    return written
