#!/usr/bin/env python3
"""Convert SVG outlines into SwiftUI code you can animate.

Two modes:

  Shape (default): emits a `struct <Name>: Shape` that draws every supported
  element, scaled aspect-fit into the shape's rect. Use it with trim (draw-on),
  fills, strokes, and FollowPath.

      python3 svg_to_swiftui.py logo.svg --name LogoShape > LogoShape.swift

  Sample: emits N points evenly spaced along the first outline, in unit
  coordinates (0...1, aspect preserved, centered). Two outlines sampled with the
  same N can be morphed with MorphingPolygon.

      python3 svg_to_swiftui.py blob.svg --sample 120 --name blobPoints > BlobPoints.swift

Input can be an .svg file or a raw path string (`--d "M0 0 L10 10 Z"`).
Supports path commands M L H V C S Q T A Z (absolute and relative), plus
<polygon>, <polyline>, <line>, <rect> (with rx/ry), <circle>, <ellipse>.
Ignores `transform` attributes; flatten transforms in the design tool first.
Standard library only.
"""

from __future__ import annotations

import argparse
import math
import re
import sys
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field

# --------------------------------------------------------------------------- #
# Geometry model: every outline becomes subpaths of move/line/cubic/quad/close.
# --------------------------------------------------------------------------- #

Point = tuple[float, float]


@dataclass
class Segment:
    kind: str                 # "M", "L", "C", "Q", "Z"
    points: list[Point]       # M/L: [end]; C: [c1, c2, end]; Q: [c, end]; Z: []


@dataclass
class Outline:
    segments: list[Segment] = field(default_factory=list)
    even_odd: bool = False


# --------------------------------------------------------------------------- #
# Path data parser
# --------------------------------------------------------------------------- #

_NUMBER = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")
_COMMANDS = set("MmLlHhVvCcSsQqTtAaZz")
_ARG_COUNTS = {"M": 2, "L": 2, "H": 1, "V": 1, "C": 6, "S": 4, "Q": 4, "T": 2, "A": 7, "Z": 0}


class PathDataError(ValueError):
    pass


class _Scanner:
    def __init__(self, data: str):
        self.s = data
        self.i = 0

    def _skip(self) -> None:
        while self.i < len(self.s) and (self.s[self.i].isspace() or self.s[self.i] == ","):
            self.i += 1

    def at_end(self) -> bool:
        self._skip()
        return self.i >= len(self.s)

    def peek_command(self) -> str | None:
        self._skip()
        if self.i < len(self.s) and self.s[self.i] in _COMMANDS:
            return self.s[self.i]
        return None

    def take_command(self) -> str:
        cmd = self.peek_command()
        if cmd is None:
            raise PathDataError(f"expected a command at offset {self.i}: {self.s[self.i:self.i + 20]!r}")
        self.i += 1
        return cmd

    def has_number(self) -> bool:
        self._skip()
        return self.i < len(self.s) and (self.s[self.i].isdigit() or self.s[self.i] in "+-.")

    def number(self) -> float:
        self._skip()
        match = _NUMBER.match(self.s, self.i)
        if not match:
            raise PathDataError(f"expected a number at offset {self.i}: {self.s[self.i:self.i + 20]!r}")
        self.i = match.end()
        return float(match.group())

    def flag(self) -> int:
        # Arc flags are single characters and may be packed together ("a1 1 0 00.5.5").
        self._skip()
        if self.i < len(self.s) and self.s[self.i] in "01":
            self.i += 1
            return int(self.s[self.i - 1])
        raise PathDataError(f"expected an arc flag (0 or 1) at offset {self.i}")


