---
name: gridcaliper
description: "Measure an object photographed on graph paper: distance between two edges, or diameter all along a round object (pen, handle, rod, knob, screw), corrected for its height above the paper. Use it whenever the user sends a photo of something lying on squared paper, asks for its dimensions, or wants a holder, ring, sleeve or cap that fits it."
---

# Measuring an object on graph paper

Never estimate a dimension by eye from the photo. Run the tool, look at the picture it writes, then answer.

## Set up

```bash
gridcaliper --version || pip install git+https://github.com/Arnvalen/gridcaliper
```

Python 3.10 or later. Each photo takes a few seconds. Write results in a temporary folder with `--out DIR`.

## Pick the command from the shape

The camera sees raised edges too far apart, so the height of the edges decides everything.

| Object | Command | Height |
|---|---|---|
| Round section, even tapered or stepped: pen, handle, rod, knob | `round` | Worked out for you |
| Hexagonal pencil or bar lying on a flat | `round --section hex` | Worked out. Diameters are corner to corner |
| Plate, box, bracket, any flat part | `caliper --height H` | You give it: the thickness for the top edges, 0 for a contour that touches the paper |
| Screw or bolt lying down | `caliper --height H` | Half the diameter at the place you measure |
| Oval or triangular body | `round a.jpg b.jpg`, the object turned by 90° around its axis | Approximate: the largest value is kept |

**`round` gives a wrong answer for a flat object and cannot detect it.** Look at the photo and decide. If you cannot tell the shape or the height, ask the user. Do not guess.

## Steps

1. **See it flat.** `gridcaliper view photo.jpg --out DIR`, then open `DIR/photo_view.png`. The ruler is in mm, x to the right and y down. The blue boxes are rough: never report their size. Zoom with `--zoom x0,y0:x1,y1`.
2. **Read the first lines printed.** They give the grid error, the pixels per mm and the camera height. Pass every `warning:` on to the user.
3. **Measure.**
   - `gridcaliper round photo.jpg --at 40 100 --out DIR` prints the diameter at 40 and 100 mm from the thin end.
   - `gridcaliper caliper photo.jpg x1,y1 x2,y2 --height H` takes rough points read on the view, within 1 mm of the two edges. You can give several pairs. Choose points where the two edges face each other.
4. **Check the contour.** For `round`, open `DIR/photo_round.png`. The blue line must follow both edges and the red line must sit on the end of the object. If not, fix it with the table below and run again.
5. **Report** the value, what was measured, and the error: about ± 0.15 mm on a diameter in good conditions. This is an estimate. Say so when a fit depends on it.

## When something is wrong

| What you see | What to do |
|---|---|
| "No grid found" | Ask for another photo: sharper, closer, more squares visible |
| "not a readable image" | iPhone HEIC file: convert it to JPEG |
| "No elongated object found" | White, clear or metallic object. Read both ends on the view, then `--axis x1,y1:x2,y2 --width W`, thin end first |
| Another object was measured | `--rank 1` for the next one |
| Distances start from the wrong end | `--flip` |
| The red line stops 1.5 mm before the real end | `--offset 1.5` |
| Dimensions wrong by the same ratio everywhere | The squares are not 4 mm: `--pitch 5`, or the size measured with a ruler |
| A white object touches its shadow | It can read up to 0.4 mm too thin. Ask for softer light, or for a strip of paper wrapped once around the object: length of one turn divided by 3.1416 |

## Make a part that fits

```bash
gridcaliper round handle.jpg --out DIR --export scad freecad stl csv
```

`handle.scad` contains `part(clearance)`, the measured body with its thin end at z = 0. Subtract it:

```openscad
use <handle.scad>
difference() {
  my_holder();
  part(clearance = 0.3);   // added to the diameter
}
```

For FreeCAD, `handle.FCStd` is an editable document: the table `Dimensions` holds every diameter and the cell `clearance`, and the solid `Body` follows. If the command says that FreeCAD was not found, give the user `handle.FCMacro` to run once in FreeCAD. In a FreeCAD script, open the document, set the clearance, recompute, then cut `Body` from the part:

```python
doc = FreeCAD.openDocument("handle.FCStd")
doc.Dimensions.set("clearance", "=0.3 mm")
doc.recompute()
hole = doc.Body.Shape
```

- The clearance must cover the error of the measurement and that of the printer.
- Print a short test ring first, before any large part. Tell the user why.
- The STL and the FreeCAD document have no clearance unless you add `--clearance 0.3`.

## From Python

```python
from gridcaliper import Photo, caliper, combine, measure_round

photo = Photo("handle.jpg", pitch=4)
print(photo.summary(), photo.warnings())
profile = measure_round(photo)  # section="hex", axis=((x1, y1), (x2, y2)), flip=True...
diameter, variation = profile.between(30, 45)  # seat of a ring: useful diameter, and how much it varies
distance, spread, ends = caliper(photo, (5, -8.6), (14.2, 1.2), height=2)
```

## Ask for a good photo

Give the user this list when a photo must be taken again:

- phone right above the object, about 25 cm away, no zoom;
- flat paper with free squares all around;
- object turned 30 to 45° from the lines;
- soft light, no hard shadow touching the object;
- the original JPEG file, not a copy from a messaging app.

## Check your installation

In a copy of the repository, this must print 8.3 mm twice (within 0.05):

```bash
gridcaliper round examples/stabilo-point-88.jpg --section hex --at 38 106
```
