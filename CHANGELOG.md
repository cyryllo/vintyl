# Changes

## Next

**Plotters on GRBL and FluidNC (being built)**
- A new command language, G-code, for pen plotters (and drag knives) on GRBL and FluidNC boards: millimetres,
  G0 travels, G1 drawing at the speed as F (mm/min); the pen goes up and down with the profile's own commands
  (a servo on the spindle output: M5 / M3 S…; the Z axis: G0 Z5 / G1 Z0 F…; a solenoid), each followed by a
  pause (G4) for the servo. Commands at the start and at the end of a job may be added.
- Two built-in profiles to start from: "GRBL plotter, pen on a servo (M3/M5)" and "GRBL / FluidNC plotter,
  pen on the Z axis" (not checked on a machine yet). Save writes a .gcode file.
- Start draws on the board, and the progress is what the board has taken in; a design of several colours
  waits until the plotter has really finished one before asking for the next pen. The board stays connected
  from one job to the next (opening its port again restarts an Arduino board, which forgets where its head
  is). Nothing is sent while the board is in alarm, or in laser mode with a pen on the spindle output. The
  check list for a plotter on a bed: the paper fixed on the bed, the plotter's zero at its corner, Stop stops
  it at once.
- The cutter settings of a G-code plotter: a "Pen and knife (G-code)" card with the ways of lifting the pen
  to choose from (a servo on the spindle output, the Z axis, a servo or solenoid on FluidNC's Z axis, a
  solenoid on the coolant output) or commands of one's own, the pause after each, and the commands at the
  start and at the end; the fields only cutters have are hidden. Made G-code, a profile gets a serial port at
  115200 and the Z axis (not the servo: on a laser board M3 fires the laser).
- The Save button names the machine's file: Save .hpgl, Save .dmpl or Save .gcode.
- Plotter control (a button in the machine panel of a G-code plotter): connect, the board's state and the
  head's place from zero, home ($H), unlock ($X), move the head with arrows as the screen shows the material
  (steps of 0.1 to 50 mm, a speed), make its place the zero, back to zero, the pen up and down with the
  profile's commands. The window stays open beside the design; its buttons wait while a job is drawn.
- Talking to the board over USB (adapted from Kerfly's GRBL laser support): its greeting (GRBL or FluidNC),
  its settings, the job streamed as fast as the board takes it without overflowing its buffer, the end of a
  job only when the machine has finished, errors and alarms explained. Stop holds the machine, resets it once
  it is at rest (the position is kept) and lifts the pen; an error in a line stops it the same way. Laser mode
  ($32=1) is pointed out for a pen on the spindle output.

**Pictures**
- A sketch's shading can be a fill pattern (lines, cross-hatch, waves, zigzag, circles, honeycomb, diamonds,
  bricks) over all the dark areas, besides the hatching by darkness.
- A sketch's shading (any kind) reaches the contours and stops there, 0.1 mm inside the sharp picture's dark
  areas; the coarse tone only decides where to shade and how densely. Before, it ended short of the contours
  here and crossed them there.
- A sketch's shading no longer breaks up with a big pattern (its tone is worked out every 0.5 mm, whatever
  the spacing), and its contours close: pieces whose ends are within 0.8 mm are joined (a sharp corner or a
  faint spot broke them, as inside an "A").

## 0.9.6

Sketch lines and halftone for pictures, hatching that travels less, and a way to support the project.

**Window**
- Support the project: a coffee cup at the right end of the menu bar and in the Help menu opens the author's page on
  buycoffee.to (Vintyl is free and stays free); README and the site say so too.

