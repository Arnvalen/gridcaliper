# Contributing

## The most useful thing: compare with callipers

No real object has been checked against callipers yet. Ten minutes of your time would help a lot:

1. Choose one to five objects: a drill shank, a pen, a dowel, a bolt. Rigid and not white, to begin with.
2. Measure each one with callipers at two or three places, and note the distance from the thin end.
3. Take the photo as described in the [README](README.md#take-a-good-photo).
4. Run `gridcaliper round photo.jpg --at ...`.
5. Open an issue with your values, the output of the command, the phone model and the photo. Remove the location from the photo first if you share the original file.

Bad results are as useful as good ones.

## Code

```bash
pip install -e ".[dev]"
pytest
ruff check . && ruff format --check .
```

The tests draw their own photos, with dimensions known exactly. A change in the measuring code needs a test there.

## Licence of contributions

Contributions are published under the same licence as the project, [Apache 2.0](LICENSE).

## Ideas

- A version that runs in the browser, so that nobody has to install Python.
- Better edges for white, clear and metallic objects.
- The height of any object from two photos taken from different places, so that the shape no longer matters.
- Oval and triangular sections from two photos.
- Printed grids other than squares (dot paper, cutting mats).
