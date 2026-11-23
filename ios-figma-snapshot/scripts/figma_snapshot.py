#!/usr/bin/env python3
"""
figma_snapshot.py - grab a whole Figma file ONCE and turn it into local files
that Claude can read for free for the rest of the session.

Why: on a Starter plan / View or Collab seat Figma allows only ~20 "Tier 1"
REST calls per month (GET file, GET file nodes, GET image) and ~20 MCP tool
calls per month. This script spends at most 3 Tier-1 calls:

  1. GET /v1/files/:key          -> full node tree, styles, components
  2. GET /v1/images/:key (PNG)   -> every screen rendered at @2x
  3. GET /v1/images/:key (SVG)   -> icons / vector assets      (skip: --no-icons)

plus 1 Tier-2 call (image fills: photos/illustrations) and 1 Tier-3 call
(/v1/me token check). Everything is cached in design/raw/, so re-running never
spends calls again unless you pass --force.

Output (default ./design):
  INDEX.md                 overview: screens, flows, fonts, palette, type, components
  spec/NN-screen.md        compact layout outline per screen (auto-layout, fonts, colors...)
  screens/NN-screen.png    rendered screens (the visual source of truth)
  DesignAssets.xcassets/   icons (SVG, vector-preserving) + images, ready for Xcode
  tokens.json              colors / typography / radii / spacing / shadows with counts
  raw/                     cached API responses
  .figma_calls.log         ledger of every API call made (so you know your budget)

Token: FIGMA_TOKEN env var, or a .env file (FIGMA_TOKEN=...) in the current
directory, or ~/.figma_token. Create it in Figma: Settings > Security >
Personal access tokens, scopes: file_content:read (+ current_user:read).

Usage:
  python3 scripts/figma_snapshot.py "https://www.figma.com/design/KEY/Name?node-id=0-1"
  python3 scripts/figma_snapshot.py URL --no-icons          # 2 Tier-1 calls
  python3 scripts/figma_snapshot.py --from-json file.json   # offline, 0 calls
Only Python 3.9+ stdlib and curl are needed (both ship with macOS + Xcode CLT).
"""

import argparse
import collections
import concurrent.futures
import datetime
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.parse

API = "https://api.figma.com"
OUT = "design"

SCREEN_TYPES = ("FRAME", "COMPONENT")
CONTAINER_TYPES = ("SECTION",)
VECTORISH = {
    "VECTOR", "BOOLEAN_OPERATION", "ELLIPSE", "RECTANGLE", "LINE", "STAR",
    "POLYGON", "REGULAR_POLYGON", "GROUP", "FRAME", "INSTANCE", "COMPONENT",
}
# Pages that never hold app screens (override with --pages).
SKIP_PAGES_RE = re.compile(r"^\W*(cover|thumbnail|archive|old|deprecated|playground)\b", re.I)
ICON_NAME_RE = re.compile(
    r"(icon|^ic[_/\- ]|glyph|logo|symbol|arrow|chevron|close|search|menu|plus|minus|"
    r"check|star|heart|bell|settings|gear|user|avatar-placeholder|badge-icon)",
    re.I,
)


# --------------------------------------------------------------------------- utils

def die(msg, code=1):
    print("\n[figma_snapshot] " + msg, file=sys.stderr)
    sys.exit(code)


def info(msg):
    print("[figma_snapshot] " + msg)


def now_iso():
    return datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0, tzinfo=None).isoformat() + "Z"


def slug(name, fallback="item"):
    s = name.strip().lower()
    s = re.sub(r"[^a-z0-9]+", "-", s)
    s = re.sub(r"-+", "-", s).strip("-")
    if not s:
        s = fallback
    if s[0].isdigit():
        s = "n" + s
    return s[:60]


def read_token():
    tok = os.environ.get("FIGMA_TOKEN", "").strip()
    if tok:
        return tok
    for path in (".env", os.path.expanduser("~/.figma_token")):
        if os.path.isfile(path):
            with open(path) as fh:
                for line in fh:
                    line = line.strip()
                    if not line or line.startswith("#"):
                        continue
                    if "=" in line:
                        k, v = line.split("=", 1)
                        if k.strip() == "FIGMA_TOKEN":
                            return v.strip().strip('"').strip("'")
                    elif path.endswith(".figma_token"):
                        return line
    return ""


def parse_url(url):
    m = re.search(r"figma\.com/(?:file|design|proto|board|make)/([A-Za-z0-9]+)(?:/branch/([A-Za-z0-9]+))?", url)
    if not m:
        die("Could not find a file key in the URL: " + url)
    key = m.group(2) or m.group(1)
    q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
    node = q.get("node-id", [None])[0]
    if node:
        node = node.replace("-", ":")
    return key, node


# --------------------------------------------------------------------------- http

