#!/usr/bin/env python3
"""Generate publication-grade English vector PDF figures for manuscript_en.tex.

Pure Python standard library (zero external dependencies).
Reads authoritative paper data directly (no re-estimation) and writes vector PDFs
to code/paper_source/figuras_en/.
"""
import csv
import json
import math
import os

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
TESIS_DIR = os.path.dirname(REPO_DIR)
OUT_DIR = os.path.join(REPO_DIR, "code", "paper_source", "figuras_en")
os.makedirs(OUT_DIR, exist_ok=True)


def fnum(v):
    return float(str(v).replace(",", "."))


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


def pdf_escape(s):
    """Encode string into WinAnsi bytes for Helvetica Type1 PDF fonts."""
    repl = {
        "\u2212": "-",
        "\u2013": "\x96",
        "\u2014": "\x97",
        "\u2032": "'",
        "\u2019": "'",
        "\u00b7": "\xb7",
    }
    out = []
    for ch in s:
        ch = repl.get(ch, ch)
        b = ch.encode("cp1252", errors="replace")
        for byte in b:
            if byte in (40, 41, 92):  # ( ) \
                out.append("\\" + chr(byte))
            elif 32 <= byte <= 126:
                out.append(chr(byte))
            else:
                out.append(f"\\{byte:03o}")
    return "".join(out)


def approx_width(s, size, bold=False):
    """Approximate Helvetica string width in pt for centering/right-align."""
    narrow = set("ilI1.,;:!| '()")
    wide = set("mwMW@%")
    w = 0.0
    for ch in s:
        if ch in narrow:
            w += 0.28
        elif ch in wide:
            w += 0.78
        elif ch.isupper():
            w += 0.65
        else:
            w += 0.52
    return w * size * (1.05 if bold else 1.0)


