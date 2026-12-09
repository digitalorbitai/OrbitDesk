#!/usr/bin/env python3
"""Digital Orbit logo directions -> SVG files (+ proof sheet).

usage: build_logo.py <outdir>

Wordmark is Inter SemiBold (SIL Open Font Licence 1.1) converted to outlines, so the SVGs need no font.
Everything is generated from the numbers below; tune them and re-run.
"""
import html
import math
import os
import sys

from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

OUT = sys.argv[1]
FONT_DIR = "/Users/dhirajsurve/Library/Java/JavaVirtualMachines/jbr-17.0.9/Contents/Home/lib/fonts/"

NAVY = "#080F20"; NAVY2 = "#0E1A32"; BLUE = "#367EE9"; VIOLET = "#7159E8"
ICE = "#DCE9FF"; WHITE = "#FFFFFF"; INK = "#0B1530"; MUTED_D = "#B8CEEF"; MUTED_L = "#4A5B7A"

MODES = {
    "dark":  dict(c1=BLUE,  c2=VIOLET, hi=ICE,   text=WHITE, sub=MUTED_D, grad=True),
    "light": dict(c1=BLUE,  c2=VIOLET, hi=INK,   text=INK,   sub=MUTED_L, grad=True),
    "white": dict(c1=WHITE, c2=WHITE,  hi=WHITE, text=WHITE, sub=WHITE,   grad=False),
    "navy":  dict(c1=INK,   c2=INK,    hi=INK,   text=INK,   sub=INK,     grad=False),
}

# ---- lockup proportions (units are relative to a mark that is 100 tall) ----
TRACK = 0.20          # wordmark letter-spacing in em (the website uses .22)
CAP_H = 0.34          # wordmark cap height as a fraction of mark height (horizontal lockup)
GAP_H = 0.34          # space between mark and wordmark (horizontal), fraction of mark height
STACK_CAP = 30.0      # wordmark cap height in the stacked lockup
STACK_MARK_W = 0.40   # mark width as a fraction of wordmark width (stacked)
STACK_GAP = 1.25      # space between mark and wordmark (stacked), in cap heights
PAD = 6.0             # transparent padding inside each file


def n(v):
    s = f"{v:.2f}".rstrip("0").rstrip(".")
    return "0" if s in ("", "-0") else s


# ------------------------------------------------------------------ type
class Face:
    def __init__(self, filename):
        self.font = TTFont(FONT_DIR + filename)
        self.gs = self.font.getGlyphSet()
        self.cmap = self.font.getBestCmap()
        self.upm = self.font["head"].unitsPerEm
        self.cap = self.font["OS/2"].sCapHeight
        self.hmtx = self.font["hmtx"]
        gpos = self.font["GPOS"].table
        idx = set()
        for fr in gpos.FeatureList.FeatureRecord:
            if fr.FeatureTag == "kern":
                idx.update(fr.Feature.LookupListIndex)
        self.kern_lookups = [gpos.LookupList.Lookup[i] for i in sorted(idx)]

    def kern(self, left, right):
        total = 0
        for lk in self.kern_lookups:
            for st in lk.SubTable:
                if hasattr(st, "ExtSubTable"):
                    st = st.ExtSubTable
                fmt = getattr(st, "Format", None)
                if fmt == 1:
                    cov = st.Coverage.glyphs
                    if left in cov:
                        ps = st.PairSet[cov.index(left)]
                        hit = None
                        for pvr in ps.PairValueRecord:
                            if pvr.SecondGlyph == right:
                                v = pvr.Value1
                                hit = (getattr(v, "XAdvance", 0) or 0) if v else 0
                                break
                        if hit is not None:
                            total += hit
                            break
                elif fmt == 2:
                    if left in st.Coverage.glyphs:
                        c1 = st.ClassDef1.classDefs.get(left, 0)
                        c2 = st.ClassDef2.classDefs.get(right, 0)
                        v = st.Class1Record[c1].Class2Record[c2].Value1
                        total += (getattr(v, "XAdvance", 0) or 0) if v else 0
                        break
        return total