**Pictures**
- Sketch lines, a fifth style for a picture as a drawing (after DrawingBotV3's Sketch Lines): short pencil
  strokes, each from where the last ended, the darkest way; the picture is made lighter under each, so the
  strokes follow its dark and stop when it is used up. They stay on the picture: a stroke that would run out
  over the paper is not drawn (no noise round the drawing), and a thin line or a dot gets a shorter stroke.
  Stroke length: shorter is finer. Good for comics and line drawings alike (each line drawn once).
- Halftone, a sixth style: filled dots in a square grid, their area as dark as the picture round them, as
  in a newspaper photo. Each dot is one spiral (the pen goes down once a dot), as wide apart as the pen
  draws. Dot spacing sets the detail. Best for photos and big sizes.
- Hatching is drawn nearest next, as the sketch: line by line the pen travelled over every white gap of
  the picture (a comic of 150 mm: 37 m of travel, now under 5 m).

**Fixed**
- A double click on a picture drawn with lines (or the node tool) froze the window: it put a mark on each of
  its tens of thousands of nodes. An element of more than 2000 nodes is now left whole, and the status line
  says why.
- Halftone dots have as few points as keep them round (within 0.05 mm): a photo of 150 mm went from 381 000
  points to 148 000, so the window keeps up and the cutter, which slows down at every point, draws faster.

## 0.9.5

A sketch from a picture, in one or two colours, and a time estimate that
comes close.

**Pictures**
- Sketch, a fourth style for a picture as a drawing: contour lines along the picture's edges (Canny's
  edge finder, in a simple form) and its dark areas hatched, from darker than the plain hatching's and
  only where the area around is dark too, so a thin line of the picture stays a contour. Contours: how
  faint an edge still gets a line (0: only the hatching). The lines are drawn nearest next, so the pen
  travels little (a comic of 150 mm: about 4 m of travel). Good for a picture with black and grey
  areas; a drawing made only of thin lines gets each line twice.
- Two colours for a sketch: the contours with one pen, the shading with another. It goes in as two
  grouped elements, each in a colour layer of its colour (one there already, or a new one); the
  shading is drawn first, the contours on top. The preview shows both colours.

**Fixed**
- The time the cutter takes was far too short: 0.8 min for a traced picture that took 9.2 min on the
  KI-375A. It was the length divided by the speed; a traced picture is thousands of pieces a fraction
  of a mm long, on which the cutter never gets to its speed, and the pen is lifted and lowered at
  every path. Now each move is worked out from rest to rest with the cutter's acceleration, and each
  lift and lowering is counted (two new values of a cutter profile, `accel_mm_s2` and `lift_s`, fitted
  on the KI-375A with a pen). The time is shown as h:mm:ss ("About 0:09:12 at 300 mm/s").

## 0.9.4

The applications menu starts the newest Vintyl, and Vintyl is in the APT repository.

**Packages**
- Vintyl is in the APT repository deb.cyryllo.pl (from 0.9.3): on Debian and Ubuntu
  `sudo apt install vintyl` after its keyring package, and updates come with the system (README, the
  guide and the site say how).

**Fixed**
- The applications menu started an older Vintyl after a new AppImage was run (a new version is a new
  file, and the menu entry kept the old one's path). At each start the AppImage now points the menu
  at itself when the entry's file is gone or older (the entry keeps the version that wrote it); the
  .deb takes away an older AppImage's entry, which hid its own; an entry whose file is gone goes. The
  AppImage's entry says what Vintyl is now: cut with the knife, draw with a pen.

## 0.9.3

Materials for each tool, laying out tightly, perforation, and a .deb and a
Flatpak beside the AppImage.

**Packages**
- A .deb package for Debian 12+, Ubuntu 22.04+ and Mint 21+ (the same program as the AppImage,
  in /opt/vintyl, with the command vintyl, the menu entry and the .vintyl file type), and a Flatpak
  (io.github.cyryllo.Vintyl, PySide6 from Flathub's base app; it may use the cutter's port). Both are
  built and self-tested with every release.

**Materials**
- Each tool has its own materials: the list shows the knife's (vinyl, card and paper to cut) or the
  pen's (the papers to draw on), as the tool is chosen; choosing a material no longer switches the
  tool. Each tool remembers its last material on each cutter (the one remembered before counts for
  its own tool).
- Card for cutting (60° blade) and paper for cutting, for the knife: no force and speed yet (no
  source gives them for these cutters), set with the knife test.

**Laying out**
- Lay out tightly (Object menu): the parts (a group as one part) side by side as tightly as their
  rectangles allow, from the origin along the material, turned by 90 degrees where they fit better, a
  gap apart, so the vinyl taken off the roll is as short as it can be; the selected parts or all.
  From Kerfly's nesting (its rectangles), changed for a strip of vinyl instead of a laser's bed.

**Cutting**
- Perforation (Object menu, the right button): the selected elements cut in dashes, a cut and a gap
  (3 mm and 1 mm to fold card, 1 and 1 to tear paper off); with a pen a dashed line. Dotted on the
  sheet; the knife path and the cutter's file have the dashes. Kept in the project (an element's
  "perforate"); an older Vintyl cuts such an element with a whole line.