def parse_path_data(data: str) -> list[Segment]:
    scan = _Scanner(data)
    segments: list[Segment] = []
    cur: Point = (0.0, 0.0)
    start: Point = (0.0, 0.0)
    last_cubic_ctrl: Point | None = None
    last_quad_ctrl: Point | None = None
    cmd: str | None = None

    while not scan.at_end():
        next_cmd = scan.peek_command()
        if next_cmd is not None:
            cmd = scan.take_command()
        elif cmd is None:
            raise PathDataError("path data must start with a command")
        elif cmd in "Zz":
            raise PathDataError("numbers after Z without a new command")
        # else: implicit repetition of the previous command

        upper = cmd.upper()
        rel = cmd.islower()
        ox, oy = cur if rel else (0.0, 0.0)

        if upper == "Z":
            segments.append(Segment("Z", []))
            cur = start
            last_cubic_ctrl = last_quad_ctrl = None
            continue

        if upper == "M":
            x, y = scan.number() + ox, scan.number() + oy
            segments.append(Segment("M", [(x, y)]))
            cur = start = (x, y)
            cmd = "l" if rel else "L"       # subsequent pairs are implicit lineto
            last_cubic_ctrl = last_quad_ctrl = None
        elif upper == "L":
            x, y = scan.number() + ox, scan.number() + oy
            segments.append(Segment("L", [(x, y)]))
            cur = (x, y)
            last_cubic_ctrl = last_quad_ctrl = None
        elif upper == "H":
            x = scan.number() + (cur[0] if rel else 0.0)
            cur = (x, cur[1])
            segments.append(Segment("L", [cur]))
            last_cubic_ctrl = last_quad_ctrl = None
        elif upper == "V":
            y = scan.number() + (cur[1] if rel else 0.0)
            cur = (cur[0], y)
            segments.append(Segment("L", [cur]))
            last_cubic_ctrl = last_quad_ctrl = None
        elif upper == "C":
            c1 = (scan.number() + ox, scan.number() + oy)
            c2 = (scan.number() + ox, scan.number() + oy)
            end = (scan.number() + ox, scan.number() + oy)
            segments.append(Segment("C", [c1, c2, end]))
            cur, last_cubic_ctrl, last_quad_ctrl = end, c2, None
        elif upper == "S":
            c1 = _reflect(last_cubic_ctrl, cur)
            c2 = (scan.number() + ox, scan.number() + oy)
            end = (scan.number() + ox, scan.number() + oy)
            segments.append(Segment("C", [c1, c2, end]))
            cur, last_cubic_ctrl, last_quad_ctrl = end, c2, None
        elif upper == "Q":
            c = (scan.number() + ox, scan.number() + oy)
            end = (scan.number() + ox, scan.number() + oy)
            segments.append(Segment("Q", [c, end]))
            cur, last_quad_ctrl, last_cubic_ctrl = end, c, None
        elif upper == "T":
            c = _reflect(last_quad_ctrl, cur)
            end = (scan.number() + ox, scan.number() + oy)
            segments.append(Segment("Q", [c, end]))
            cur, last_quad_ctrl, last_cubic_ctrl = end, c, None
        elif upper == "A":
            rx, ry = abs(scan.number()), abs(scan.number())
            rotation = scan.number()
            large_arc, sweep = scan.flag(), scan.flag()
            end = (scan.number() + ox, scan.number() + oy)
            for c1, c2, e in arc_to_cubics(cur, end, rx, ry, rotation, large_arc, sweep):
                segments.append(Segment("C", [c1, c2, e]))
            cur = end
            last_cubic_ctrl = last_quad_ctrl = None
        else:  # pragma: no cover - guarded by _COMMANDS
            raise PathDataError(f"unsupported command {cmd}")

        if scan.peek_command() is None and not scan.at_end() and not scan.has_number():
            raise PathDataError(f"unexpected character at offset {scan.i}")

    return segments


def _reflect(ctrl: Point | None, about: Point) -> Point:
    if ctrl is None:
        return about
    return (2 * about[0] - ctrl[0], 2 * about[1] - ctrl[1])