def layout_text(face, text, cap_px, tracking_em):
    """Outline `text` with the baseline at y=0 and x starting at 0. Returns path + ink bounds."""
    scale = cap_px / face.cap
    x = 0.0
    parts = []
    prev = None
    for ch in text:
        g = face.cmap[ord(ch)]
        if prev is not None:
            x += face.kern(prev, g) + tracking_em * face.upm
        parts.append((g, x))
        x += face.hmtx[g][0]
        prev = g
    d = []
    x0 = y0 = 1e9
    x1 = y1 = -1e9
    for g, gx in parts:
        pen = SVGPathPen(face.gs, ntos=n)
        face.gs[g].draw(TransformPen(pen, (scale, 0, 0, -scale, gx * scale, 0)))
        cmd = pen.getCommands()
        if cmd:
            d.append(cmd)
        bp = BoundsPen(face.gs)
        face.gs[g].draw(bp)
        if bp.bounds:
            bx0, by0, bx1, by1 = bp.bounds
            x0 = min(x0, (gx + bx0) * scale); x1 = max(x1, (gx + bx1) * scale)
            y0 = min(y0, -by1 * scale);       y1 = max(y1, -by0 * scale)
    return dict(d="".join(d), x0=x0, x1=x1, y0=y0, y1=y1)


# --------------------------------------------------------------- geometry
def rot_pt(x, y, deg):
    a = math.radians(deg)
    return (x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a))


def ell_pt(rx, ry, tdeg, rot):
    t = math.radians(tdeg)
    return rot_pt(rx * math.cos(t), ry * math.sin(t), rot)


def ellipse_bbox(rx, ry, deg, pad=0.0):
    a = math.radians(deg)
    hw = math.hypot(rx * math.cos(a), ry * math.sin(a)) + pad
    hh = math.hypot(rx * math.sin(a), ry * math.cos(a)) + pad
    return (-hw, -hh, hw, hh)


def union(*bs):
    return (min(b[0] for b in bs), min(b[1] for b in bs), max(b[2] for b in bs), max(b[3] for b in bs))


def sparkle(cx, cy, R, k=0.22):
    """Four-point star with concave sides. k = how far the sides pinch toward the centre."""
    k *= R
    return (f"M{n(cx)} {n(cy - R)}Q{n(cx + k)} {n(cy - k)} {n(cx + R)} {n(cy)}"
            f"Q{n(cx + k)} {n(cy + k)} {n(cx)} {n(cy + R)}"
            f"Q{n(cx - k)} {n(cy + k)} {n(cx - R)} {n(cy)}"
            f"Q{n(cx - k)} {n(cy - k)} {n(cx)} {n(cy - R)}Z")


# ------------------------------------------------------------------ marks
def mark_a(mode, uid):
    """Twin Orbit: the current two-ring mark, refined (heavier line, curved spark, one satellite)."""
    p = MODES[mode]
    rx, ry, deg, sw = 46.0, 19.5, 24.0, 5.0
    R = 17.0
    mid = f"ma-{uid}"
    cut = sparkle(0, 0, R + 4.6, 0.26)
    defs = (f'<mask id="{mid}" maskUnits="userSpaceOnUse" x="-60" y="-40" width="120" height="80">'
            f'<rect x="-60" y="-40" width="120" height="80" fill="#fff"/><path d="{cut}" fill="#000"/></mask>')
    rings = (f'<g mask="url(#{mid})" fill="none" stroke-width="{n(sw)}">'
             f'<ellipse rx="{n(rx)}" ry="{n(ry)}" transform="rotate({n(-deg)})" stroke="{p["c1"]}"/>'
             f'<ellipse rx="{n(rx)}" ry="{n(ry)}" transform="rotate({n(deg)})" stroke="{p["c2"]}"/></g>')
    dx, dy = ell_pt(rx, ry, -50, -deg)
    dr = 4.6
    star = f'<path d="{sparkle(0, 0, R, 0.2)}" fill="{p["hi"]}"/>'
    dot = f'<circle cx="{n(dx)}" cy="{n(dy)}" r="{n(dr)}" fill="{p["hi"]}"/>'
    bbox = union(ellipse_bbox(rx, ry, deg, sw / 2), (dx - dr, dy - dr, dx + dr, dy + dr))
    return dict(defs=defs, body=rings + star + dot, bbox=bbox)


