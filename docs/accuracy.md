# Accuracy

What has been checked, and what has not. State of 30 December 2026, version 0.1.0.

## Scale

- The 1 mm marks of a set square lying on the paper read 1.000 mm over a length of 99 mm.
- The 4 mm paper used for the tests was checked on a flatbed scan. The scanner itself was calibrated on marks drawn 170 mm apart by a machine. The squares measure 4.00 mm.

Your paper may differ. Check it once with a ruler and pass the true value to `--pitch`.

## Synthetic photos

The test suite draws objects with exact dimensions, with perspective, shadow, blur and noise, at 8 to 15 pixels per mm.

| Object | Seen | Measured | True |
|---|---|---|---|
| Dark blue tapered handle, leaning, camera at 170 mm, thick part | 9.95 | 9.60 | 9.60 |
| Same, thin part | 8.20 | 7.95 | 7.94 |
| Orange hexagonal bar, camera at 230 mm | 8.42 | 8.29 | 8.30 |
| Black tapered handle, camera at 200 mm, 106 mm from the tip | 8.20 | 7.98 | 7.94 |
| **White handle touching its own shadow**, axis given by hand | | **9.19** | **9.60** |

Length: within 1 mm.

## Real photos

| Object | Camera height | Seen | Measured |
|---|---|---|---|
| STABILO point 88, corner to corner | 58 mm | 8.72 | 8.19 |
| Same pen | 166 mm | 8.47 | 8.28 |

A copy of the second photo, reduced to 1200 x 1600 pixels and without its focal length as a messaging app would do, reads 8.24 and 8.16 mm where the original reads 8.31 and 8.30.

The two photos disagree by 0.25 mm before the correction and by 0.09 mm after. The true value is not known: **no real object has been compared with callipers yet.** The figure of ± 0.15 mm is an estimate based on this page.

## Known weak points

- **Objects that are not round.** `round` deduces the height from the width. This holds for round and hexagonal sections only, and the tool cannot see that an object is flat. Calculated for a camera at 250 mm: an oval pen 12 mm wide and 8 mm high reads 11.9 mm, but a plate 40 mm wide and 3 mm thick reads 37.4 mm. Use `caliper --height` for those.
- **White, clear or grey objects.** They are rarely found by themselves (use `--axis`), and an edge lost in a shadow of the same brightness reads too far inside. To check a round object, wrap a strip of paper around it, mark one turn, lay the strip on the grid and divide by 3.1416.
- **Threads.** The contour is smoothed along the axis, so a thread reads near its root diameter.
- **Printed text** close to an edge can carve a dip of about 0.25 mm. `at()`, `between()` and the exports ignore it. The raw CSV does not.
- **Curved paper.** Look at the error printed for each photo. Above 0.15 mm, take another one.
- **Tips under 1 mm** are located, but their diameter is not measured.