def arc_to_cubics(p0: Point, p1: Point, rx: float, ry: float, phi_deg: float,
                  large_arc: int, sweep: int) -> list[tuple[Point, Point, Point]]:
    """SVG elliptical arc (endpoint form) to cubic Béziers, per SVG 1.1 F.6.5/F.6.6."""
    if p0 == p1:
        return []
    if rx == 0 or ry == 0:
        return [(p0, p1, p1)]  # degenerate: straight line

    phi = math.radians(phi_deg % 360)
    cos_phi, sin_phi = math.cos(phi), math.sin(phi)
    dx, dy = (p0[0] - p1[0]) / 2, (p0[1] - p1[1]) / 2
    x1p = cos_phi * dx + sin_phi * dy
    y1p = -sin_phi * dx + cos_phi * dy

    # Scale radii up if they can't span the endpoints.
    lam = (x1p ** 2) / (rx ** 2) + (y1p ** 2) / (ry ** 2)
    if lam > 1:
        scale = math.sqrt(lam)
        rx, ry = rx * scale, ry * scale

    num = rx ** 2 * ry ** 2 - rx ** 2 * y1p ** 2 - ry ** 2 * x1p ** 2
    den = rx ** 2 * y1p ** 2 + ry ** 2 * x1p ** 2
    coef = math.sqrt(max(0.0, num / den)) if den else 0.0
    if large_arc == sweep:
        coef = -coef
    cxp = coef * (rx * y1p / ry)
    cyp = coef * (-ry * x1p / rx)
    cx = cos_phi * cxp - sin_phi * cyp + (p0[0] + p1[0]) / 2
    cy = sin_phi * cxp + cos_phi * cyp + (p0[1] + p1[1]) / 2

    def angle(ux: float, uy: float, vx: float, vy: float) -> float:
        a = math.atan2(ux * vy - uy * vx, ux * vx + uy * vy)
        return a

    theta1 = angle(1, 0, (x1p - cxp) / rx, (y1p - cyp) / ry)
    dtheta = angle((x1p - cxp) / rx, (y1p - cyp) / ry, (-x1p - cxp) / rx, (-y1p - cyp) / ry)
    if not sweep and dtheta > 0:
        dtheta -= 2 * math.pi
    elif sweep and dtheta < 0:
        dtheta += 2 * math.pi

    pieces = max(1, math.ceil(abs(dtheta) / (math.pi / 2) - 1e-9))
    delta = dtheta / pieces
    k = 4 / 3 * math.tan(delta / 4)

    def point(t: float) -> Point:
        x, y = rx * math.cos(t), ry * math.sin(t)
        return (cos_phi * x - sin_phi * y + cx, sin_phi * x + cos_phi * y + cy)

    def derivative(t: float) -> Point:
        x, y = -rx * math.sin(t), ry * math.cos(t)
        return (cos_phi * x - sin_phi * y, sin_phi * x + cos_phi * y)

    curves = []
    t = theta1
    for i in range(pieces):
        t2 = t + delta
        a, b = point(t), point(t2)
        da, db = derivative(t), derivative(t2)
        c1 = (a[0] + k * da[0], a[1] + k * da[1])
        c2 = (b[0] - k * db[0], b[1] - k * db[1])
        end = p1 if i == pieces - 1 else b  # land exactly on the requested endpoint
        curves.append((c1, c2, end))
        t = t2
    return curves


# --------------------------------------------------------------------------- #
# SVG element support
# --------------------------------------------------------------------------- #

def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _float(el: ET.Element, name: str, default: float = 0.0) -> float:
    raw = el.get(name)
    if raw is None:
        return default
    match = _NUMBER.match(raw.strip())
    return float(match.group()) if match else default


def _points_attr(raw: str) -> list[Point]:
    nums = [float(n) for n in _NUMBER.findall(raw or "")]
    return list(zip(nums[0::2], nums[1::2]))


def _ellipse_segments(cx: float, cy: float, rx: float, ry: float) -> list[Segment]:
    k = 0.5522847498307936  # 4/3 * (sqrt(2) - 1)
    ox, oy = rx * k, ry * k
    return [
        Segment("M", [(cx + rx, cy)]),
        Segment("C", [(cx + rx, cy + oy), (cx + ox, cy + ry), (cx, cy + ry)]),
        Segment("C", [(cx - ox, cy + ry), (cx - rx, cy + oy), (cx - rx, cy)]),
        Segment("C", [(cx - rx, cy - oy), (cx - ox, cy - ry), (cx, cy - ry)]),
        Segment("C", [(cx + ox, cy - ry), (cx + rx, cy - oy), (cx + rx, cy)]),
        Segment("Z", []),
    ]