class VectorPDF:
    """Minimal self-contained PDF 1.4 vector graphics writer."""

    def __init__(self, width, height):
        self.w = float(width)
        self.h = float(height)
        self.cmds = []
        # White background
        self.rect(0, 0, self.w, self.h, fill="#FFFFFF")

    def save_state(self):
        self.cmds.append("q")

    def restore_state(self):
        self.cmds.append("Q")

    def set_alpha(self, alpha_key):
        # /GA10=0.10, /GA15=0.15, /GA35=0.35, /GA75=0.75, /GA92=0.92, /GA100=1.0
        self.cmds.append(f"/{alpha_key} gs")

    def set_dash(self, pattern=None):
        if not pattern:
            self.cmds.append("[] 0 d")
        else:
            p = " ".join(f"{x:.2f}" for x in pattern)
            self.cmds.append(f"[{p}] 0 d")

    def line(self, x1, y1, x2, y2, color="#333333", lw=0.8, dash=None, alpha=None):
        r, g, b = hex_rgb(color)
        self.save_state()
        if alpha:
            self.set_alpha(alpha)
        if dash:
            self.set_dash(dash)
        self.cmds.append(f"{r:.3f} {g:.3f} {b:.3f} RG {lw:.2f} w {x1:.2f} {y1:.2f} m {x2:.2f} {y2:.2f} l S")
        self.restore_state()

    def polyline(self, pts, color="#1F4E79", lw=1.2, dash=None, alpha=None):
        if len(pts) < 2:
            return
        r, g, b = hex_rgb(color)
        self.save_state()
        if alpha:
            self.set_alpha(alpha)
        if dash:
            self.set_dash(dash)
        parts = [f"{r:.3f} {g:.3f} {b:.3f} RG {lw:.2f} w 1 J 1 j"]
        parts.append(f"{pts[0][0]:.2f} {pts[0][1]:.2f} m")
        for x, y in pts[1:]:
            parts.append(f"{x:.2f} {y:.2f} l")
        parts.append("S")
        self.cmds.append(" ".join(parts))
        self.restore_state()

    def polygon(self, pts, fill="#E6E6E6", stroke=None, lw=0.6, alpha=None):
        if len(pts) < 3:
            return
        self.save_state()
        if alpha:
            self.set_alpha(alpha)
        parts = []
        if fill:
            r, g, b = hex_rgb(fill)
            parts.append(f"{r:.3f} {g:.3f} {b:.3f} rg")
        if stroke:
            r, g, b = hex_rgb(stroke)
            parts.append(f"{r:.3f} {g:.3f} {b:.3f} RG {lw:.2f} w")
        parts.append(f"{pts[0][0]:.2f} {pts[0][1]:.2f} m")
        for x, y in pts[1:]:
            parts.append(f"{x:.2f} {y:.2f} l")
        parts.append("h " + ("B" if (fill and stroke) else ("f" if fill else "S")))
        self.cmds.append(" ".join(parts))
        self.restore_state()

    def rect(self, x, y, w, h, fill=None, stroke=None, lw=0.6, alpha=None):
        self.save_state()
        if alpha:
            self.set_alpha(alpha)
        parts = []
        if fill:
            r, g, b = hex_rgb(fill)
            parts.append(f"{r:.3f} {g:.3f} {b:.3f} rg")
        if stroke:
            r, g, b = hex_rgb(stroke)
            parts.append(f"{r:.3f} {g:.3f} {b:.3f} RG {lw:.2f} w")
        op = "B" if (fill and stroke) else ("f" if fill else "S")
        parts.append(f"{x:.2f} {y:.2f} {w:.2f} {h:.2f} re {op}")
        self.cmds.append(" ".join(parts))
        self.restore_state()

    def circle(self, cx, cy, rad, fill="#1F4E79", stroke=None, lw=0.8, alpha=None):
        k = 0.55228475 * rad
        self.save_state()
        if alpha:
            self.set_alpha(alpha)
        parts = []
        if fill:
            r, g, b = hex_rgb(fill)
            parts.append(f"{r:.3f} {g:.3f} {b:.3f} rg")
        if stroke:
            r, g, b = hex_rgb(stroke)
            parts.append(f"{r:.3f} {g:.3f} {b:.3f} RG {lw:.2f} w")
        op = "B" if (fill and stroke) else ("f" if fill else "S")
        parts.append(
            f"{cx + rad:.2f} {cy:.2f} m "
            f"{cx + rad:.2f} {cy + k:.2f} {cx + k:.2f} {cy + rad:.2f} {cx:.2f} {cy + rad:.2f} c "
            f"{cx - k:.2f} {cy + rad:.2f} {cx - rad:.2f} {cy + k:.2f} {cx - rad:.2f} {cy:.2f} c "
            f"{cx - rad:.2f} {cy - k:.2f} {cx - k:.2f} {cy - rad:.2f} {cx:.2f} {cy - rad:.2f} c "
            f"{cx + k:.2f} {cy - rad:.2f} {cx + rad:.2f} {cy - k:.2f} {cx + rad:.2f} {cy:.2f} c {op}"
        )
        self.cmds.append(" ".join(parts))
        self.restore_state()

    def arrow(self, x1, y1, x2, y2, color="#111111", lw=1.1, head=5.0):
        self.line(x1, y1, x2, y2, color=color, lw=lw)
        ang = math.atan2(y2 - y1, x2 - x1)
        p1 = (x2 - head * math.cos(ang - 0.42), y2 - head * math.sin(ang - 0.42))
        p2 = (x2 - head * math.cos(ang + 0.42), y2 - head * math.sin(ang + 0.42))
        self.polygon([(x2, y2), p1, p2], fill=color)

    def text(self, x, y, s, size=8.5, color="#1F1F1F", align="left", bold=False, italic=False, rotate=0, font=None):
        r, g, b = hex_rgb(color)
        if font is None:
            font = "F2" if bold else ("F3" if italic else "F1")
        tw = approx_width(s, size, bold=bold)
        dx = 0.0
        if align == "center":
            dx = -tw / 2.0
        elif align == "right":
            dx = -tw
        esc = pdf_escape(s)
        self.save_state()
        self.cmds.append(f"{r:.3f} {g:.3f} {b:.3f} rg")
        if rotate == 0:
            self.cmds.append(f"BT /{font} {size:.2f} Tf 1 0 0 1 {x + dx:.2f} {y:.2f} Tm ({esc}) Tj ET")
        else:
            rad = math.radians(rotate)
            c, sn = math.cos(rad), math.sin(rad)
            # Translate to (x, y), rotate, then offset by dx
            rx = x + dx * c
            ry = y + dx * sn
            self.cmds.append(f"BT /{font} {size:.2f} Tf {c:.4f} {sn:.4f} {-sn:.4f} {c:.4f} {rx:.2f} {ry:.2f} Tm ({esc}) Tj ET")
        self.restore_state()

    def text_box(self, x, y, lines, size=8.0, color="#222222", align="left", pad=4.0, bg="#FFFFFF", border="#D0D7DE", line_h=1.28, bold=False, alpha="GA92"):
        lh = size * line_h
        max_w = max(approx_width(ln, size, bold=bold) for ln in lines)
        bw = max_w + 2 * pad
        bh = len(lines) * lh + 2 * pad - (lh - size)
        bx = x - bw / 2.0 if align == "center" else (x - bw if align == "right" else x)
        by = y - bh
        self.rect(bx, by, bw, bh, fill=bg, stroke=border, lw=0.6, alpha=alpha)
        for i, ln in enumerate(lines):
            tx = bx + bw / 2.0 if align == "center" else (bx + bw - pad if align == "right" else bx + pad)
            ty = y - pad - size * 0.85 - i * lh
            self.text(tx, ty, ln, size=size, color=color, align=align, bold=bold)

    def write(self, path):
        stream = "\n".join(self.cmds).encode("latin1")
        objs = []

        def add_obj(body):
            objs.append(body)
            return len(objs)

        # 1: Catalog, 2: Pages, 3: Page, 4: Resources, 5-8: Fonts, 9: Content
        add_obj(b"<< /Type /Catalog /Pages 2 0 R >>")
        add_obj(b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>")
        add_obj(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {self.w:.2f} {self.h:.2f}] /Resources 4 0 R /Contents 9 0 R >>".encode())
        res = (
            b"<< /Font << /F1 5 0 R /F2 6 0 R /F3 7 0 R /F4 8 0 R >> "
            b"/ExtGState << "
            b"/GA10 << /ca 0.10 /CA 0.10 >> "
            b"/GA15 << /ca 0.15 /CA 0.15 >> "
            b"/GA35 << /ca 0.35 /CA 0.35 >> "
            b"/GA75 << /ca 0.75 /CA 0.75 >> "
            b"/GA92 << /ca 0.92 /CA 0.92 >> "
            b"/GA100 << /ca 1.0 /CA 1.0 >> >> >>"
        )
        add_obj(res)
        add_obj(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
        add_obj(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>")
        add_obj(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Oblique /Encoding /WinAnsiEncoding >>")
        add_obj(b"<< /Type /Font /Subtype /Type1 /BaseFont /Symbol >>")
        add_obj(f"<< /Length {len(stream)} >>\nstream\n".encode() + stream + b"\nendstream")

        out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        offsets = [0]
        for idx, body in enumerate(objs, 1):
            offsets.append(len(out))
            out.extend(f"{idx} 0 obj\n".encode())
            out.extend(body)
            out.extend(b"\nendobj\n")
        xref_pos = len(out)
        out.extend(f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode())
        for off in offsets[1:]:
            out.extend(f"{off:010d} 00000 n \n".encode())
        out.extend(
            f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode()
        )
        with open(path, "wb") as f:
            f.write(out)
        print("Saved:", path)


# =============================================================================
# FIGURE 2.1: Task space (Acemoglu & Restrepo 2018, 2019a)
# =============================================================================
def build_fig_2_1():
    W, H = 520, 275
    pdf = VectorPDF(W, H)
    ml, mr, mb, mt = 56, 18, 36, 16
    pw, ph = W - ml - mr, H - mb - mt

    N0, N1, N1p = 0.0, 1.0, 1.19
    Istar, I, Iprime = 0.32, 0.45, 0.62
    exp = 2.0 / 3.0

    def z(xv):
        yv = 1.0 if xv <= I else 1.0 + 0.9 * (xv - I) / (N1 - I)
        return yv ** exp

    x = lambda v: ml + (v - N0) / (N1p + 0.01 - N0) * pw
    y = lambda v: mb + (v / 2.75) * ph

    def band_poly(a, b, steps=60):
        pts = [(x(a), y(0))]
        for i in range(steps + 1):
            xv = a + (b - a) * i / steps
            pts.append((x(xv), y(z(xv))))
        pts.append((x(b), y(0)))
        return pts

    pdf.polygon(band_poly(N0, Istar), fill="#8F8F8F")
    pdf.polygon(band_poly(Istar, I), fill="#BFBFBF")
    pdf.polygon(band_poly(I, N1), fill="#E6E6E6")
    pdf.polygon(band_poly(N1, N1p), fill="#F7F7F7", stroke="#AAAAAA", lw=0.4)

    # Diagonal hatch lines inside N1..N1p clipped cleanly to z(x)
    for i in range(1, 16):
        xa = N1 + (N1p - N1) * (i / 16.0)
        top_y = z(xa)
        pdf.line(x(xa), y(0.0), x(xa), y(top_y), color="#CCCCCC", lw=0.55)

    # Top curve
    c1 = [(x(N0 + (N1 - N0) * i / 120), y(z(N0 + (N1 - N0) * i / 120))) for i in range(121)]
    c2 = [(x(N1 + (N1p - N1) * i / 40), y(z(N1 + (N1p - N1) * i / 40))) for i in range(41)]
    pdf.polyline(c1, color="#111111", lw=1.6)
    pdf.polyline(c2, color="#111111", lw=1.3, dash=[4, 3])

    # Vertical threshold lines
    for xv, dash, lw in ((Istar, [1.5, 2.5], 1.1), (I, None, 1.3), (Iprime, [4, 3], 1.0), (N1, None, 1.3), (N1p, [4, 3], 1.0)):
        pdf.line(x(xv), y(0), x(xv), y(2.72), color="#333333", lw=lw, dash=dash)

    # Shift arrows
    pdf.arrow(x(I), y(1.40), x(Iprime), y(1.40), color="#111111", lw=1.1)
    pdf.text(x((I + Iprime) / 2), y(1.76), "automation", size=8.0, align="center")
    pdf.text(x((I + Iprime) / 2), y(1.62), "I -> I'", size=8.0, align="center", italic=True)
    pdf.text(x((I + Iprime) / 2), y(1.48), "(displacement)", size=7.8, align="center")

    pdf.arrow(x(N1), y(2.05), x(N1p), y(2.05), color="#111111", lw=1.1)
    pdf.text(x((N1 + N1p) / 2), y(2.41), "new tasks", size=8.0, align="center")
    pdf.text(x((N1 + N1p) / 2), y(2.27), "N -> N'", size=8.0, align="center", italic=True)
    pdf.text(x((N1 + N1p) / 2), y(2.13), "(reinstatement)", size=7.8, align="center")

    # Region labels
    pdf.text_box(x(0.16), y(0.70), ["capital"], size=8.0, align="center", pad=3, bg="#FFFFFF", border=None)
    pdf.text_box(x(0.385), y(0.76), ["automatable,", "not adopted"], size=7.4, align="center", pad=3, bg="#FFFFFF", border=None)
    pdf.text_box(x(0.79), y(0.70), ["labor only"], size=8.0, align="center", pad=3, bg="#FFFFFF", border=None)

    # Bottom axis markers
    for xv, lab, al, dx in (
        (N0, "N - 1", "left", 4),
        (Istar, "I*", "left", 3),
        (I, "I", "left", 3),
        (Iprime, "I'", "left", 3),
        (N1, "N", "right", -4),
        (N1p, "N'", "right", -4),
    ):
        pdf.text_box(x(xv) + dx, y(0.24), [lab], size=8.3, align=al, pad=2, bg="#FFFFFF", border=None)

    # Productivity labels
    pdf.text(x(0.08), y(1.06), "A_K", size=8.5, italic=True)
    pdf.text(x(0.72), y(1.62), "A_L * g(x)", size=8.5, italic=True)

    # Bottom spine & axis titles
    pdf.line(ml, mb, W - mr, mb, color="#111111", lw=1.0)
    pdf.text(ml + pw / 2, 12, "Tasks indexed from oldest (N - 1) to newest (N)", size=8.8, align="center")
    pdf.text(18, mb + ph / 2, "Contribution of each task to output", size=8.6, align="center", rotate=90)

    pdf.write(os.path.join(OUT_DIR, "figura_2_1_en.pdf"))


# =============================================================================
# FIGURE 4.1: Cross-country cumulative curves (AIOE & C-AIOE)
# =============================================================================
def build_fig_4_1():
    with open(os.path.join(REPO_DIR, "docs", "data.json"), encoding="utf-8") as f:
        cc = json.load(f)["cross_country"]

    W, H = 610, 290
    pdf = VectorPDF(W, H)

    # Legend at top (2 rows of 4)
    countries = [c for c in cc["countries"] if not c.get("sensitivity")]
    legend_items = [
        (f"{c['name_en']} ({c['year']})", c["color"], 2.3 if c["primary"] else 1.3, [4, 3] if c["dash"] else None)
        for c in countries
    ] + [("Uniform distribution", "#888888", 1.0, [1.5, 2.5])]

    for idx, (lab, col, lw, dash) in enumerate(legend_items):
        row = idx // 4
        col_i = idx % 4
        lx = 46 + col_i * 142
        ly = H - 15 - row * 15
        pdf.line(lx, ly + 3, lx + 16, ly + 3, color=col, lw=lw, dash=dash)
        pdf.text(lx + 20, ly, lab, size=7.6, color="#222222", bold=(idx == 0))

    panels = [
        ("AIOE", "(a) AIOE (raw technical exposure)", 52, 292),
        ("C-AIOE", "(b) C-AIOE (complementarity-adjusted)", 340, 580),
    ]
    mb, mt = 40, 58
    ph = H - mb - mt

    for idx_name, title, x0, x1 in panels:
        pw = x1 - x0
        px = lambda v: x0 + v * pw
        py = lambda v: mb + v * ph

        # Title
        pdf.text(x0 + pw / 2, H - mt + 10, title, size=9.2, align="center", bold=True)

        # Horizontal grid & ticks
        for tick in (0.0, 0.2, 0.4, 0.6, 0.8, 1.0):
            pdf.line(x0, py(tick), x1, py(tick), color="#EBEBEB" if tick > 0 else "#444444", lw=0.6 if tick > 0 else 0.8)
            if idx_name == "AIOE":
                pdf.text(x0 - 6, py(tick) - 2.5, f"{int(round(tick*100))}%", size=7.6, align="right", color="#444444")
            pdf.text(px(tick), mb - 12, f"{int(round(tick*100))}%", size=7.6, align="center", color="#444444")

        pdf.line(x0, mb, x0, mb + ph, color="#444444", lw=0.8)

        # p40 and p80 lines
        for cut, clab in ((0.4, "p40"), (0.8, "p80")):
            pdf.line(px(cut), mb, px(cut), mb + ph, color="#CCCCCC", lw=0.8, dash=[3, 3])
            pdf.text(px(cut) + 3, mb + 5, clab, size=7.5, color="#666666")

        # Uniform diagonal
        pdf.line(px(0), py(0), px(1), py(1), color="#999999", lw=0.9, dash=[1.5, 2.5])

        # Country curves (non-primary first, Argentina on top)
        curves = cc["curves"][idx_name]
        ordered = [c for c in countries if not c["primary"]] + [c for c in countries if c["primary"]]
        for c in ordered:
            pts = [(px(p[0]), py(p[1])) for p in curves[c["id"]]]
            pdf.polyline(pts, color=c["color"], lw=2.3 if c["primary"] else 1.25, dash=[4, 3] if c["dash"] else None)

        pdf.text(x0 + pw / 2, 12, "Occupational exposure percentile (ISCO-08 universe)", size=8.0, align="center", color="#333333")

    pdf.text(16, mb + ph / 2, "Cumulative share of employment", size=8.4, align="center", rotate=90, color="#333333")
    pdf.write(os.path.join(OUT_DIR, "figura_4_1_en.pdf"))


# =============================================================================
# FIGURE 4.2: Event study of weighted employment (ln employment)
# =============================================================================
def build_fig_4_2():
    with open(os.path.join(REPO_DIR, "docs", "data.json"), encoding="utf-8") as f:
        es_list = json.load(f)["event_study"]
    emp = next(v for v in es_list if v["id"] == "ln_empleo")
    pts = emp["series"]

    W, H = 560, 275
    pdf = VectorPDF(W, H)
    ml, mr, mb, mt = 58, 18, 56, 18
    pw, ph = W - ml - mr, H - mb - mt

    kmin, kmax = -26.8, 12.8
    ymin, ymax = -0.56, 0.56
    px = lambda k: ml + (k - kmin) / (kmax - kmin) * pw
    py = lambda v: mb + (v - ymin) / (ymax - ymin) * ph

    # Pre-shock shading
    pdf.rect(ml, mb, px(-0.5) - ml, ph, fill="#F4F6F8")

    # Y grid
    for tick in (-0.4, -0.2, 0.0, 0.2, 0.4):
        pdf.line(ml, py(tick), W - mr, py(tick), color="#666666" if tick == 0 else "#EBEBEB", lw=0.85 if tick == 0 else 0.6)
        pdf.text(ml - 7, py(tick) - 2.5, f"{tick:.1f}", size=7.8, align="right", color="#444444")

    pdf.line(ml, mb, W - mr, mb, color="#444444", lw=0.8)
    pdf.line(ml, mb, ml, mb + ph, color="#444444", lw=0.8)

    # ChatGPT vertical line
    pdf.line(px(-0.5), mb, px(-0.5), mb + ph, color="#B22222", lw=1.1, dash=[4, 3])
    pdf.text(px(-0.1), py(0.49), "ChatGPT release", size=7.8, color="#8B1A1A", bold=True)
    pdf.text(px(-0.1), py(0.41), "(2022 Q4, k = 0)", size=7.6, color="#8B1A1A", bold=True)

    # CI ribbon
    upper = [(px(p["k"]), py(p["hi"])) for p in pts]
    lower = [(px(p["k"]), py(p["lo"])) for p in reversed(pts)]
    pdf.polygon(upper + lower, fill="#2B5B84", alpha="GA10")

    # Connecting line
    pdf.polyline([(px(p["k"]), py(p["b"])) for p in pts], color="#2B5B84", lw=1.0, alpha="GA75")

    # Error bars & dots
    for p in pts:
        if p["k"] != -1:
            pdf.line(px(p["k"]), py(p["lo"]), px(p["k"]), py(p["hi"]), color="#5D84A8", lw=0.9)
            pdf.line(px(p["k"]) - 2.0, py(p["lo"]), px(p["k"]) + 2.0, py(p["lo"]), color="#5D84A8", lw=0.8)
            pdf.line(px(p["k"]) - 2.0, py(p["hi"]), px(p["k"]) + 2.0, py(p["hi"]), color="#5D84A8", lw=0.8)
            pdf.circle(px(p["k"]), py(p["b"]), 2.6, fill="#1F4E79")
        else:
            pdf.circle(px(p["k"]), py(0.0), 3.4, fill="#FFFFFF", stroke="#1F4E79", lw=1.3)

    # Post mean dashed line
    pdf.line(px(0), py(emp["beta_post"]), px(12), py(emp["beta_post"]), color="#B22222", lw=1.6, dash=[5, 3])

    # Info box top-left
    pdf.text_box(
        px(-26.2), py(0.52),
        [
            "Post-shock mean: beta = -0.039 (SE = 0.120; p = 0.742)",
            "Pre-trend slope: +0.0038 (p = 0.141; no divergence)",
            "MDE p40-p80: 17.7% (22.8% attenuation-corrected)",
        ],
        size=7.4, color="#222222", pad=4.5, bg="#FFFFFF", border="#D0D7DE"
    )

    # X ticks
    tick_map = {-26: "2016 Q2", -20: "2017 Q4", -14: "2019 Q2", -8: "2020 Q4", -1: "2022 Q3", 5: "2024 Q1", 12: "2025 Q4"}
    for tk, lab in tick_map.items():
        pdf.line(px(tk), mb, px(tk), mb - 3, color="#444444", lw=0.7)
        pdf.text(px(tk), mb - 12, lab, size=7.4, align="center", color="#333333")
        pdf.text(px(tk), mb - 21, f"(k = {tk})", size=7.0, align="center", color="#666666")

    pdf.text(ml + pw / 2, 22, "Calendar quarter and event time (k)", size=8.2, align="center", color="#333333")
    pdf.text(16, mb + ph / 2, "Coefficient beta_k (log change per C-AIOE point)", size=8.2, align="center", rotate=90, color="#333333")

    # Legend at bottom
    ly = 6
    pdf.circle(92, ly + 3, 2.5, fill="#1F4E79")
    pdf.text(98, ly, "Point estimate & 95% CI", size=7.4, color="#333333")
    pdf.circle(236, ly + 3, 3.0, fill="#FFFFFF", stroke="#1F4E79", lw=1.2)
    pdf.text(243, ly, "Base quarter (2022 Q3, k = -1)", size=7.4, color="#333333")
    pdf.line(392, ly + 3, 408, ly + 3, color="#B22222", lw=1.5, dash=[4, 3])
    pdf.text(413, ly, "Post mean (beta = -0.039)", size=7.4, color="#333333")

    pdf.write(os.path.join(OUT_DIR, "figura_4_2_en.pdf"))


# =============================================================================
# FIGURE A.1: Skill gradient (AIOE & C-AIOE)
# =============================================================================
def build_fig_A_1():
    with open(os.path.join(REPO_DIR, "docs", "data.json"), encoding="utf-8") as f:
        occ_data = json.load(f)["occ_data"]
    occs = [o for o in occ_data["occupations"] if o["emp22"] > 0]
    summary = occ_data["skill_summary"]
    max_emp = max(o["emp22"] for o in occs)

    W, H = 580, 260
    pdf = VectorPDF(W, H)
    mb, mt = 42, 28
    ph = H - mb - mt
    skill_labs = ["Professional", "Technical", "Operative", "Unskilled"]

    panels = [
        ("aioe", "(a) AIOE (raw technical exposure)", 4.9, 7.3, "#1F4E79", 48, 278, "Professional vs. Unskilled gap: +0.93"),
        ("caioe", "(b) C-AIOE (complementarity-adjusted)", 3.4, 5.8, "#B22222", 326, 556, "Professional vs. Unskilled gap: -0.10"),
    ]

    for col_name, title, ymin, ymax, line_col, x0, x1, gap_txt in panels:
        pw = x1 - x0
        px = lambda sk: x0 + (sk - 0.45) / 4.10 * pw
        py = lambda v: mb + (v - ymin) / (ymax - ymin) * ph

        pdf.text(x0 + pw / 2, H - 16, title, size=9.0, align="center", bold=True)

        # Y grid
        v = math.ceil(ymin * 2) / 2.0
        while v <= ymax + 1e-6:
            pdf.line(x0, py(v), x1, py(v), color="#EFEFEF", lw=0.6)
            pdf.text(x0 - 6, py(v) - 2.5, f"{v:.1f}", size=7.5, align="right", color="#444444")
            v += 0.5
        pdf.line(x0, mb, x1, mb, color="#444444", lw=0.8)
        pdf.line(x0, mb, x0, mb + ph, color="#444444", lw=0.8)

        # Background bubbles
        for o in occs:
            jit = ((int(o["cno"]) % 29) / 29.0 - 0.5) * 0.28
            bx = px(o["skill"] + jit)
            by = py(o[col_name])
            if mb <= by <= mb + ph:
                rad = 1.8 + 5.0 * math.sqrt(o["emp22"] / max_emp)
                pdf.circle(bx, by, rad, fill="#95A5A6", alpha="GA35")

        # Mean line + descriptive SE bars
        means, ses = [], []
        for s in summary:
            sk = s["skill"]
            sub = [o for o in occs if o["skill"] == sk]
            mu = s[col_name]
            wsum = sum(o["emp22"] for o in sub)
            var_w = sum(o["emp22"] * ((o[col_name] - mu) ** 2) for o in sub) / wsum
            se = 1.96 * math.sqrt(var_w / len(sub))
            means.append((sk, mu))
            ses.append((sk, mu, se))

        pdf.polyline([(px(sk), py(mu)) for sk, mu in means], color=line_col, lw=1.8)
        for sk, mu, se in ses:
            pdf.line(px(sk), py(mu - se), px(sk), py(mu + se), color=line_col, lw=1.1)
            pdf.line(px(sk) - 3, py(mu - se), px(sk) + 3, py(mu - se), color=line_col, lw=1.0)
            pdf.line(px(sk) - 3, py(mu + se), px(sk) + 3, py(mu + se), color=line_col, lw=1.0)
            pdf.circle(px(sk), py(mu), 3.3, fill=line_col)
            dy = -16 if (col_name == "caioe" and sk in (1, 2)) else 12
            pdf.text_box(px(sk), py(mu + (se if dy > 0 else -se)) + dy, [f"{mu:.2f}"], size=8.0, color=line_col, align="center", pad=1.5, bg="#FFFFFF", border=None, bold=True)

        # Gap badge
        pdf.text_box(x0 + pw / 2, mb + 24, [gap_txt], size=7.6, color="#333333", align="center", pad=3.5, bg="#F8F9FA", border="#DCDCDC")

        for i, lab in enumerate(skill_labs, 1):
            pdf.text(px(i), mb - 12, lab, size=7.6, align="center", color="#333333")
        pdf.text(x0 + pw / 2, 11, "Occupational skill level (CNO-2001 5th digit)", size=7.8, align="center", color="#333333")

    pdf.text(15, mb + ph / 2, "Index score (original scale)", size=8.2, align="center", rotate=90, color="#333333")
    pdf.write(os.path.join(OUT_DIR, "figura_A_1_en.pdf"))


# =============================================================================
# FIGURE B.1: Event study for all six outcomes (3x2 grid)
# =============================================================================
def build_fig_B_1():
    with open(os.path.join(REPO_DIR, "docs", "data.json"), encoding="utf-8") as f:
        es_list = json.load(f)["event_study"]
    by_id = {v["id"]: v for v in es_list}

    panels = [
        ("ln_empleo",                "ln(weighted employment) (2016 Q2-2025 Q4)",    "log",        1),
        ("salario_horario_real",     "ln(real hourly wage) (2017 Q1-2025 Q4)",       "log",        2),
        ("salario_horario_nominal",  "ln(nominal hourly wage) (2017 Q1-2025 Q4)",    "log",        2),
        ("horas_semanales_promedio", "Average weekly hours (2016 Q2-2025 Q4)",       "hours/wk",   1),
        ("tasa_informalidad",        "Informality rate (2016 Q2-2025 Q4)",           "share",      2),
        ("tasa_cuentapropismo",      "Self-employment rate (2016 Q2-2025 Q4)",       "share",      4),
    ]

    W, H = 580, 590
    pdf = VectorPDF(W, H)
    col_x = [(54, 276), (336, 558)]
    row_y = [(412, 558), (226, 372), (40, 186)]

    for idx, (vid, title, unit, dec) in enumerate(panels):
        r_i, c_i = idx // 2, idx % 2
        x0, x1 = col_x[c_i]
        y0, y1 = row_y[r_i]
        pw, ph = x1 - x0, y1 - y0
        v = by_id[vid]
        pts = v["series"]

        kmin = min(p["k"] for p in pts) - 0.8
        kmax = 12.8
        ylo = min(p["lo"] for p in pts)
        yhi = max(p["hi"] for p in pts)
        span = yhi - ylo
        ymin, ymax = ylo - 0.08 * span, yhi + 0.30 * span

        px = lambda k: x0 + (k - kmin) / (kmax - kmin) * pw
        py = lambda val: y0 + (val - ymin) / (ymax - ymin) * ph

        pdf.text(x0 + pw / 2, y1 + 8, title, size=8.2, align="center", bold=True)

        # Pre-shock shading
        pdf.rect(x0, y0, px(-0.5) - x0, ph, fill="#F4F6F8")

        # 4 Y gridlines
        for i in range(4):
            val = ymin + (ymax - ymin) * (0.12 + 0.25 * i)
            pdf.line(x0, py(val), x1, py(val), color="#EFEFEF", lw=0.55)
            pdf.text(x0 - 5, py(val) - 2.3, f"{val:.{dec}f}", size=6.8, align="right", color="#444444")

        # Zero line & ChatGPT line
        if ymin <= 0 <= ymax:
            pdf.line(x0, py(0), x1, py(0), color="#666666", lw=0.7)
        pdf.line(px(-0.5), y0, px(-0.5), y1, color="#B22222", lw=0.9, dash=[3, 2.5])
        pdf.line(x0, y0, x1, y0, color="#444444", lw=0.75)
        pdf.line(x0, y0, x0, y1, color="#444444", lw=0.75)

        # Series
        pdf.polyline([(px(p["k"]), py(p["b"])) for p in pts], color="#2B5B84", lw=0.8, alpha="GA75")
        for p in pts:
            if p["k"] != -1:
                pdf.line(px(p["k"]), py(p["lo"]), px(p["k"]), py(p["hi"]), color="#7395B5", lw=0.7)
                pdf.circle(px(p["k"]), py(p["b"]), 1.8, fill="#1F4E79")
            else:
                pdf.circle(px(p["k"]), py(0.0), 2.4, fill="#FFFFFF", stroke="#1F4E79", lw=1.0)

        pdf.line(px(0), py(v["beta_post"]), px(12), py(v["beta_post"]), color="#B22222", lw=1.2, dash=[4, 2.5])

        # Badge
        b_dec = 4 if vid == "tasa_cuentapropismo" else 3
        b_str = f"{v['beta_post']:+.{b_dec}f}"
        pre_str = f"Pre-trend: p = {v['pre_slope_p']:.3f}" if v["has_pretrend"] else "No pre-trend"
        bcol = "#8B1A1A" if v["has_pretrend"] else "#2C5F2D"
        pdf.text_box(x0 + 4, y1 - 4, [f"beta_post = {b_str} (p = {v['p_post']:.3f}) | {pre_str}"], size=6.6, color=bcol, pad=2.5, bg="#FFFFFF", border="#DCDCDC")

        # X ticks
        for tk in (-20, -10, -1, 6, 12):
            if tk >= kmin:
                pdf.text(px(tk), y0 - 10, str(tk), size=6.8, align="center", color="#444444")

        pdf.text(x0 - 36, y0 + ph / 2, f"beta_k ({unit})", size=7.2, align="center", rotate=90, color="#333333")

        if r_i == 2:
            pdf.text(x0 + pw / 2, 14, "Quarters relative to event (k = 0 in 2022 Q4; base k = -1)", size=7.4, align="center", color="#333333")

    pdf.write(os.path.join(OUT_DIR, "figura_B_1_en.pdf"))


# =============================================================================
# FIGURE B.2: Multiple testing across 152 specifications
# =============================================================================
def build_fig_B_2():
    with open(os.path.join(REPO_DIR, "docs", "data.json"), encoding="utf-8") as f:
        rows = json.load(f)["multiplicity"]

    W, H = 580, 235
    pdf = VectorPDF(W, H)
    mb, mt = 38, 32
    ph = H - mb - mt

    # Panel (a): Ordered p-values (left)
    x0, x1 = 48, 344
    pw = x1 - x0
    px = lambda rk: x0 + (rk / 155.0) * pw
    py = lambda p: mb + ((p + 0.02) / 1.07) * ph

    pdf.text(x0 + pw / 2, H - 16, "(a) Declared family of 152 tests", size=8.8, align="center", bold=True)
    for tick in (0.0, 0.2, 0.4, 0.6, 0.8, 1.0):
        pdf.line(x0, py(tick), x1, py(tick), color="#EFEFEF", lw=0.6)
        pdf.text(x0 - 6, py(tick) - 2.3, f"{tick:.1f}", size=7.4, align="right", color="#444444")
    for rk in (0, 30, 60, 90, 120, 150):
        pdf.text(px(rk), mb - 11, str(rk), size=7.4, align="center", color="#444444")

    pdf.line(x0, mb, x1, mb, color="#444444", lw=0.8)
    pdf.line(x0, mb, x0, mb + ph, color="#444444", lw=0.8)
    pdf.line(x0, py(0.05), x1, py(0.05), color="#333333", lw=0.8, dash=[4, 2, 1, 2])

    pdf.polyline([(px(r["rank"]), py(r["p_bonf"])) for r in rows], color="#555555", lw=1.1, dash=[1.5, 2.5])
    pdf.polyline([(px(r["rank"]), py(r["p_bh"])) for r in rows], color="#D68910", lw=1.3, dash=[4, 2.5])
    pdf.polyline([(px(r["rank"]), py(r["p_rw"])) for r in rows], color="#B22222", lw=1.5)
    pdf.polyline([(px(r["rank"]), py(r["p_raw"])) for r in rows], color="#1F4E79", lw=1.6)

    pdf.arrow(px(30), py(0.16), px(4), py(0.055), color="#444444", lw=0.8, head=4.0)
    pdf.text(px(32), py(0.15), "alpha = 0.05 (1 of 152 raw; 0 adjusted)", size=7.3, color="#333333")

    # Panel (a) legend
    lx, ly = x1 - 102, mb + 95
    pdf.rect(lx - 4, ly - 44, 102, 54, fill="#FFFFFF", stroke="#E0E0E0", lw=0.6, alpha="GA92")
    for i, (lab, col, dash) in enumerate([
        ("Raw p-value", "#1F4E79", None),
        ("Romano-Wolf", "#B22222", None),
        ("Benjamini-Hochberg", "#D68910", [3, 2]),
        ("Bonferroni", "#555555", [1.2, 2]),
    ]):
        yy = ly - i * 12
        pdf.line(lx, yy + 2.5, lx + 14, yy + 2.5, color=col, lw=1.4, dash=dash)
        pdf.text(lx + 18, yy, lab, size=7.1, color="#222222")

    pdf.text(x0 + pw / 2, 10, "Tests ordered by raw p-value (1 to 152)", size=7.8, align="center", color="#333333")
    pdf.text(15, mb + ph / 2, "p-value", size=8.0, align="center", rotate=90, color="#333333")

    # Panel (b): Rank #1 candidate (right)
    bx0, bx1 = 426, 562
    bpw = bx1 - bx0
    bpx = lambda v: bx0 + ((v + 0.02) / 1.14) * bpw
    bpy = lambda idx: mb + ((3.4 - idx) / 4.0) * ph

    pdf.text((bx0 + bx1) / 2, H - 12, "(b) Sole test with raw p < 0.05", size=8.2, align="center", bold=True)
    pdf.text((bx0 + bx1) / 2, H - 22, "(Public-sector informality, 2018 Q1-2025 Q4)", size=7.0, align="center", color="#444444")

    for tick in (0.0, 0.5, 1.0):
        pdf.line(bpx(tick), mb, bpx(tick), mb + ph, color="#EFEFEF", lw=0.6)
        pdf.text(bpx(tick), mb - 11, f"{tick:.1f}", size=7.4, align="center", color="#444444")
    pdf.line(bx0, mb, bx1, mb, color="#444444", lw=0.8)
    pdf.line(bx0, mb, bx0, mb + ph, color="#444444", lw=0.8)
    pdf.line(bpx(0.05), mb, bpx(0.05), mb + ph, color="#333333", lw=0.8, dash=[4, 2, 1, 2])
    pdf.text(bpx(0.08), bpy(0.55), "alpha = 0.05", size=6.8, color="#444444")

    cand = rows[0]
    items = [
        ("Raw p", cand["p_raw"], "#1F4E79"),
        ("Romano-Wolf", cand["p_rw"], "#B22222"),
        ("Benjamini-H.", cand["p_bh"], "#D68910"),
        ("Bonferroni", cand["p_bonf"], "#555555"),
    ]
    for i, (lab, val, col) in enumerate(items):
        yy = bpy(i)
        pdf.text(bx0 - 6, yy - 2.5, lab, size=7.3, align="right", color="#333333")
        pdf.line(bpx(0.0), yy, bpx(val), yy, color="#CCCCCC", lw=1.3)
        pdf.circle(bpx(val), yy, 3.6, fill=col)
        if val < 0.85:
            pdf.text(bpx(val) + 6, yy - 2.5, f"{val:.3f}", size=7.6, color=col, bold=True)
        else:
            pdf.text(bpx(val) - 6, yy + 6, f"{val:.3f}", size=7.6, align="right", color=col, bold=True)

    pdf.text((bx0 + bx1) / 2, 10, "p-value", size=7.8, align="center", color="#333333")
    pdf.write(os.path.join(OUT_DIR, "figura_B_2_en.pdf"))


if __name__ == "__main__":
    print("Generating all 6 English vector PDF figures...")
    build_fig_2_1()
    build_fig_4_1()
    build_fig_4_2()
    build_fig_A_1()
    build_fig_B_1()
    build_fig_B_2()
    print("Done.")