def mark_b(mode, uid):
    """Orbit D: a bold D with an orbit ring woven through it (behind above, in front below)."""
    p = MODES[mode]
    rx, ry, deg, sw, gap = 56.0, 12.0, 17.0, 4.6, 3.0
    outer = "M-37 -38H-1A38 38 0 0 1 -1 38H-37Z"
    inner = "M-15 -20H-1A20 20 0 0 1 -1 20H-15Z"
    gid, mid = f"gb-{uid}", f"mb-{uid}"
    fill = f"url(#{gid})" if p["grad"] else p["c1"]
    defs = ""
    if p["grad"]:
        defs += (f'<linearGradient id="{gid}" gradientUnits="userSpaceOnUse" x1="-37" y1="-38" x2="37" y2="38">'
                 f'<stop offset="0" stop-color="{p["c1"]}"/><stop offset="1" stop-color="{p["c2"]}"/></linearGradient>')
    front = f"M{n(-rx)} 0A{n(rx)} {n(ry)} 0 0 0 {n(rx)} 0"
    back = f"M{n(-rx)} 0A{n(rx)} {n(ry)} 0 0 1 {n(rx)} 0"
    defs += (f'<mask id="{mid}" maskUnits="userSpaceOnUse" x="-70" y="-50" width="140" height="100">'
             f'<rect x="-70" y="-50" width="140" height="100" fill="#fff"/>'
             f'<g transform="rotate({n(-deg)})"><path d="{front}" fill="none" stroke="#000" '
             f'stroke-width="{n(sw + 2 * gap)}"/></g></mask>')
    ring = lambda d: (f'<g transform="rotate({n(-deg)})"><path d="{d}" fill="none" stroke="{p["hi"]}" '
                      f'stroke-width="{n(sw)}" stroke-linecap="round"/></g>')
    body = (ring(back)
            + f'<path d="{outer}{inner}" fill="{fill}" fill-rule="evenodd" mask="url(#{mid})"/>'
            + ring(front))
    bbox = union((-37, -38, 37, 38), ellipse_bbox(rx, ry, deg, sw / 2))
    return dict(defs=defs, body=body, bbox=bbox)


def mark_c(mode, uid):
    """Open Ring: one orbit ring that opens for a spark."""
    p = MODES[mode]
    rx, ry, deg, sw = 50.0, 28.0, 28.0, 10.0
    tg, half, R = -20.0, 34.0, 21.0
    gid = f"gc-{uid}"
    s_t, e_t = tg + half, tg - half
    S = (rx * math.cos(math.radians(s_t)), ry * math.sin(math.radians(s_t)))
    E = (rx * math.cos(math.radians(e_t)), ry * math.sin(math.radians(e_t)))
    d = f"M{n(S[0])} {n(S[1])}A{n(rx)} {n(ry)} 0 1 1 {n(E[0])} {n(E[1])}"
    stroke = f"url(#{gid})" if p["grad"] else p["c1"]
    defs = ""
    if p["grad"]:
        defs = (f'<linearGradient id="{gid}" gradientUnits="userSpaceOnUse" x1="-50" y1="30" x2="50" y2="-30">'
                f'<stop offset="0" stop-color="{p["c1"]}"/><stop offset="1" stop-color="{p["c2"]}"/></linearGradient>')
    cx, cy = ell_pt(rx, ry, tg, -deg)
    body = (f'<g transform="rotate({n(-deg)})"><path d="{d}" fill="none" stroke="{stroke}" '
            f'stroke-width="{n(sw)}" stroke-linecap="round"/></g>'
            f'<path d="{sparkle(cx, cy, R, 0.2)}" fill="{p["hi"]}"/>')
    bbox = union(ellipse_bbox(rx, ry, deg, sw / 2), (cx - R, cy - R, cx + R, cy + R))
    return dict(defs=defs, body=body, bbox=bbox)


CONCEPTS = [
    ("a", "Twin Orbit", mark_a),
    ("b", "Orbit D", mark_b),
    ("c", "Open Ring", mark_c),
]

SEMI = Face("Inter-SemiBold.otf")
REG = Face("Inter-Regular.otf")


# ---------------------------------------------------------------- lockups
def svg_wrap(w, h, defs, body, title, pad=PAD):
    vb = f"{n(-pad)} {n(-pad)} {n(w + 2 * pad)} {n(h + 2 * pad)}"
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}" width="{n(w + 2 * pad)}" '
            f'height="{n(h + 2 * pad)}" role="img"><title>{html.escape(title)}</title>'
            f"<defs>{defs}</defs>{body}</svg>\n")


