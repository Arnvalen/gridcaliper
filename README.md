# gridcaliper

**Measure small objects from one phone photo taken on graph paper.**

[Version française](README.fr.md)

![A pen photographed on graph paper, then its diameter all along the body](docs/images/from-photo-to-profile.png)

Put the object on a sheet of squared paper, take a photo from above, and read dimensions in millimetres. The grid gives the scale, the perspective and the lens distortion. You print no marker and place no coin.

Round objects (pens, handles, rods, knobs) get special care. Their edges are above the paper, so every photo shows them too large. gridcaliper works out the height from the shape itself and removes that error. You get the diameter **all along the object**, ready to subtract from a 3D model.

## Is it for you?

| Your situation | Use |
|---|---|
| Someone sends you a photo of a part you do not have in your hands | `view`, then `caliper` |
| You design a holder, a sleeve or a handle for a tapered object, and one diameter is not enough | `round --export scad` or `freecad` |
| You want dimensions from a script or an AI assistant, with a stated error | any command, or the Python API |
| You have callipers and need one diameter | Use the callipers: faster and more accurate |
| You need a tolerance under 0.1 mm | Not this tool |
| The object is neither round nor hexagonal | `caliper`, with a height you know. `round` would be wrong |
| You want the outline of a flat tool for a drawer insert | [Tracefinity](https://github.com/tracefinity/tracefinity) or [GridSnap](https://github.com/danimap27/gridsnap) |

## Install

Python 3.10 or later.

```bash
pip install git+https://github.com/Arnvalen/gridcaliper
```

It needs only numpy, scipy and Pillow.

## Use

**1. See the photo flat, with a ruler in mm.**

```bash
gridcaliper view photo.jpg
```

<img src="docs/images/flat-view.png" width="420" alt="The same photo seen exactly from above, with a ruler in millimetres">

**2. Measure between two edges.** Read two rough points on the view. The tool finds the sharp edge next to each one.

```bash
gridcaliper caliper photo.jpg 5.0,-8.6 14.2,1.2 --height 2
```

`--height` is the height of those edges above the paper: half the thickness for a screw lying down, the full thickness for the top of a plate.

**3. Measure a round object all along.** The height is worked out for you.

```bash
gridcaliper round pen.jpg --at 38 106 --export scad freecad stl csv
```

Then, in OpenSCAD:

```openscad
use <pen.scad>
difference() {
  my_holder();
  part(clearance = 0.2);   // the pen, 0.2 mm larger
}
```

Or in FreeCAD: open `pen.FCStd`, an editable document. Its table holds every diameter and the clearance, and the body follows. Subtract it from your part with *Part > Boolean > Cut*. If FreeCAD is not found on your computer, run `pen.FCMacro` in FreeCAD once to get the same document.

Always open the picture written next to the results. The blue line must follow the object.

Useful options:

| Option | When |
|---|---|
| `--pitch 5` | Squares of 5 mm (the default is 4 mm) |
| `--section hex` | Hexagonal pencil or bar lying on a flat. Values are corner to corner |
| `--axis x1,y1:x2,y2` | The object is not found by itself: white, clear or metallic |
| `--flip` | Count the distances from the thick end |
| `round a.jpg b.jpg` | Two photos, the object turned by 90° around its axis: reveals an oval or triangular body |

Try it on the photo above:

```bash
gridcaliper round examples/stabilo-point-88.jpg --section hex --at 38 106
```

In Python:

```python
from gridcaliper import Photo, caliper, measure_round

photo = Photo("pen.jpg", pitch=4)
profile = measure_round(photo)
print(profile.at(38), profile.length)
```

## Use it with an AI agent

The repository contains a skill that teaches an agent to pick the right command, check the picture and state the error. Then you only send a photo and ask, for example, "make a ring that fits this handle".

In Claude Code:

```
/plugin marketplace add Arnvalen/gridcaliper
/plugin install gridcaliper@gridcaliper
```

For another agent, give it [skills/gridcaliper/SKILL.md](skills/gridcaliper/SKILL.md). It is plain text and works without the plugin.

## Take a good photo

- Hold the phone above the object, about 25 cm away, at 1x zoom.
- Keep the paper flat, with a few free squares all around the object.
- Turn the object 30 to 45° from the lines of the grid.
- Use soft light. A hard shadow touching the object hides its edge.
- Send the original file, in JPEG. Messaging apps shrink the photo and remove the focal length: such a copy of the example reads about 0.1 mm lower.
- Check your paper once with a ruler: 25 squares of 4 mm must span 100 mm.

## How accurate is it?

Plan for about **± 0.15 mm** on a diameter. This is a careful estimate, not a certified figure:

- On synthetic photos of coloured or black objects with known dimensions, the error stays under 0.1 mm. The test suite checks this.
- Two photos of the same pen, taken from 58 and 166 mm, give 8.19 and 8.28 mm. Before the height correction, they gave 8.72 and 8.47 mm.
- No real object has been compared with callipers yet. **[You can help](CONTRIBUTING.md).**

Known weak points: `round` cannot tell that an object is flat (a plate 40 mm wide and 3 mm thick would read about 2.6 mm too narrow), a white object next to its own shadow can read up to 0.4 mm too thin, and a thread is read near its root. Details in [docs/accuracy.md](docs/accuracy.md).

## Why the height matters

<img src="docs/images/height.svg" width="480" alt="The lines of sight touch the round object above the paper and meet the paper further apart than its diameter">

A 10 mm rod seen from 17 cm looks about 3 % too large. The usual advice is to step back or to type the thickness of the object. For a round object there is a better way: the width gives a radius, the radius gives the height of the axis, and the height corrects the width. A few rounds are enough. A tapered object leans on the paper, so its height is worked out at every point. This works only because the shape ties the height to the width; for any other shape, you give the height. See [docs/how-it-works.md](docs/how-it-works.md).

## Other tools

Checked on 30 December 2026.

| Tool | Made for | Scale | Height of the object |
|---|---|---|---|
| [Tracefinity](https://github.com/tracefinity/tracefinity) | Outlines of tools for Gridfinity bins | Sheet of paper | Not corrected; its guide explains how to fix the size by hand |
| [Gridfinity Layout Tool](https://github.com/andymai/gridfinity-layout-tool) | Drawer layouts, with outlines from photos | Sheet, printed marks or card | Mentioned as a source of error |
| [GridSnap](https://github.com/danimap27/gridsnap) | Outlines of tools for Gridfinity bins | Printed markers | Corrected from a height you type |
| **gridcaliper** | Dimensions, and round objects all along | Graph paper | Worked out from the shape for round objects; typed for `caliper` |

If you know another one, please open an issue.

## Background

This started with a pen plotter made from a small 3D printer. Each pen needed two rings, and pens are neither the same size nor straight. Photos on graph paper were already on the desk, so the grid became the ruler. The pen was only the first use: nothing here is specific to pens.

## License

[Apache 2.0](LICENSE). You can use, change and sell it, on one condition: **credit the original work**. If you share the code or a modified version, keep the content of [NOTICE](NOTICE), with the name and the link, and say what you changed.

If you only publish something made with the tool, such as a part, an article or a video, nothing is required, but a link to this page is welcome.