def element_outline(el: ET.Element) -> Outline | None:
    tag = _local(el.tag)
    even_odd = (el.get("fill-rule") or "").strip() == "evenodd" or "fill-rule:evenodd" in (el.get("style") or "").replace(" ", "")
    if tag == "path":
        d = el.get("d")
        return Outline(parse_path_data(d), even_odd) if d else None
    if tag in ("polygon", "polyline"):
        pts = _points_attr(el.get("points", ""))
        if not pts:
            return None
        segs = [Segment("M", [pts[0]])] + [Segment("L", [p]) for p in pts[1:]]
        if tag == "polygon":
            segs.append(Segment("Z", []))
        return Outline(segs, even_odd)
    if tag == "line":
        return Outline([Segment("M", [(_float(el, "x1"), _float(el, "y1"))]),
                        Segment("L", [(_float(el, "x2"), _float(el, "y2"))])])
    if tag == "rect":
        x, y, w, h = _float(el, "x"), _float(el, "y"), _float(el, "width"), _float(el, "height")
        if w <= 0 or h <= 0:
            return None
        rx = el.get("rx")
        ry = el.get("ry")
        rxv = _float(el, "rx") if rx is not None else (_float(el, "ry") if ry is not None else 0.0)
        ryv = _float(el, "ry") if ry is not None else rxv
        rxv, ryv = min(rxv, w / 2), min(ryv, h / 2)
        if rxv == 0 or ryv == 0:
            return Outline([Segment("M", [(x, y)]), Segment("L", [(x + w, y)]), Segment("L", [(x + w, y + h)]),
                            Segment("L", [(x, y + h)]), Segment("Z", [])], even_odd)
        k = 0.5522847498307936
        ox, oy = rxv * k, ryv * k
        return Outline([
            Segment("M", [(x + rxv, y)]),
            Segment("L", [(x + w - rxv, y)]),
            Segment("C", [(x + w - rxv + ox, y), (x + w, y + ryv - oy), (x + w, y + ryv)]),
            Segment("L", [(x + w, y + h - ryv)]),
            Segment("C", [(x + w, y + h - ryv + oy), (x + w - rxv + ox, y + h), (x + w - rxv, y + h)]),
            Segment("L", [(x + rxv, y + h)]),
            Segment("C", [(x + rxv - ox, y + h), (x, y + h - ryv + oy), (x, y + h - ryv)]),
            Segment("L", [(x, y + ryv)]),
            Segment("C", [(x, y + ryv - oy), (x + rxv - ox, y), (x + rxv, y)]),
            Segment("Z", []),
        ], even_odd)
    if tag == "circle":
        r = _float(el, "r")
        return Outline(_ellipse_segments(_float(el, "cx"), _float(el, "cy"), r, r), even_odd) if r > 0 else None
    if tag == "ellipse":
        rx, ry = _float(el, "rx"), _float(el, "ry")
        return Outline(_ellipse_segments(_float(el, "cx"), _float(el, "cy"), rx, ry), even_odd) if rx > 0 and ry > 0 else None
    return None


def load_svg(path: str) -> tuple[list[Outline], tuple[float, float, float, float] | None, list[str]]:
    tree = ET.parse(path)
    root = tree.getroot()
    warnings: list[str] = []
    view_box = None
    if root.get("viewBox"):
        nums = [float(n) for n in _NUMBER.findall(root.get("viewBox"))]
        if len(nums) == 4 and nums[2] > 0 and nums[3] > 0:
            view_box = (nums[0], nums[1], nums[2], nums[3])
    elif root.get("width") and root.get("height"):
        view_box = (0.0, 0.0, _float(root, "width"), _float(root, "height"))

    outlines = []
    for el in root.iter():
        tag = _local(el.tag)
        if tag in ("defs", "clipPath", "mask", "symbol"):
            continue
        if el.get("transform"):
            warnings.append(f"<{tag}> has a transform that was ignored: {el.get('transform')}")
        outline = element_outline(el)
        if outline and outline.segments:
            outlines.append(outline)
    return outlines, view_box, warnings


# --------------------------------------------------------------------------- #
# Bounds, flattening, sampling
# --------------------------------------------------------------------------- #