def mark_only(mk, name, mode):
    m = mk(mode, f"{name}-m-{mode}")
    x0, y0, x1, y1 = m["bbox"]
    s = 100.0 / (y1 - y0)
    body = f'<g transform="translate({n(-x0 * s)} {n(-y0 * s)}) scale({n(s)})">{m["body"]}</g>'
    return svg_wrap((x1 - x0) * s, 100.0, m["defs"], body, "Digital Orbit mark")


def horizontal(mk, name, mode):
    m = mk(mode, f"{name}-h-{mode}")
    x0, y0, x1, y1 = m["bbox"]
    s = 100.0 / (y1 - y0)
    cap = 100.0 * CAP_H
    t = layout_text(SEMI, "DIGITAL ORBIT", cap, TRACK)
    mark_w = (x1 - x0) * s
    gap = 100.0 * GAP_H
    tx = mark_w + gap - t["x0"]
    base = 50.0 + cap / 2
    total_w = mark_w + gap + (t["x1"] - t["x0"])
    body = (f'<g transform="translate({n(-x0 * s)} {n(-y0 * s)}) scale({n(s)})">{m["body"]}</g>'
            f'<path transform="translate({n(tx)} {n(base)})" d="{t["d"]}" fill="{MODES[mode]["text"]}"/>')
    return svg_wrap(total_w, 100.0, m["defs"], body, "Digital Orbit")


def stacked(mk, name, mode):
    m = mk(mode, f"{name}-s-{mode}")
    x0, y0, x1, y1 = m["bbox"]
    t = layout_text(SEMI, "DIGITAL ORBIT", STACK_CAP, TRACK)
    tw = t["x1"] - t["x0"]
    mw = tw * STACK_MARK_W
    s = mw / (x1 - x0)
    mh = (y1 - y0) * s
    gap = STACK_CAP * STACK_GAP
    body = (f'<g transform="translate({n(tw / 2 - mw / 2 - x0 * s)} {n(-y0 * s)}) scale({n(s)})">{m["body"]}</g>'
            f'<path transform="translate({n(-t["x0"])} {n(mh + gap + STACK_CAP)})" d="{t["d"]}" '
            f'fill="{MODES[mode]["text"]}"/>')
    return svg_wrap(tw, mh + gap + STACK_CAP, m["defs"], body, "Digital Orbit")


def app_icon(mk, name):
    """Rounded-square tile with the dark-background mark: favicon / app / avatar."""
    m = mk("dark", f"{name}-i")
    x0, y0, x1, y1 = m["bbox"]
    size = 512.0
    s = (size * 0.62) / max(x1 - x0, y1 - y0)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    body = (f'<rect width="{n(size)}" height="{n(size)}" rx="{n(size * 0.225)}" fill="url(#bg-{name})"/>'
            f'<g transform="translate({n(size / 2 - cx * s)} {n(size / 2 - cy * s)}) scale({n(s)})">{m["body"]}</g>')
    defs = (f'<linearGradient id="bg-{name}" x1="0" y1="0" x2="1" y2="1">'
            f'<stop offset="0" stop-color="{NAVY2}"/><stop offset="1" stop-color="{NAVY}"/></linearGradient>' + m["defs"])
    return svg_wrap(size, size, defs, body, "Digital Orbit app icon", pad=0)


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def main():
    svg_dir = os.path.join(OUT, "svg")
    for key, label, mk in CONCEPTS:
        for mode in ("dark", "light"):
            write(os.path.join(svg_dir, f"{key}-mark-{mode}.svg"), mark_only(mk, key, mode))
            write(os.path.join(svg_dir, f"{key}-horizontal-{mode}.svg"), horizontal(mk, key, mode))
            write(os.path.join(svg_dir, f"{key}-stacked-{mode}.svg"), stacked(mk, key, mode))
        for mode in ("white", "navy"):
            write(os.path.join(svg_dir, f"{key}-horizontal-{mode}.svg"), horizontal(mk, key, mode))
            write(os.path.join(svg_dir, f"{key}-mark-{mode}.svg"), mark_only(mk, key, mode))
        write(os.path.join(svg_dir, f"{key}-icon.svg"), app_icon(mk, key))
    print("wrote SVGs to", svg_dir, "->", len(os.listdir(svg_dir)), "files")


if __name__ == "__main__":
    main()