class Api:
    def __init__(self, token, out_dir):
        self.token = token
        self.ledger = os.path.join(out_dir, ".figma_calls.log")

    def _log(self, tier, path, status):
        with open(self.ledger, "a") as fh:
            fh.write("%s  %s  %s  %s\n" % (now_iso(), tier, path, status))

    def get(self, path, params=None, tier="tier?"):
        url = API + path
        if params:
            url += "?" + urllib.parse.urlencode(params, safe=":,")
        tmp_body = tempfile.NamedTemporaryFile(delete=False)
        tmp_hdr = tempfile.NamedTemporaryFile(delete=False)
        tmp_body.close()
        tmp_hdr.close()
        # Token goes through stdin config so it never appears in `ps`.
        cfg = 'header = "X-Figma-Token: %s"\nurl = "%s"\n' % (self.token, url)
        cmd = ["curl", "-sS", "--compressed", "--max-time", "600", "-K", "-",
               "-D", tmp_hdr.name, "-o", tmp_body.name, "-w", "%{http_code}"]
        p = subprocess.run(cmd, input=cfg, text=True, capture_output=True)
        status = int((p.stdout or "0").strip() or 0)
        self._log(tier, path, status)
        headers = {}
        with open(tmp_hdr.name, errors="replace") as fh:
            for line in fh:
                if ":" in line:
                    k, v = line.split(":", 1)
                    headers[k.strip().lower()] = v.strip()
        with open(tmp_body.name, "rb") as fh:
            body = fh.read()
        os.unlink(tmp_hdr.name)
        os.unlink(tmp_body.name)
        if status == 0:
            die("Network error calling %s: %s" % (path, p.stderr.strip()))
        if status == 429:
            die(
                "RATE LIMITED (429) on %s.\n  Retry-After: %s seconds\n  Limit type: %s (low = View/Collab seat)\n"
                "  Plan tier of the file: %s\n  Upgrade link: %s\n"
                "Do NOT retry in a loop - every retry may count. Fall back to manual export "
                "(select frames in Figma > Export > PNG 2x) and run with --from-json if you have the JSON."
                % (path, headers.get("retry-after", "?"), headers.get("x-figma-rate-limit-type", "?"),
                   headers.get("x-figma-plan-tier", "?"), headers.get("x-figma-upgrade-link", "?"))
            )
        if status >= 400:
            die("HTTP %s on %s:\n%s" % (status, path, body[:800].decode("utf-8", "replace")))
        return json.loads(body.decode("utf-8"))


def download(url, dest):
    # Rendered images live on S3 - no token, no rate limit.
    p = subprocess.run(["curl", "-sS", "-L", "--max-time", "300", "-o", dest, url],
                       capture_output=True, text=True)
    ok = p.returncode == 0 and os.path.isfile(dest) and os.path.getsize(dest) > 0
    return dest, ok, p.stderr.strip()


def download_many(pairs):
    failed = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        for dest, ok, err in ex.map(lambda pr: download(pr[0], pr[1]), pairs):
            if not ok:
                failed.append((dest, err))
    for dest, err in failed:
        info("download failed: %s %s" % (dest, err))
    return failed


def sniff_ext(path):
    with open(path, "rb") as fh:
        head = fh.read(12)
    if head.startswith(b"\x89PNG"):
        return "png"
    if head[:3] == b"\xff\xd8\xff":
        return "jpg"
    if head[:4] == b"GIF8":
        return "gif"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "webp"
    return "png"


# --------------------------------------------------------------------------- figma helpers

def color_hex(c, extra_opacity=1.0):
    r, g, b = (int(round(c.get(k, 0) * 255)) for k in ("r", "g", "b"))
    a = c.get("a", 1.0) * extra_opacity
    h = "#%02X%02X%02X" % (r, g, b)
    if a < 0.999:
        h += " @%d%%" % int(round(a * 100))
    return h


def visible(node):
    return node.get("visible", True) is not False


def bbox(node):
    return node.get("absoluteBoundingBox") or node.get("absoluteRenderBounds") or {}


def size_str(node):
    b = bbox(node)
    if not b:
        return ""
    return "%gx%g" % (round(b.get("width", 0), 1), round(b.get("height", 0), 1))


def walk(node, fn, depth=0, parent=None):
    if fn(node, depth, parent) is False:
        return
    for ch in node.get("children", []) or []:
        walk(ch, fn, depth + 1, node)


class Ctx:
    def __init__(self, data):
        self.doc = data["document"]
        self.styles = data.get("styles", {}) or {}
        self.components = data.get("components", {}) or {}
        self.component_sets = data.get("componentSets", {}) or {}
        self.name = data.get("name", "Figma file")
        self.last_modified = data.get("lastModified", "")
        self.version = data.get("version", "")
        self.node_index = {}
        walk(self.doc, lambda n, d, p: self.node_index.__setitem__(n.get("id"), n))
        # token tallies
        self.colors = collections.OrderedDict()
        self.typography = collections.OrderedDict()
        self.radii = collections.Counter()
        self.spacing = collections.Counter()
        self.shadows = collections.Counter()
        self.fonts = collections.defaultdict(set)
        self.component_usage = collections.Counter()
        self.icon_assets = {}   # node id -> asset name
        self.image_assets = {}  # imageRef -> asset name
        self.screen_names = {}  # node id -> screen display name
        self.flows = []         # (from screen, trigger node, action, to)

    def style_name(self, node, kind):
        sid = (node.get("styles") or {}).get(kind)
        if sid and sid in self.styles:
            return self.styles[sid].get("name")
        return None

    def component_name(self, node):
        cid = node.get("componentId")
        comp = self.components.get(cid) if cid else None
        if not comp:
            return node.get("name", "")
        name = comp.get("name", node.get("name", ""))
        set_id = comp.get("componentSetId")
        if set_id and set_id in self.component_sets:
            set_name = self.component_sets[set_id].get("name", "")
            values = [part.split("=", 1)[-1].strip() for part in name.split(",")]
            return set_name + " [" + ", ".join(values) + "]"
        return name