def _cubic(p0: Point, c1: Point, c2: Point, p1: Point, t: float) -> Point:
    u = 1 - t
    return (u ** 3 * p0[0] + 3 * u * u * t * c1[0] + 3 * u * t * t * c2[0] + t ** 3 * p1[0],
            u ** 3 * p0[1] + 3 * u * u * t * c1[1] + 3 * u * t * t * c2[1] + t ** 3 * p1[1])


def _quad(p0: Point, c: Point, p1: Point, t: float) -> Point:
    u = 1 - t
    return (u * u * p0[0] + 2 * u * t * c[0] + t * t * p1[0], u * u * p0[1] + 2 * u * t * c[1] + t * t * p1[1])


def flatten(segments: list[Segment], steps: int = 32) -> list[list[Point]]:
    """Polyline per subpath. Closed subpaths end where they started."""
    polylines: list[list[Point]] = []
    current: list[Point] = []
    cur: Point = (0.0, 0.0)
    start: Point = (0.0, 0.0)
    for seg in segments:
        if seg.kind == "M":
            if len(current) > 1:
                polylines.append(current)
            cur = start = seg.points[0]
            current = [cur]
        elif seg.kind == "L":
            cur = seg.points[0]
            current.append(cur)
        elif seg.kind == "C":
            c1, c2, end = seg.points
            current.extend(_cubic(cur, c1, c2, end, i / steps) for i in range(1, steps + 1))
            cur = end
        elif seg.kind == "Q":
            c, end = seg.points
            current.extend(_quad(cur, c, end, i / steps) for i in range(1, steps + 1))
            cur = end
        elif seg.kind == "Z":
            if current and current[-1] != start:
                current.append(start)
            cur = start
    if len(current) > 1:
        polylines.append(current)
    return polylines


def bounds(outlines: list[Outline]) -> tuple[float, float, float, float]:
    xs, ys = [], []
    for outline in outlines:
        for poly in flatten(outline.segments, steps=16):
            xs.extend(p[0] for p in poly)
            ys.extend(p[1] for p in poly)
    if not xs:
        raise PathDataError("no drawable geometry found")
    return min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)


def resample(polyline: list[Point], count: int) -> list[Point]:
    """`count` points evenly spaced by arc length along a closed polyline."""
    pts = polyline[:]
    if pts[0] != pts[-1]:
        pts.append(pts[0])
    lengths = [0.0]
    for a, b in zip(pts, pts[1:]):
        lengths.append(lengths[-1] + math.dist(a, b))
    total = lengths[-1]
    if total == 0:
        raise PathDataError("outline has zero length")
    out = []
    j = 0
    for i in range(count):
        target = total * i / count
        while lengths[j + 1] < target:
            j += 1
        seg_len = lengths[j + 1] - lengths[j]
        t = 0.0 if seg_len == 0 else (target - lengths[j]) / seg_len
        a, b = pts[j], pts[j + 1]
        out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
    return out


# --------------------------------------------------------------------------- #
# Swift emitters
# --------------------------------------------------------------------------- #

def _fmt(v: float) -> str:
    text = f"{v:.4f}".rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text


