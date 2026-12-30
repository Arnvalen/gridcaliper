# How it works

## 1. Find the grid

1. The photo is reduced to thin dark lines, normalised by local contrast, so shadows vanish.
2. A Fourier transform of small tiles gives the pitch and the two directions of the grid.
3. From one sharp crossing, the tool walks to the four neighbours, corrects their position, and repeats. It goes around the object by itself.
4. All the crossings (often one to four thousand) are used to fit a homography and two radial distortion terms. Wrong crossings are dropped.

The focal length stored in the photo then gives the position of the camera above the paper. Without it, a usual value is assumed and a warning is printed.

## 2. Find sharp edges, not shadows

The object is straightened along its axis and the edges are searched on each side:

- The edge of a shadow is soft. Only edges that are stronger at 0.09 mm than at 0.45 mm count.
- A strong hue, or black, is surely the object. The contour cannot leave it outside.
- When two sharp edges are close together, the outer one wins. Otherwise printed text would be taken for the edge.
- The best continuous path is found by dynamic programming. A collar is allowed, but a jump has a cost.
- The final position is read in linear light, where blur is symmetrical.

## 3. Remove the effect of height

![The lines of sight touch the round object above the paper](images/height.svg)

Let the camera be at height `Z`, and the axis of the object at height `h` above the paper. The two lines of sight that touch the object meet the paper at `e1` and `e2`, measured from the foot of the camera. For a circle tangent to both lines:

```
diameter = 2 (e2 - e1) (Z - h) / (sqrt(Z² + e1²) + sqrt(Z² + e2²))
```

The height `h` is not known, but it follows from the shape. For a cylinder lying on the paper, `h` is its radius. So:

1. take the width seen as a first diameter;
2. deduce the height of the axis;
3. correct the width, and start again.

The correction shrinks at each round by a factor of about `r / Z`, so eight rounds are far more than needed.

A **tapered** object leans. It touches the paper at two points, one on each side of its centre of gravity. These points are an edge of the upper convex hull of the radius along the axis. This gives a straight line for the height of the axis, and therefore a height at every point.

A **hexagonal** bar lying on a flat shows two corners, both at the height of the axis: `h = r cos 30°`, with `r` the corner radius.

## Limits of the model

- The object must lie on the paper, not on a clip or a button.
- The section must be round or hexagonal. For another section, one photo gives one width only.
- The paper is assumed flat. The error printed with each photo shows how true that is.
