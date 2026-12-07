#!/usr/bin/env python3
"""Prepare receipt files so Claude reads them with as few tokens as possible, without losing detail.

  python3 prep.py --out PREP_DIR FILE [FILE ...]

- PDFs and saved emails (.html/.htm/.eml/.txt) with real text inside: writes a clean .txt
  (text costs far fewer tokens than reading the page as an image).
- Photos: straightens, crops away the background around the receipt, and splits very long
  receipts into overlapping parts so the print stays legible after the model resizes images.
  It never shrinks the receipt itself.
- Anything it can't improve safely is passed through: read the original.

Prints JSON: for each file, which file(s) to read and estimated tokens before/after.
Uses Pillow/numpy/pypdf when present and falls back gracefully without them.
"""
import argparse, html, json, os, re, shutil, subprocess  # nosec B404

MAX_EDGE, MAX_PIXELS = 1568, 1_150_000     # how the model resizes images before reading them
MIN_TEXT_WIDTH = 700                       # receipt width (px) after resize that keeps small print legible
MONEY = re.compile(r"\d+[.,]\d{2}\b")
TOTAL_WORDS = re.compile(r"total|amount|paid|balance|charged|subtotal", re.I)


def image_tokens(w, h):
    s = min(1.0, MAX_EDGE / max(w, h), (MAX_PIXELS / (w * h)) ** 0.5)
    return int((w * s) * (h * s) / 750), w * s


def good_text(t):
    return len(t) >= 40 and len(MONEY.findall(t)) >= 2 and bool(TOTAL_WORDS.search(t))


def tidy(t):
    lines = [re.sub(r"[ \t ]+", " ", ln).strip() for ln in t.splitlines()]
    out, blank = [], False
    for ln in lines:
        if ln:
            out.append(ln)
            blank = False
        elif not blank:
            out.append("")
            blank = True
    return "\n".join(out).strip() + "\n"


def html_to_text(raw):
    raw = re.sub(r"(?is)<(script|style|head|svg|noscript)[^>]*>.*?</\1>", " ", raw)
    raw = re.sub(r"(?is)<!--.*?-->", " ", raw)
    raw = re.sub(r'(?is)<img[^>]*\balt\s*=\s*"([^"]+)"[^>]*>', r" \1 ", raw)   # store names often live in logo alt text
    raw = re.sub(r"(?i)<br\s*/?>|</(p|div|tr|li|h\d|table|section)>", "\n", raw)
    raw = re.sub(r"(?i)</t[dh]>", "  ", raw)
    raw = re.sub(r"(?s)<[^>]+>", " ", raw)
    return tidy(html.unescape(raw))


def pdf_text(path):
    try:
        from pypdf import PdfReader
        return "\n".join((p.extract_text() or "") for p in PdfReader(path).pages[:20])
    except Exception:   # nosec B110 - broken or unusual PDF: fall through to pdftotext
        pass
    exe = shutil.which("pdftotext")
    if exe:
        try:   # absolute path so a file name can never be read as an option
            return subprocess.run([exe, "-layout", "-l", "20", os.path.abspath(path), "-"], capture_output=True,  # nosec B603

                                  text=True, timeout=60).stdout
        except Exception:
            return ""
    return ""


def crop_bounds(gray):
    """Bounding box of the receipt (bright paper) inside a photo, or None to keep the full frame."""
    try:
        import numpy as np
    except ImportError:
        return None
    small = gray.copy()
    small.thumbnail((400, 400))
    a = np.asarray(small, dtype=np.float32)
    hist, _ = np.histogram(a, bins=256, range=(0, 256))
    total, sum_all = a.size, float((np.arange(256) * hist).sum())
    best, thr, w0, s0 = 0.0, 128, 0, 0.0
    for t in range(256):                                    # Otsu threshold
        w0 += hist[t]
        if w0 == 0 or w0 == total:
            continue
        s0 += t * hist[t]
        m0, m1 = s0 / w0, (sum_all - s0) / (total - w0)
        var = w0 * (total - w0) * (m0 - m1) ** 2
        if var > best:
            best, thr = var, t
    mask = a > thr

    def run(frac, cutoff):
        idx = np.where(frac > cutoff)[0]
        if idx.size == 0:
            return None
        runs = np.split(idx, np.where(np.diff(idx) > 2)[0] + 1)
        r = max(runs, key=len)
        return r[0], r[-1]

    cols = run(mask.mean(axis=0), 0.25)
    if not cols:
        return None
    rows = run(mask[:, cols[0]:cols[1] + 1].mean(axis=1), 0.25)
    if not rows:
        return None
    sx, sy = gray.width / a.shape[1], gray.height / a.shape[0]
    mx, my = 0.02 * gray.width, 0.02 * gray.height
    box = (max(0, int(cols[0] * sx - mx)), max(0, int(rows[0] * sy - my)),
           min(gray.width, int((cols[1] + 1) * sx + mx)), min(gray.height, int((rows[1] + 1) * sy + my)))
    area = (box[2] - box[0]) * (box[3] - box[1]) / (gray.width * gray.height)
    return box if 0.03 < area < 0.88 else None