# --------------------------------------------------------------------------- screen discovery

def find_screens(ctx, pages_filter=None, only_node=None):
    screens, others = [], []
    if only_node:
        root = ctx.node_index.get(only_node)
        if not root:
            die("node-id %s not found in file" % only_node)
        roots = [root]
    else:
        roots = [p for p in ctx.doc.get("children", []) if p.get("type") == "CANVAS"]
    for page in roots:
        if pages_filter and page.get("type") == "CANVAS" and page.get("name") not in pages_filter:
            continue
        if not pages_filter and page.get("type") == "CANVAS" and SKIP_PAGES_RE.match(page.get("name", "")):
            continue
        page_name = page.get("name", "")

        def visit(node, in_section=""):
            for ch in node.get("children", []) or []:
                if not visible(ch):
                    continue
                t = ch.get("type")
                if t in CONTAINER_TYPES:
                    visit(ch, (in_section + " / " if in_section else "") + ch.get("name", ""))
                elif t in SCREEN_TYPES:
                    b = bbox(ch)
                    w, h = b.get("width", 0), b.get("height", 0)
                    entry = {"node": ch, "page": page_name, "section": in_section, "w": w, "h": h,
                             "x": b.get("x", 0), "y": b.get("y", 0)}
                    if 300 <= w <= 1400 and h >= 480:
                        screens.append(entry)
                    else:
                        others.append(entry)
                elif t == "COMPONENT_SET":
                    others.append({"node": ch, "page": page_name, "section": in_section,
                                   "w": bbox(ch).get("width", 0), "h": bbox(ch).get("height", 0),
                                   "x": 0, "y": 0})

        if page.get("type") in SCREEN_TYPES and page is not None and only_node:
            b = bbox(page)
            screens.append({"node": page, "page": "", "section": "", "w": b.get("width", 0),
                            "h": b.get("height", 0), "x": b.get("x", 0), "y": b.get("y", 0)})
        else:
            visit(page)
    screens.sort(key=lambda e: (e["page"], e["section"], round(e["y"] / 200.0), e["x"]))
    used = collections.Counter()
    for i, s in enumerate(screens, 1):
        base = "%02d-%s" % (i, slug(s["node"].get("name", "screen"), "screen"))
        used[base] += 1
        s["file"] = base if used[base] == 1 else "%s-%d" % (base, used[base])
        ctx.screen_names[s["node"]["id"]] = s["node"].get("name", "")
    return screens, others


# --------------------------------------------------------------------------- asset discovery

def subtree_info(node):
    """Return (has_text, has_image_fill, node_count, colors) for a subtree."""
    has_text = has_img = False
    count = 0
    colors = set()
    stack = [node]
    while stack:
        n = stack.pop()
        if not visible(n):
            continue
        count += 1
        if n.get("type") == "TEXT":
            has_text = True
        for paint in (n.get("fills") or []) + (n.get("strokes") or []):
            if paint.get("visible", True) is False:
                continue
            if paint.get("type") == "IMAGE":
                has_img = True
            elif paint.get("type") == "SOLID":
                colors.add(color_hex(paint.get("color", {}), paint.get("opacity", 1.0)))
        stack.extend(n.get("children", []) or [])
    return has_text, has_img, count, colors


def is_icon_candidate(ctx, node):
    t = node.get("type")
    if t not in VECTORISH and t != "TEXT":
        return False
    b = bbox(node)
    w, h = b.get("width", 0), b.get("height", 0)
    if w <= 0 or h <= 0:
        return False
    has_text, has_img, count, _ = subtree_info(node)
    if has_text or has_img:
        return False
    if node.get("exportSettings"):
        return True
    name = node.get("name", "")
    if t in ("INSTANCE", "COMPONENT"):
        name = ctx.component_name(node) + " " + name
    if t in ("VECTOR", "BOOLEAN_OPERATION", "STAR", "POLYGON", "REGULAR_POLYGON") and w <= 64 and h <= 64:
        return True
    if t in ("INSTANCE", "COMPONENT", "FRAME", "GROUP") and w <= 64 and h <= 64:
        kinds = set()
        walk(node, lambda n, d, p: kinds.add(n.get("type")))
        vector_only = kinds <= (VECTORISH | {"VECTOR"})
        has_vector = bool(kinds & {"VECTOR", "BOOLEAN_OPERATION", "STAR", "POLYGON", "REGULAR_POLYGON", "ELLIPSE", "LINE"})
        if vector_only and has_vector and (ICON_NAME_RE.search(name) or w <= 40):
            return True
    if t in ("INSTANCE", "COMPONENT") and ICON_NAME_RE.search(name) and w <= 128 and h <= 128:
        return True
    return False


