"""2つの版の Typst 文書を PDF にして比べ、変わった所を赤枠で囲んだ PDF・画像と PR コメントの本文を作る。

使い方: python3 .github/scripts/pdf_diff.py <前の版のフォルダ> <後の版のフォルダ> <出力フォルダ>

- 対象は、同じ名前の .pdf が横にある .typ(rymeusian.typ、verification/syntax-patterns.typ など)。
- リポジトリの PDF には触らない。赤枠が付くのは出力フォルダの PDF と画像だけ。
- 本文の {{IMG}} と {{PDF}} は、画像と PDF の置き場所が決まってから workflow が URL に置き換える。
"""

import collections
import html
import pathlib
import re
import subprocess
import sys
import tempfile

import pymupdf
import typst
from PIL import Image, ImageChops

FONTS = ["fonts", "/usr/share/fonts"]
RED = (0.9, 0, 0)
DPI = 110
MARGIN = 45          # 上下のこの範囲(pt)は柱・ページ番号とみなして比べない
JOIN = 3             # 変更どうしの間がこの語数以下なら1つの変更にまとめる
NEAR = (18, 9)       # 横・縦にこの距離(pt)以内の枠は1つにまとめる(例文の単語ごとに枠が付かないように)
MAX_LIST = 40        # コメントに文字で並べる変更の上限

Token = collections.namedtuple("Token", "key text page rect")


def compile_pdf(root, name, out):
    src = root / name
    if not src.exists():
        return None
    fonts = [str(root / f) if not f.startswith("/") else f for f in FONTS]
    typst.compile(str(src), output=str(out), root=str(root), font_paths=fonts)
    return pymupdf.open(out)


def tokens(doc):
    """PDF の文字を読み順に並べる。日本語は1文字ずつ、欧文は1語ずつ。書体・大きさ・色も比べる。"""
    pages = []
    for n, page in enumerate(doc):
        toks, height = [], page.rect.height
        for block in page.get_text("rawdict")["blocks"]:
            for line in block.get("lines", []):
                for span in line["spans"]:
                    style = (re.sub(r"^[A-Z]{6}\+", "", span["font"]), round(span["size"], 1), span["color"])
                    word, rect = "", None
                    for ch in span["chars"] + [{"c": " ", "bbox": (0, 0, 0, 0)}]:
                        c, box = ch["c"], pymupdf.Rect(ch["bbox"])
                        latin = not c.isspace() and ord(c) < 0x2E80
                        if word and not latin:
                            toks.append(Token((word, style), word, n, rect))
                            word, rect = "", None
                        if latin:
                            word += c
                            rect = box if rect is None else rect | box
                        elif not c.isspace():
                            toks.append(Token((c, style), c, n, box))
        pages.append([t for t in toks if t.rect.y1 > MARGIN and t.rect.y0 < height - MARGIN])

    # 改ページのたびに繰り返される表の見出し行は、ページ送りだけで差分になるので除く
    def top_row(toks):
        if not toks:
            return []
        y = min(t.rect.y0 for t in toks)
        return [t for t in toks if t.rect.y0 < y + 4]
    tops = [top_row(p) for p in pages]
    count = collections.Counter("".join(t.text for t in row) for row in tops)
    out = []
    for toks, row in zip(pages, tops):
        if row and count["".join(t.text for t in row)] >= 3:
            drop = {id(t) for t in row}
            toks = [t for t in toks if id(t) not in drop]
        out.extend(toks)
    return out