def prep_image(path, out):
    try:
        from PIL import Image, ImageOps
    except ImportError:
        return None
    try:
        im = ImageOps.exif_transpose(Image.open(path))
    except Exception:
        return None
    w0, h0 = im.size
    before, _ = image_tokens(w0, h0)
    gray = im.convert("L")
    box = crop_bounds(gray)
    if box:
        gray = gray.crop(box)
    w, h = gray.size
    parts, notes = [], []
    if box:
        notes.append("cropped background")
    _, eff_w = image_tokens(w, h)
    if eff_w < MIN_TEXT_WIDTH and h > 2.2 * w:
        seg = int(w * 2.2)
        step = int(seg * 0.92)                              # 8% overlap so no line is cut in half
        y = 0
        while y < h:
            parts.append(gray.crop((0, y, w, min(h, y + seg))))
            if y + seg >= h:
                break
            y += step
        notes.append(f"split into {len(parts)} overlapping parts to keep small print legible")
    else:
        parts = [gray]
    if not box and len(parts) == 1:
        return {"read": [path], "kind": "original", "est_tokens": before, "original_est_tokens": before,
                "note": "no safe crop found; read the original"}
    base = os.path.splitext(os.path.basename(path))[0]
    files, after = [], 0
    for i, p in enumerate(parts, 1):
        name = f"{base}.part{i}.jpg" if len(parts) > 1 else f"{base}.prep.jpg"
        dest = os.path.join(out, name)
        p.save(dest, "JPEG", quality=88)
        files.append(dest)
        after += image_tokens(*p.size)[0]
    return {"read": files, "kind": "image", "est_tokens": after, "original_est_tokens": before,
            "note": "; ".join(notes) + (" (parts overlap: don't count lines twice)" if len(parts) > 1 else "")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="itemized-prep")
    ap.add_argument("files", nargs="+")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    results = []
    for f in a.files:
        ext = os.path.splitext(f)[1].lower()
        res = None
        try:
            if ext == ".pdf":
                t = pdf_text(f)
                if good_text(t):
                    t = tidy(t)
                    dest = os.path.join(a.out, os.path.splitext(os.path.basename(f))[0] + ".txt")
                    open(dest, "w", encoding="utf-8").write(t)
                    res = {"read": [dest], "kind": "text", "est_tokens": len(t) // 4,
                           "note": "text layer found; if anything looks garbled, read the PDF itself"}
                else:
                    res = {"read": [f], "kind": "original", "note": "no usable text layer (scanned PDF); read the PDF"}
            elif ext in (".html", ".htm", ".eml", ".txt"):
                raw = open(f, encoding="utf-8", errors="replace").read()
                t = html_to_text(raw) if ext != ".txt" else tidy(raw)
                if good_text(t) and len(t) < len(raw):
                    dest = os.path.join(a.out, os.path.splitext(os.path.basename(f))[0] + ".txt")
                    open(dest, "w", encoding="utf-8").write(t)
                    res = {"read": [dest], "kind": "text", "est_tokens": len(t) // 4,
                           "original_est_tokens": len(raw) // 4, "note": "markup removed"}
                else:
                    res = {"read": [f], "kind": "original", "est_tokens": len(raw) // 4}
            elif ext in (".jpg", ".jpeg", ".png", ".webp", ".heic", ".gif"):
                res = prep_image(f, a.out) or {"read": [f], "kind": "original", "note": "image tools unavailable"}
            else:
                res = {"read": [f], "kind": "original", "note": "unknown type"}
        except Exception as e:                               # never block a run: fall back to the original
            res = {"read": [f], "kind": "original", "note": f"prep failed ({type(e).__name__}); read the original"}
        res["input"] = f
        results.append(res)
    print(json.dumps(results, indent=1))


if __name__ == "__main__":
    main()