def collect_assets(ctx, screens, max_icons):
    icons = collections.OrderedDict()   # dedupe key -> (node id, name)
    used_names = collections.Counter()
    image_refs = collections.OrderedDict()

    def name_for(node):
        if node.get("type") in ("INSTANCE", "COMPONENT"):
            raw = ctx.component_name(node)
        else:
            raw = node.get("name", "icon")
        raw = re.sub(r"^(icons?|ic)[\s/_\-]+", "", raw.strip(), flags=re.I)
        base = slug(raw.replace("/", "-"), "icon")
        if not base.startswith("ic"):
            base = "ic-" + base
        used_names[base] += 1
        return base if used_names[base] == 1 else "%s-%d" % (base, used_names[base])

    for s in screens:
        def visit(node, depth, parent):
            if not visible(node):
                return False
            for paint in node.get("fills") or []:
                if paint.get("type") == "IMAGE" and paint.get("visible", True) is not False:
                    ref = paint.get("imageRef")
                    if ref and ref not in image_refs:
                        image_refs[ref] = node.get("name", "image")
            if depth > 0 and is_icon_candidate(ctx, node):
                key = node.get("componentId") or (node.get("name", "") + size_str(node))
                if key not in icons and len(icons) < max_icons:
                    icons[key] = (node["id"], name_for(node))
                if key in icons:
                    ctx.icon_assets[node["id"]] = icons[key][1]
                return False  # don't descend into an icon
            return True
        walk(s["node"], visit)

    img_used = collections.Counter()
    for ref, nm in image_refs.items():
        base = "img-" + slug(nm, "image")
        img_used[base] += 1
        ctx.image_assets[ref] = base if img_used[base] == 1 else "%s-%d" % (base, img_used[base])
    return [v for v in icons.values()], image_refs


# --------------------------------------------------------------------------- outline / tokens

def paint_desc(ctx, paint, kind_counter=None, usage="fill"):
    if paint.get("visible", True) is False:
        return None
    t = paint.get("type")
    op = paint.get("opacity", 1.0)
    if t == "SOLID":
        h = color_hex(paint.get("color", {}), op)
        if kind_counter is not None:
            entry = kind_counter.setdefault(h, {"count": 0, "fill": 0, "text": 0, "stroke": 0, "styleNames": []})
            entry["count"] += 1
            entry[usage] = entry.get(usage, 0) + 1
        return h
    if t and t.startswith("GRADIENT"):
        stops = paint.get("gradientStops") or []
        cols = " -> ".join(color_hex(s.get("color", {}), op) for s in stops)
        return "%s(%s)" % (t.replace("GRADIENT_", "").lower() + "-gradient", cols)
    if t == "IMAGE":
        ref = paint.get("imageRef")
        asset = ctx.image_assets.get(ref, ref)
        return "image(%s, %s)" % (asset, (paint.get("scaleMode") or "FILL").lower())
    return t.lower() if t else None


def effect_desc(e):
    if e.get("visible", True) is False:
        return None
    t = e.get("type")
    if t in ("DROP_SHADOW", "INNER_SHADOW"):
        off = e.get("offset", {})
        return "%s %s x%g y%g blur%g spread%g" % (
            "shadow" if t == "DROP_SHADOW" else "inner-shadow",
            color_hex(e.get("color", {})), off.get("x", 0), off.get("y", 0),
            e.get("radius", 0), e.get("spread", 0))
    if t == "LAYER_BLUR":
        return "layer-blur %g" % e.get("radius", 0)
    if t == "BACKGROUND_BLUR":
        return "background-blur %g (-> .ultraThinMaterial / glass?)" % e.get("radius", 0)
    return t.lower() if t else None


def text_desc(ctx, node):
    st = node.get("style", {}) or {}
    fam = st.get("fontFamily", "?")
    weight = st.get("fontWeight", "")
    style_post = st.get("fontPostScriptName") or ""
    size = st.get("fontSize", "")
    lh = st.get("lineHeightPx")
    lh_s = ("/%g" % round(lh, 1)) if lh else ""
    ls = st.get("letterSpacing", 0) or 0
    parts = ["%s %s %g%s" % (fam, weight, size if size != "" else 0, lh_s)]
    if ls:
        parts.append("tracking %g" % round(ls, 2))
    if st.get("italic"):
        parts.append("italic")
    if st.get("textCase") and st.get("textCase") != "ORIGINAL":
        parts.append(st["textCase"].lower())
    if st.get("textDecoration") and st.get("textDecoration") != "NONE":
        parts.append(st["textDecoration"].lower())
    if st.get("textAlignHorizontal") and st.get("textAlignHorizontal") != "LEFT":
        parts.append("align " + st["textAlignHorizontal"].lower())
    if node.get("characterStyleOverrides") and any(node.get("characterStyleOverrides")):
        parts.append("MIXED styles inside")
    sname = ctx.style_name(node, "text")
    if sname:
        parts.append('style "%s"' % sname)
    key = "%s | %s | %g | %s | %g" % (fam, weight, size if size != "" else 0,
                                     ("%g" % round(lh, 1)) if lh else "auto", round(ls, 2))
    entry = ctx.typography.setdefault(key, {"count": 0, "styleNames": [], "sample": "",
                                            "fontPostScriptName": style_post})
    entry["count"] += 1
    if sname and sname not in entry["styleNames"]:
        entry["styleNames"].append(sname)
    if not entry["sample"]:
        entry["sample"] = (node.get("characters") or "")[:40]
    if fam and fam != "?":
        ctx.fonts[fam].add(str(weight))
    return ", ".join(parts)