**Vintyl**
- Described as what it is now: software to cut and draw (the knife cuts, a pen draws), in the README,
  the site, the guide, the applications menu and the logo's line ("Software to cut and draw").

**Fixed**
- The ribbon no longer moves when the tool changes: the Knife path / Pen path button is as wide as
  the longer name, so Grid beside it stays put. In Polish the ribbon says just "Ścieżka" for both
  (the menu keeps the full names), so it still fits a 1366 px screen with a wide font.

## 0.9.2

Pictures: drawn with a pen as waves, a spiral or hatching, or traced into shapes to cut; welded
letters; faster with big drawings.

**Pens**
- A picture as a drawing: File → Open a picture as a drawing… (or Open, for PNG, JPG, BMP, GIF,
  WebP) draws a photo with lines, in three styles: waves (rows that wobble like a seismograph's
  trace, higher and faster where it is darker), a spiral (one line from the middle out) and
  hatching (an engraving: one, two or three directions by the darkness). Width, line spacing, the
  waves' height and density or the hatching's angle, contrast, brightness, invert, lifting the pen on
  white and one joined line, with a live preview, its size and the length to draw. With the knife
  the pen is offered first.

**Drawing and files**
- Trace a picture into shapes (File menu; Open does it with a picture when the tool is the knife): a
  logo or a picture's dark areas become shapes to cut, their holes too, with the width, threshold,
  specks left out, detail, smooth curves and invert, and a live preview. The tracer is Kerfly's.
- A picture given at the start (`vintyl photo.jpg`) opens too.
- Weld a text's letters (the button beside italic): where they overlap (script fonts, tight spacing)
  they become one outline, so the knife does not cut inside the word; the holes stay, and the text
  stays editable (it is welded again when it changes). The text fields are a little narrower, so the
  bar still fits a 1366 px screen in every language.

**Faster**
- Big drawings (a photo as lines, tens of thousands of points): an element's box, polylines and
  outline are worked out once, until it changes; the sheet draws a big element line by line with a
  thin line (a zoom step from 0.7 s to a few ms); the job (the cut length, the knife path) is worked
  out a moment after the last change, not at every click.

## 0.9.1

An outline and its fill in two colours, and a colour can be removed.

**Colours**
- An outline and its fill in two colours, drawn with two pens (a black outline, a pink fill): the
  Fill window (and the bucket in the Colours panel) chooses the fill's colour: as the shape, another
  colour of the design, or a new one, put before the outline's so the outline is drawn last. The
  Colours list counts and selects a shape under both colours. Saved in the project (a fill's
  "layer"); an older Vintyl draws such a fill in the outline's colour.
- Opening an SVG: a shape with a stroke of another colour than its fill (a pink shape with a black
  edge) opens as a black outline with a pink fill; the colours window lists both colours, its
  picture shows the fills, and a colour that only fills others is drawn first.
- Remove this colour (the right mouse button on a colour in the panel, with its settings and its
  fill): its elements go to the first other colour, the fills it drew to their shapes' own colour.
- The Colours list shows up to four colours and scrolls the rest, so the element list keeps its
  room on a 768 px screen.
- A fill in a new colour is previewed on the sheet in that colour while the Fill window is open.

**Fixed**
- Moving the first colour in the Colours panel (or putting a new one before it) no longer gives its
  colour to the shapes drawn before the design had colours.

**Changed**
- Zooming out stops at the whole sheet (100%), which then sits where Fit puts it and follows the
  window's size again; zooming in has no such limit.

## 0.9.0

Colours: a design of several colours, drawn with several pens or cut from
several colours of vinyl, one colour after another.

**Colours**
- An SVG of several colours opens in its colours. A window shows each colour of the file and the
  colour of the design it goes to: similar colours (delta E under 15: two pinks, two greys) are
  merged, so one pen draws them; or each on its own; or all in one colour, as before. Gradients
  count as their first colour; invisible shapes are left out. Shapes filled in the file get a line
  fill for the pen.
- The Colours panel (when there is more than one): the order they are drawn in, a colour left out,
  a click selects its elements, and each colour's name, colour, pen width and where its stroke lies.
  On the sheet and in the element list every element shows in its colour.