def hunks(a, b):
    """変わった範囲 (a0, a1, b0, b1) を返す。"""
    with tempfile.TemporaryDirectory() as d:
        paths = []
        for name, toks in (("a", a), ("b", b)):
            p = pathlib.Path(d, name)
            p.write_text("".join(repr(t.key) + "\n" for t in toks), encoding="utf-8")
            paths.append(str(p))
        r = subprocess.run(["git", "diff", "--no-index", "--patience", "--no-color", "-U0", *paths],
                           capture_output=True, text=True)
        if r.returncode > 1:
            raise RuntimeError(r.stderr)
    out = []
    for m in re.finditer(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", r.stdout, re.M):
        a0, an, b0, bn = (int(x) if x is not None else 1 for x in m.groups())
        a0 -= an > 0
        b0 -= bn > 0
        if out and a0 - out[-1][1] <= JOIN:
            out[-1] = (out[-1][0], a0 + an, out[-1][2], b0 + bn)
        else:
            out.append((a0, a0 + an, b0, b0 + bn))
    return out


def merge(rects):
    """重なる枠・すぐ隣の枠を1つにまとめる。"""
    out = []
    for r in rects:
        r = pymupdf.Rect(r)
        while True:                      # 広がった枠が別の枠に届くことがあるので、届かなくなるまで繰り返す
            wide = r + (-NEAR[0], -NEAR[1], NEAR[0], NEAR[1])
            near = [o for o in out if wide.intersects(o)]
            if not near:
                break
            out = [o for o in out if not wide.intersects(o)]
            for o in near:
                r |= o
        out.append(r)
    return out


def mark(boxes, toks, lo, hi):
    """toks[lo:hi] を囲む枠を足す。空なら、消えた場所に細い枠を立てる。"""
    if lo == hi:
        if toks:
            t = toks[min(lo, len(toks) - 1)]
            x = t.rect.x0 if lo < len(toks) else t.rect.x1
            boxes[t.page].append(pymupdf.Rect(x - 1, t.rect.y0, x + 1, t.rect.y1))
        return
    for t in toks[lo:hi]:
        boxes[t.page].append(pymupdf.Rect(t.rect))


def picture(page):
    pix = page.get_pixmap(dpi=DPI)
    return Image.frombytes("RGB", (pix.width, pix.height), pix.samples)


def visual_boxes(p, q, cell=12):
    """文字が同じページどうしを絵として比べ、違う所の枠を返す(図・線・網掛け・余白の変更)。"""
    x, y = picture(p), picture(q)
    if x.size != y.size:
        return [q.rect + (10, 10, -10, -10)]
    diff = ImageChops.difference(x, y).convert("L").point(lambda v: 255 if v > 40 else 0)
    if not diff.getbbox():
        return []
    k, out = 72 / DPI, []
    for top in range(0, diff.height, cell):
        for left in range(0, diff.width, cell):
            box = diff.crop((left, top, left + cell, top + cell)).getbbox()
            if box:
                out.append(pymupdf.Rect(left + box[0], top + box[1], left + box[2], top + box[3]) * k)
    return merge(out)


def draw(doc, boxes, out, stem):
    files = []
    for n in sorted(boxes):
        page = doc[n]
        for r in merge(boxes[n]):
            page.draw_rect(r + (-3, -3, 3, 3), color=RED, width=1.4)
        name = f"{stem}-p{n + 1:02d}.png"
        page.get_pixmap(dpi=DPI).save(out / name)
        files.append((n + 1, name))
    if files:
        doc.save(out / f"{stem}.pdf", garbage=3, deflate=True)
    return files


def snippet(toks):
    s = ""
    for a, b in zip([None] + toks, toks):
        latin = a and ord(a.text[-1]) < 0x2E80 and ord(b.text[0]) < 0x2E80
        # 書体の切り替わりで分かれただけの語(ʃ など)は、空白を入れずにつなぐ
        joined = a and a.page == b.page and abs(a.rect.x1 - b.rect.x0) < 1 and abs(a.rect.y1 - b.rect.y1) < 6
        s += (" " if latin and not joined else "") + b.text
    s = s if len(s) <= 60 else s[:60] + "…"
    s = html.escape(s).replace("|", "&#124;").replace("@", "&#64;")
    return f"<code>{s}</code>" if s else "（なし）"


def compare(name, base, head, out, tmp):
    stem = name.removesuffix(".typ").replace("/", "_")
    a = compile_pdf(base, name, tmp / f"{stem}-a.pdf")
    b = compile_pdf(head, name, tmp / f"{stem}-b.pdf")
    pdf = name.removesuffix(".typ") + ".pdf"
    if a is None or b is None:
        return [f"### {pdf}", "", "新しい文書。比べる前の版がない。" if a is None else "この PR で消えた文書。", ""]
    ta, tb = tokens(a), tokens(b)
    hs = hunks(ta, tb)
    before, after = collections.defaultdict(list), collections.defaultdict(list)
    for a0, a1, b0, b1 in hs:
        mark(before, ta, a0, a1)
        mark(after, tb, b0, b1)

    pa, pb = collections.defaultdict(list), collections.defaultdict(list)
    for t in ta:
        pa[t.page].append(t.key)
    for t in tb:
        pb[t.page].append(t.key)
    same = {}
    for i in range(len(a)):
        same.setdefault(tuple(pa[i]), i)
    for j in range(len(b)):
        i = same.get(tuple(pb[j]))
        if i is None or j in after or i in before:
            continue
        found = visual_boxes(a[i], b[j])
        if found:
            before[i] += [pymupdf.Rect(r) for r in found]
            after[j] += found

    fa, fb = draw(a, before, out, f"{stem}-before"), draw(b, after, out, f"{stem}-after")
    if not fa and not fb:
        return [f"### {pdf}", "", "見た目の変更なし。", ""]
    md = [f"### {pdf}", "", f"変更 {len(hs)} か所、{len(fb)} ページ（全 {len(b)} ページ）。" if hs
          else f"文字の変更なし。図・線・余白などの変更が {len(fb)} ページ。", ""]
    links = [f"[{title}の PDF（赤枠つき）]({{{{PDF}}}}/{stem}-{kind}.pdf)"
             for title, kind, files in (("変更後", "after", fb), ("変更前", "before", fa)) if files]
    md += ["**" + " ／ ".join(links) + "**", ""]
    if hs:
        md += ["<details><summary>変更の一覧</summary>", "", "| ページ | 前 | 後 |", "|---|---|---|"]
        for a0, a1, b0, b1 in hs[:MAX_LIST]:
            page = tb[min(b0, len(tb) - 1)].page + 1 if tb else "-"
            md.append(f"| {page} | {snippet(ta[a0:a1])} | {snippet(tb[b0:b1])} |")
        if len(hs) > MAX_LIST:
            md += ["", f"ほか {len(hs) - MAX_LIST} か所。"]
        md += ["", "</details>", ""]
    for title, files, opened in (("変更後", fb, " open"), ("変更前", fa, "")):
        md += [f"<details{opened}><summary>{title}（{len(files)} ページ）</summary>", ""]
        md += [f'<p>p.{n}<br><img src="{{{{IMG}}}}/{f}" width="800" alt="{title} {n}ページ"></p>' for n, f in files]
        md += ["", "</details>", ""]
    return md


def main():
    base, head, out = (pathlib.Path(p).resolve() for p in sys.argv[1:4])
    out.mkdir(parents=True, exist_ok=True)
    names = sorted({str(p.relative_to(root)) for root in (base, head) for p in root.rglob("*.typ")
                    if p.with_suffix(".pdf").exists()})
    md = ["<!-- pdf-diff -->", "## PDF の差分", "", "変わった所を赤枠で囲んだ PDF と画像。main の PDF は赤枠のないきれいな版。", ""]
    with tempfile.TemporaryDirectory() as tmp:
        for name in names:
            md += compare(name, base, head, out, pathlib.Path(tmp))
    (out / "comment.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