def layout_desc(ctx, node):
    lm = node.get("layoutMode")
    if lm not in ("HORIZONTAL", "VERTICAL"):
        return ""
    stack = "HStack" if lm == "HORIZONTAL" else "VStack"
    gap = node.get("itemSpacing", 0) or 0
    pads = [node.get(k, 0) or 0 for k in ("paddingTop", "paddingRight", "paddingBottom", "paddingLeft")]
    if gap:
        ctx.spacing[gap] += 1
    for p in pads:
        if p:
            ctx.spacing[p] += 1
    s = "%s gap %g" % (stack, gap)
    if any(pads):
        if len(set(pads)) == 1:
            s += " pad %g" % pads[0]
        else:
            s += " pad t%g r%g b%g l%g" % tuple(pads)
    main = node.get("primaryAxisAlignItems")
    cross = node.get("counterAxisAlignItems")
    if main and main != "MIN":
        s += " main:" + main.lower()
    if cross and cross != "MIN":
        s += " cross:" + cross.lower()
    if node.get("layoutWrap") == "WRAP":
        s += " wrap"
    return "[" + s + "]"


def sizing_desc(node, parent):
    if not parent or parent.get("layoutMode") not in ("HORIZONTAL", "VERTICAL"):
        return ""
    if node.get("layoutPositioning") == "ABSOLUTE":
        return " absolute"
    h = node.get("layoutSizingHorizontal")
    v = node.get("layoutSizingVertical")
    bits = []
    if h and h != "FIXED":
        bits.append("w:" + h.lower())
    if v and v != "FIXED":
        bits.append("h:" + v.lower())
    return (" " + " ".join(bits)) if bits else ""


def pos_desc(node, parent):
    if not parent or parent.get("layoutMode") in ("HORIZONTAL", "VERTICAL"):
        return ""
    b, pb = bbox(node), bbox(parent)
    if not b or not pb:
        return ""
    return " @(%g,%g)" % (round(b.get("x", 0) - pb.get("x", 0), 1), round(b.get("y", 0) - pb.get("y", 0), 1))


def node_flows(ctx, node, screen_name):
    dests = []
    if node.get("transitionNodeID"):
        dests.append(("NAVIGATE", node["transitionNodeID"]))
    for inter in node.get("interactions", []) or []:
        trig = (inter.get("trigger") or {}).get("type", "ON_CLICK")
        for act in inter.get("actions", []) or []:
            if not act:
                continue
            if act.get("type") == "BACK":
                dests.append(("BACK", None))
            elif act.get("type") == "URL":
                dests.append(("URL " + act.get("url", ""), None))
            elif act.get("destinationId"):
                dests.append(((act.get("navigation") or "NAVIGATE") + " " + trig.lower(), act["destinationId"]))
    out = []
    for kind, dest in dests:
        target = ""
        if dest:
            dn = ctx.node_index.get(dest)
            target = ctx.screen_names.get(dest) or (dn.get("name") if dn else dest)
        txt = "-> %s %s" % (kind.lower(), target)
        out.append(txt.strip())
        ctx.flows.append((screen_name, node.get("name", ""), kind, target))
    return out


TYPE_ABBR = {
    "FRAME": "Frame", "GROUP": "Group", "TEXT": "Text", "RECTANGLE": "Rect", "ELLIPSE": "Ellipse",
    "VECTOR": "Vector", "INSTANCE": "Instance", "COMPONENT": "Component", "LINE": "Line",
    "BOOLEAN_OPERATION": "Bool", "SECTION": "Section", "STAR": "Star", "POLYGON": "Polygon",
    "REGULAR_POLYGON": "Polygon",
}


def outline(ctx, screen, max_lines):
    lines = []
    root = screen["node"]
    screen_name = root.get("name", "")

    def visit(node, depth, parent):
        if not visible(node):
            return False
        if len(lines) >= max_lines:
            return False
        t = node.get("type", "")
        indent = "  " * depth
        label = TYPE_ABBR.get(t, t.title())
        name = node.get("name", "")
        bits = []
        if t == "INSTANCE":
            cname = ctx.component_name(node)
            ctx.component_usage[cname] += 1
            label = "Instance<%s>" % cname
        if t == "TEXT":
            txt = (node.get("characters") or "").replace("\n", "\\n")
            if len(txt) > 140:
                txt = txt[:137] + "..."
            head = '%s- Text "%s" %s' % (indent, txt, size_str(node))
            bits.append(text_desc(ctx, node))
            fills = [paint_desc(ctx, p, ctx.colors, "text") for p in node.get("fills") or []]
            fills = [f for f in fills if f]
            if fills:
                bits.append("color " + ", ".join(fills))
        else:
            head = "%s- %s \"%s\" %s" % (indent, label, name, size_str(node))
        head += sizing_desc(node, parent) + pos_desc(node, parent)
        if node["id"] in ctx.icon_assets and depth > 0:
            bits.append("ICON -> asset \"%s\"" % ctx.icon_assets[node["id"]])
            fills = set()
            walk(node, lambda n, d, p: fills.update(
                f for f in (paint_desc(ctx, x) for x in (n.get("fills") or []) + (n.get("strokes") or [])) if f))
            if fills:
                bits.append("colors " + ", ".join(sorted(fills)))
        else:
            ld = layout_desc(ctx, node)
            if ld:
                bits.append(ld)
            if t != "TEXT":
                fills = [paint_desc(ctx, p, ctx.colors, "fill") for p in node.get("fills") or []]
                fills = [f for f in fills if f]
                if fills:
                    fs = ctx.style_name(node, "fill")
                    bits.append("bg " + ", ".join(fills) + (' (style "%s")' % fs if fs else ""))
                    if fs:
                        for f in fills:
                            if f in ctx.colors and fs not in ctx.colors[f]["styleNames"]:
                                ctx.colors[f]["styleNames"].append(fs)
            strokes = [paint_desc(ctx, p, ctx.colors, "stroke") for p in node.get("strokes") or []]
            strokes = [s for s in strokes if s]
            if strokes and (node.get("strokeWeight") or 0) > 0:
                bits.append("border %g %s %s" % (node.get("strokeWeight", 1), ", ".join(strokes),
                                                 (node.get("strokeAlign") or "").lower()))
            cr = node.get("cornerRadius")
            rcr = node.get("rectangleCornerRadii")
            if rcr and len(set(rcr)) > 1:
                bits.append("radius tl%g tr%g br%g bl%g" % tuple(rcr))
                for r in rcr:
                    ctx.radii[r] += 1
            elif cr:
                bits.append("radius %g" % cr)
                ctx.radii[cr] += 1
            if node.get("clipsContent") and t == "FRAME" and depth > 0:
                bits.append("clips")
        effects = [effect_desc(e) for e in node.get("effects") or []]
        effects = [e for e in effects if e]
        for e in effects:
            if e.startswith("shadow") or e.startswith("inner"):
                ctx.shadows[e] += 1
        if effects:
            bits.append("; ".join(effects))
        op = node.get("opacity")
        if op is not None and op < 0.999:
            bits.append("opacity %d%%" % round(op * 100))
        flows = node_flows(ctx, node, screen_name)
        bits.extend(flows)
        lines.append(head + ("  | " + " | ".join(bits) if bits else ""))
        if node["id"] in ctx.icon_assets and depth > 0:
            return False
        if t == "TEXT":
            return False
        return True

    walk(root, visit)
    if len(lines) >= max_lines:
        lines.append("  ... (truncated at %d lines - look at the PNG for the rest)" % max_lines)
    return lines