- A fill for a whole colour (the bucket in the Colours panel, with the pen): every closed shape of
  that colour gets the pattern, in the same window as Fill; the list shows it beside the colour.
- The right mouse button → Colour moves elements to another colour, or to a new one.
- Start goes colour after colour: the check list names them in order, and before each a window asks
  to put in its pen (or its vinyl), with Skip this colour and Finish. All the colours keep the same
  origin, so they land exactly on each other.
- Save .hpgl writes one file for each colour.
- Settings → Drawing: what the colours window proposes first, Merge similar or Each on its own.
- A demo to try it: docs/demo/vintyl-demo.svg, Vintyl's logo and name in nine colours (five when
  merged).
- Projects keep their colours. A project without them (from an older Vintyl) opens in one colour.

## 0.8.1

Four more languages, and small fixes.

**Languages**
- German, Spanish, French and Brazilian Portuguese, besides English and Polish (the languages of
  Kerfly, and Portuguese for Brazil). A system in Portuguese gets the Brazilian translation. Numbers
  are written with a decimal comma where the language does.
- The window fits a 1366 px screen in every language: the ribbon and the tool strip may use shorter
  words than the menus.

**Materials**
- Reflective vinyl: the 60° blade with its 0.50 mm knife offset (Roland's blade guide).

**Fixed**
- The cutter settings and materials windows scroll their cards when made low, instead of squeezing
  them over each other.
- The window fits a 1366 px screen also with a wide system font (DejaVu Sans): the ribbon and the
  selection bar are a little tighter, and a tool's name too long for its tile is a pixel smaller.

**For developers**
- Tests on GitHub after every push (Linux, Python 3.12 and 3.13, DejaVu Sans): the self-test, all
  the tests and the translations' check.
- From the source, Vintyl needs Python 3.12 or newer: with 3.11, PySide6 miscounts None and Python
  aborts. The AppImage has its own Python and is not affected.

## 0.8.0

A new look for the whole window (UI v2), and materials. A big step, so the
number jumps from 0.2 to 0.8: the cutters are tested and cut cleanly, and
1.0 is near.

**Materials**
- A material keeps how to cut or draw it: the tool, the force and speed for each cutter, the blade,
  knife offset and overcut, the mirror, the weeding frame and a note. Built in: vinyl film, heat
  transfer vinyl, reflective vinyl, paper with a fineliner, card with a marker; add your own.
- Choosing a material sets the job's switches; it is remembered for each cutter and in the project.
- A cutter that takes force and speed from its panel only gets them shown in large type before Start.
- Starting force and speed in the built-in materials for the cutters with the XILI board (VEVOR,
  Seiki), all at 300 mm/s. The big 870 mm cutters: vinyl 80 g, heat transfer vinyl 120 g, reflective
  80 g, pens 70 g; the small KI-375A (and another model) presses harder: half (vinyl 50 g). Check
  them with the knife test.

**The window**
- Light and dark looks in the same style for every window; the cutter, the tool and the material
  in the left panel, with the cutter's state and what to do when its port cannot be used.
- The selection bar shows the type and name of what is selected; a text's fields have a second row;
  the ruler's result is shown in it too. Fits a 1366 × 768 screen in every state.
- The element list shows the cutting order and scissors to leave an element uncut; the right button
  on it opens the same menu as on the sheet (duplicate, delete, cutting order...).
- The sheet has rulers in mm, sizes beside the selection and zoom buttons.
- Start, Save .hpgl and the knife test stay at the bottom of the left panel, always in sight;
  Stop takes Start's place while sending, with the percentage sent.
- Speeds in mm/s.

**Placing**
- To 0,0 (Ctrl+Home, as Kerfly's "design to the head"): the selected elements, or the whole design
  as it is laid out, go together up to the origin, where the cutter's head starts; room is left for
  the weeding frame and the knife.

**Windows**
- The check list before Start and the knife test are windows of their own, with the material's
  values; a yellow warning when the mirror is on.
- Pattern of shapes and Fill show a preview of the shape in the window; the fill patterns are
  buttons with their pictures.
- Ready shapes show their picture beside the fields; questions say what their button does.
- Settings, cutter settings and materials as cards with switches.
- About, Keyboard shortcuts (in groups, with a search), Diagnostic report and Access to the cutter
  (the commands to copy); the new-version bar under the ribbon.
- `vintyl --self-test` checks the built-in materials too.

**Website and guide**
- A website with a user guide, in English and Polish: https://cyryllo.github.io/vintyl/
- The README rewritten; credits for the code from Kerfly and K40 Whisperer and for the programs
  studied (Inkcut, CutScape, RedsailCut) in the README and THIRD-PARTY-NOTICES.md.

**Fixed**
- Help → About, Keyboard shortcuts and Access to the cutter open again (they were built but not shown).
- The mouse wheel changes a list or a number field only once it is clicked; scrolling a panel no
  longer changes the values passing under the mouse.
- Dragging a small square round the selection resizes the shape again: the square lost the drag
  at the first move, so the shape moved a little and went back to its size.

## 0.2.0

The second test version (Linux, AppImage). Still tested on the VEVOR KI-375A
only; the larger cutters' profiles are to be checked on the machines. Please
tell us how it works on yours: Help → Diagnostic report → "Report my cutter".

**For vinyl**
- Mirror for heat transfer vinyl: one switch in the Job; the screen shows the design as on the shirt.
- Knife test: a 15 mm square with a triangle, cut near the origin to check the force.
- Copies in rows and columns, a gap apart (or as many as fit in the width).
- Weeding lines: cuts through the waste between the shapes, up to the weeding frame.
- Split into strips: a design wider than the cutter (or longer than a sheet) in overlapping strips,
  laid one after another on the material.

**Drawing and files**
- Text on a path: a text along a line, a curve or round a circle (letters keep their curves).
- Open DXF drawings (units from the file, asked when it has none).
- The rectangle tool has a corner radius; turn the selection by any angle; a right-click menu.

**The program**
- Settings: language (as the system, English, Polski) and look (light, dark, as the system).
- A new version is announced in the window (asks GitHub at most once a day; can be turned off).
- From the AppImage: add Vintyl to the applications menu (asked once, or Help menu).
- Help → Diagnostic report: versions, checks, the cutter and the log, to paste into an issue;
  GitHub forms to report a problem or how Vintyl works on your cutter.

## 0.1.0a1 (pre-release)

The first test version, for Linux (an AppImage). Tested on a VEVOR KI-375A
(cuts from the window: an SVG heart, cut cleanly). Expect rough edges; please
report what goes wrong in the [issues](https://github.com/cyryllo/vintyl/issues).

**Cutting**
- Send to the cutter from the window: Start and Stop, a check list before
  cutting, progress. USB printer cutters (/dev/usb/lp…, such as the VEVOR
  KI-375A) and serial ports (/dev/ttyUSB…); HPGL and DMPL.
- Knife compensation at the corners only (smooth on curves), overcut,
  inside shapes cut first, a weeding frame round the design, the knife path
  shown on the sheet. Save the cutter file (.hpgl) without cutting.
- Pen / pencil mode: draws on paper, with the stroke on, outside or inside
  the line, and fill patterns (lines, cross-hatch, waves, honeycomb and more).
- Under the port, Vintyl says when the device needs a Linux group (lp or
  dialout) and how to join it.

**Drawing**
- The sheet as you see it from the front of the cutter, the cutting width
  across, growing upwards with the design.
- Rectangle, ellipse, polygon, line, polyline, pen with curves, freehand,
  text with the system's fonts, ready shapes (star, heart, gear, ring,
  arrow and more), QR codes; open SVG files.
- Move, resize with handles, rotate, mirror, align, distribute, group,
  union / difference / intersection / exclusion, offset (with "remove the
  holes"), a pattern of small shapes inside a shape, node editing, ruler,
  grid, snapping, undo, shortcuts.
- Projects (.vintyl). Polish and English.

**Cutters**
- Choose the machine in the window; its port, connection, command language,
  axes, knife offset, overcut and speed are in its settings window (the
  button beside it). A built-in profile you change is kept as your copy
  ("Restore factory settings" brings the original back); add cutters of
  your own (~/.config/vintyl/profiles).
- Built-in profiles: VEVOR KI-375A (checked on the machine), VEVOR 870 mm
  (34 in, cuts 780 mm; said to have the KI-375A's control board, to be
  checked) and Seiki SK-870T (to be checked).