def emit_shape(outlines: list[Outline], view_box: tuple[float, float, float, float], name: str, source: str) -> str:
    vx, vy, vw, vh = view_box
    lines = [
        "import SwiftUI",
        "",
        f"/// Generated by svg_to_swiftui.py from {source} (viewBox {_fmt(vx)} {_fmt(vy)} {_fmt(vw)} {_fmt(vh)}).",
        "/// Drawn aspect-fit and centered in the rect. Subpaths keep the SVG's drawing order,",
        "/// so `.trim(from:to:)` draws them in sequence.",
    ]
    if any(o.even_odd for o in outlines):
        lines.append("/// The SVG uses the even-odd fill rule: fill with `.fill(style: FillStyle(eoFill: true))`.")
    lines += [
        f"struct {name}: Shape {{",
        "    func path(in rect: CGRect) -> Path {",
        f"        let scale = min(rect.width / {_fmt(vw)}, rect.height / {_fmt(vh)})",
        f"        let originX = rect.midX - {_fmt(vx + vw / 2)} * scale   // viewBox center lands on rect center",
        f"        let originY = rect.midY - {_fmt(vy + vh / 2)} * scale",
        "        func p(_ x: CGFloat, _ y: CGFloat) -> CGPoint {",
        "            CGPoint(x: originX + x * scale, y: originY + y * scale)",
        "        }",
        "",
        "        var path = Path()",
    ]
    for outline in outlines:
        for seg in outline.segments:
            pts = [f"p({_fmt(x)}, {_fmt(y)})" for x, y in seg.points]
            if seg.kind == "M":
                lines.append(f"        path.move(to: {pts[0]})")
            elif seg.kind == "L":
                lines.append(f"        path.addLine(to: {pts[0]})")
            elif seg.kind == "C":
                lines.append(f"        path.addCurve(to: {pts[2]}, control1: {pts[0]}, control2: {pts[1]})")
            elif seg.kind == "Q":
                lines.append(f"        path.addQuadCurve(to: {pts[1]}, control: {pts[0]})")
            elif seg.kind == "Z":
                lines.append("        path.closeSubpath()")
    lines += ["        return path", "    }", "}", ""]
    return "\n".join(lines)


def emit_samples(outlines: list[Outline], count: int, name: str, source: str) -> str:
    polylines = [poly for o in outlines for poly in flatten(o.segments, steps=64)]
    if not polylines:
        raise PathDataError("no outline to sample")
    first = polylines[0]
    samples = resample(first, count)

    # Unit coordinates: aspect preserved, centered in 0...1.
    xs, ys = [p[0] for p in first], [p[1] for p in first]
    minx, miny = min(xs), min(ys)
    size = max(max(xs) - minx, max(ys) - miny) or 1.0
    padx = (size - (max(xs) - minx)) / 2
    pady = (size - (max(ys) - miny)) / 2
    unit = [((x - minx + padx) / size, (y - miny + pady) / size) for x, y in samples]

    body = ",\n".join(f"    CGPoint(x: {_fmt(x)}, y: {_fmt(y)})" for x, y in unit)
    extra = ""
    if len(polylines) > 1:
        extra = f"/// Note: the SVG has {len(polylines)} outlines; only the first was sampled.\n"
    return (
        "import CoreGraphics\n\n"
        f"/// Generated by svg_to_swiftui.py from {source}: {count} points evenly spaced along the outline,\n"
        "/// unit coordinates (0...1). Sample the other morph endpoint with the same count, and\n"
        "/// make both start at a corresponding point and run in the same direction.\n"
        f"{extra}"
        f"let {name}: [CGPoint] = [\n{body},\n]\n"
    )


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("svg", nargs="?", help="SVG file")
    parser.add_argument("--d", help="raw path data instead of a file")
    parser.add_argument("--name", help="Swift type name (shape mode) or constant name (sample mode)")
    parser.add_argument("--sample", type=int, metavar="N", help="emit N evenly spaced points instead of a Shape")
    args = parser.parse_args(argv)

    if not args.svg and not args.d:
        parser.error("pass an SVG file or --d \"path data\"")

    try:
        if args.d:
            outlines = [Outline(parse_path_data(args.d))]
            view_box = None
            warnings: list[str] = []
            source = "path data"
        else:
            outlines, view_box, warnings = load_svg(args.svg)
            source = args.svg.rsplit("/", 1)[-1]
        if not outlines:
            raise PathDataError("no supported elements (path, polygon, polyline, line, rect, circle, ellipse)")

        if args.sample:
            if args.sample < 3:
                raise PathDataError("--sample needs at least 3 points")
            output = emit_samples(outlines, args.sample, args.name or "outlinePoints", source)
        else:
            if view_box is None:
                view_box = bounds(outlines)
            output = emit_shape(outlines, view_box, args.name or "SVGShape", source)
    except (PathDataError, ET.ParseError, OSError) as error:
        print(f"svg_to_swiftui: {error}", file=sys.stderr)
        return 1

    for warning in warnings:
        print(f"svg_to_swiftui: warning: {warning}", file=sys.stderr)
    sys.stdout.write(output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