# --------------------------------------------------------------------------- xcassets

def write_xcassets(out, icons_files, image_files):
    cat = os.path.join(out, "DesignAssets.xcassets")
    os.makedirs(cat, exist_ok=True)
    meta = {"info": {"author": "xcode", "version": 1}}
    with open(os.path.join(cat, "Contents.json"), "w") as fh:
        json.dump(meta, fh, indent=2)
    for name, path, is_vector in icons_files + image_files:
        if not os.path.isfile(path):
            continue
        d = os.path.join(cat, name + ".imageset")
        os.makedirs(d, exist_ok=True)
        fname = os.path.basename(path)
        target = os.path.join(d, fname)
        if os.path.abspath(path) != os.path.abspath(target):
            with open(path, "rb") as src, open(target, "wb") as dst:
                dst.write(src.read())
        contents = {"images": [{"filename": fname, "idiom": "universal"}], "info": meta["info"]}
        if is_vector:
            contents["properties"] = {"preserves-vector-representation": True}
        with open(os.path.join(d, "Contents.json"), "w") as fh:
            json.dump(contents, fh, indent=2)
    return cat


# --------------------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("url", nargs="?", help="Figma file URL")
    ap.add_argument("--out", default=OUT)
    ap.add_argument("--scale", type=float, default=2.0, help="PNG scale for screens (default 2)")
    ap.add_argument("--no-icons", action="store_true", help="skip SVG icon export (saves 1 Tier-1 call)")
    ap.add_argument("--no-images", action="store_true", help="skip image fills download (Tier 2 call)")
    ap.add_argument("--force", action="store_true", help="ignore cache and call the API again")
    ap.add_argument("--only-node", action="store_true", help="only capture the node-id from the URL")
    ap.add_argument("--pages", default="", help="comma-separated page names to include (default all)")
    ap.add_argument("--max-icons", type=int, default=120)
    ap.add_argument("--max-lines", type=int, default=450, help="max outline lines per screen")
    ap.add_argument("--from-json", help="offline: build specs from a saved GET file JSON (0 API calls)")
    args = ap.parse_args()

    out = args.out
    raw = os.path.join(out, "raw")
    for d in (out, raw, os.path.join(out, "spec"), os.path.join(out, "screens"),
              os.path.join(out, "icons"), os.path.join(out, "images")):
        os.makedirs(d, exist_ok=True)

    api = None
    key = node_id = None
    file_json_path = os.path.join(raw, "file.json")

    if args.from_json:
        with open(args.from_json) as fh:
            data = json.load(fh)
        info("offline mode: using %s (0 API calls)" % args.from_json)
    else:
        if not args.url:
            die("Pass a Figma URL (or --from-json).")
        key, node_id = parse_url(args.url)
        token = read_token()
        if not token:
            die("No FIGMA_TOKEN. Put FIGMA_TOKEN=... in .env (gitignored) or export it.")
        api = Api(token, out)
        if os.path.isfile(file_json_path) and not args.force:
            info("using cached %s (0 calls). Pass --force to refetch." % file_json_path)
            with open(file_json_path) as fh:
                data = json.load(fh)
        else:
            try:
                me = api.get("/v1/me", tier="tier3")
                info("token OK - signed in as %s" % (me.get("handle") or me.get("email") or "?"))
            except SystemExit:
                info("token check failed (needs current_user:read scope?) - continuing")
            info("Tier-1 call 1/3: GET file %s ..." % key)
            data = api.get("/v1/files/" + key, tier="tier1")
            with open(file_json_path, "w") as fh:
                json.dump(data, fh)

    ctx = Ctx(data)
    pages = [p.strip() for p in args.pages.split(",") if p.strip()] or None
    screens, others = find_screens(ctx, pages, node_id if args.only_node else None)
    if not screens:
        die("No screen-sized frames found. Pages: %s" % ", ".join(
            p.get("name", "") for p in ctx.doc.get("children", [])))
    info("found %d screens, %d other frames/components" % (len(screens), len(others)))
    icons, image_refs = collect_assets(ctx, screens, args.max_icons)
    info("found %d icon candidates, %d image fills" % (len(icons), len(image_refs)))

    scale = args.scale
    if len(screens) > 30 and scale > 1:
        scale = 1
        info("many screens -> rendering at @1x to avoid a render timeout")

    # ---- screens PNG (Tier 1, call 2)
    shots_map_path = os.path.join(raw, "images-screens.json")
    screen_files = []
    if api:
        if os.path.isfile(shots_map_path) and not args.force:
            with open(shots_map_path) as fh:
                shots = json.load(fh)
        else:
            ids = ",".join(s["node"]["id"] for s in screens)
            info("Tier-1 call 2/3: render %d screens as PNG @%gx ..." % (len(screens), scale))
            shots = api.get("/v1/images/" + key, {"ids": ids, "format": "png", "scale": scale}, tier="tier1")
            with open(shots_map_path, "w") as fh:
                json.dump(shots, fh)
        pairs = []
        for s in screens:
            u = (shots.get("images") or {}).get(s["node"]["id"])
            dest = os.path.join(out, "screens", s["file"] + ".png")
            if u and (args.force or not os.path.isfile(dest)):
                pairs.append((u, dest))
        download_many(pairs)
    for s in screens:
        screen_files.append(os.path.join("screens", s["file"] + ".png"))

    # ---- icons SVG (Tier 1, call 3)
    icon_files = []
    if api and icons and not args.no_icons:
        icons_map_path = os.path.join(raw, "images-icons.json")
        if os.path.isfile(icons_map_path) and not args.force:
            with open(icons_map_path) as fh:
                imap = json.load(fh)
        else:
            ids = ",".join(i[0] for i in icons)
            info("Tier-1 call 3/3: export %d icons as SVG ..." % len(icons))
            imap = api.get("/v1/images/" + key, {"ids": ids, "format": "svg",
                                                  "svg_outline_text": "true",
                                                  "svg_include_id": "false",
                                                  "svg_simplify_stroke": "true"}, tier="tier1")
            with open(icons_map_path, "w") as fh:
                json.dump(imap, fh)
        pairs = []
        for nid, name in icons:
            u = (imap.get("images") or {}).get(nid)
            dest = os.path.join(out, "icons", name + ".svg")
            if u:
                if args.force or not os.path.isfile(dest):
                    pairs.append((u, dest))
                icon_files.append((name, dest, True))
        download_many(pairs)

    # ---- image fills (Tier 2)
    image_files = []
    if api and image_refs and not args.no_images:
        fills_path = os.path.join(raw, "image-fills.json")
        if os.path.isfile(fills_path) and not args.force:
            with open(fills_path) as fh:
                fills = json.load(fh)
        else:
            info("Tier-2 call: image fills ...")
            fills = api.get("/v1/files/%s/images" % key, tier="tier2")
            with open(fills_path, "w") as fh:
                json.dump(fills, fh)
        urls = (fills.get("meta") or {}).get("images") or {}
        pairs = []
        tmp_paths = []
        for ref in image_refs:
            u = urls.get(ref)
            if not u:
                continue
            name = ctx.image_assets[ref]
            existing = [f for f in os.listdir(os.path.join(out, "images")) if f.startswith(name + ".")]
            if existing and not args.force:
                image_files.append((name, os.path.join(out, "images", existing[0]), False))
                continue
            tmp = os.path.join(out, "images", name + ".download")
            pairs.append((u, tmp))
            tmp_paths.append((name, tmp))
        download_many(pairs)
        for name, tmp in tmp_paths:
            if os.path.isfile(tmp):
                final = os.path.join(out, "images", "%s.%s" % (name, sniff_ext(tmp)))
                os.replace(tmp, final)
                image_files.append((name, final, False))

    if icon_files or image_files:
        write_xcassets(out, icon_files, image_files)

    # ---- specs
    spec_files = []
    for s in screens:
        lines = outline(ctx, s, args.max_lines)
        fn = os.path.join("spec", s["file"] + ".md")
        spec_files.append(fn)
        with open(os.path.join(out, fn), "w") as fh:
            fh.write("# %s\n\n" % s["node"].get("name", ""))
            fh.write("Page: %s%s  \nFrame: %s (%gx%g)  \nRender: ../screens/%s.png\n\n" % (
                s["page"], (" / " + s["section"]) if s["section"] else "", s["node"]["id"],
                s["w"], s["h"], s["file"]))
            fh.write("Legend: sizes WxH in pt; [VStack/HStack gap pad] = auto-layout; w:fill/hug = sizing; "
                     "@(x,y) = absolute offset in parent; colors are hex @opacity.\n\n")
            fh.write("\n".join(lines) + "\n")

    # ---- tokens
    tokens = {
        "file": ctx.name, "lastModified": ctx.last_modified, "version": ctx.version,
        "colors": sorted(([k, v] for k, v in ctx.colors.items()), key=lambda kv: -kv[1]["count"]),
        "typography": sorted(([k, v] for k, v in ctx.typography.items()), key=lambda kv: -kv[1]["count"]),
        "radii": ctx.radii.most_common(),
        "spacing": ctx.spacing.most_common(),
        "shadows": ctx.shadows.most_common(),
        "fonts": {k: sorted(v) for k, v in ctx.fonts.items()},
        "namedStyles": {sid: {"name": s.get("name"), "type": s.get("styleType")} for sid, s in ctx.styles.items()},
        "components": ctx.component_usage.most_common(),
    }
    with open(os.path.join(out, "tokens.json"), "w") as fh:
        json.dump(tokens, fh, indent=1)

    # ---- index
    L = []
    L.append("# Design snapshot - %s\n" % ctx.name)
    L.append("Captured %s. Figma lastModified %s, version %s.  " % (now_iso(), ctx.last_modified, ctx.version))
    if args.url:
        L.append("Source: %s  " % args.url)
    L.append("**Source of truth = the PNGs in screens/. Specs give exact numbers. Do not call the Figma API/MCP again unless asked.**\n")
    L.append("## Screens (%d)\n" % len(screens))
    L.append("| # | Screen | Page / section | Size | Render | Spec |")
    L.append("|---|---|---|---|---|---|")
    for i, s in enumerate(screens, 1):
        png = "screens/%s.png" % s["file"]
        if not os.path.isfile(os.path.join(out, png)):
            png += " (MISSING - export manually)"
        L.append("| %d | %s | %s | %gx%g | %s | spec/%s.md |" % (
            i, s["node"].get("name", ""), s["page"] + ((" / " + s["section"]) if s["section"] else ""),
            s["w"], s["h"], png, s["file"]))
    if ctx.flows:
        L.append("\n## Prototype links (navigation graph)\n")
        seen = set()
        for frm, trig, kind, to in ctx.flows:
            k = (frm, trig, kind, to)
            if k in seen:
                continue
            seen.add(k)
            L.append("- %s: \"%s\" -> %s %s" % (frm, trig, kind.lower(), to))
    L.append("\n## Fonts\n")
    for fam, weights in sorted(ctx.fonts.items()):
        sys_font = fam.lower().startswith("sf pro") or fam.lower() in ("sf compact", "new york", ".sf ui")
        L.append("- %s: weights %s%s" % (fam, ", ".join(sorted(weights)),
                                          "" if sys_font else "  <- NOT a system font: bundle the .ttf/.otf (or confirm SF Pro is OK)"))
    L.append("\n## Colors (top 24 by use)\n")
    for hexv, v in tokens["colors"][:24]:
        names = (" - style: " + ", ".join(v["styleNames"])) if v["styleNames"] else ""
        L.append("- `%s` x%d (fill %d, text %d, stroke %d)%s" % (hexv, v["count"], v.get("fill", 0),
                                                                 v.get("text", 0), v.get("stroke", 0), names))
    L.append("\n## Typography (top 16)  family | weight | size | lineHeight | tracking\n")
    for k, v in tokens["typography"][:16]:
        names = (" - style: " + ", ".join(v["styleNames"])) if v["styleNames"] else ""
        L.append("- `%s` x%d e.g. \"%s\"%s" % (k, v["count"], v["sample"], names))
    L.append("\n## Radii: %s" % ", ".join("%g(x%d)" % (r, c) for r, c in tokens["radii"][:10]))
    L.append("## Spacing: %s" % ", ".join("%g(x%d)" % (r, c) for r, c in tokens["spacing"][:14]))
    if tokens["shadows"]:
        L.append("## Shadows:\n" + "\n".join("- %s x%d" % (s, c) for s, c in tokens["shadows"][:8]))
    if ctx.component_usage:
        L.append("\n## Components used in screens (build these as reusable SwiftUI views)\n")
        for name, c in ctx.component_usage.most_common(40):
            L.append("- %s x%d" % (name, c))
    L.append("\n## Assets\n")
    L.append("- Icons (SVG): %d -> DesignAssets.xcassets (copy the imagesets you need into the app's Assets.xcassets)" % len(icon_files))
    L.append("- Images: %d -> DesignAssets.xcassets" % len(image_files))
    if args.no_icons and icons:
        L.append("- %d icon candidates NOT exported (--no-icons). Use SF Symbols that match, or export manually." % len(icons))
    if others:
        L.append("\n## Other frames / component sheets (not rendered)\n")
        for o in others[:60]:
            L.append("- %s (%s, %gx%g)" % (o["node"].get("name", ""), o["page"], o["w"], o["h"]))
    if os.path.isfile(os.path.join(out, ".figma_calls.log")):
        with open(os.path.join(out, ".figma_calls.log")) as fh:
            calls = fh.read().strip().splitlines()
        t1 = sum(1 for c in calls if "tier1" in c)
        L.append("\n## API budget\n\nCalls logged so far: %d total, %d Tier-1 (View/Collab/Starter limit ~20 Tier-1 per month)." % (len(calls), t1))
    with open(os.path.join(out, "INDEX.md"), "w") as fh:
        fh.write("\n".join(L) + "\n")

    info("done -> %s/INDEX.md (%d screens, %d icons, %d images)" % (out, len(screens), len(icon_files), len(image_files)))


if __name__ == "__main__":
    main()
