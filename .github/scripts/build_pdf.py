"""リポジトリの PDF を .typ から作り直す。見た目が今の PDF と同じなら書き換えない。

使い方: リポジトリの一番上で python3 .github/scripts/build_pdf.py
"""

import pathlib
import shutil
import tempfile

import pymupdf

from pdf_diff import compile_pdf, picture


def same(a, b):
    return len(a) == len(b) and all(
        p.get_text() == q.get_text() and picture(p).tobytes() == picture(q).tobytes() for p, q in zip(a, b))


root = pathlib.Path.cwd()
for typ in sorted(root.rglob("*.typ")):
    pdf = typ.with_suffix(".pdf")
    if not pdf.exists():
        continue
    with tempfile.TemporaryDirectory() as tmp:
        new = pathlib.Path(tmp, "new.pdf")
        if same(compile_pdf(root, str(typ.relative_to(root)), new), pymupdf.open(pdf)):
            print(f"{pdf.name}: 変更なし")
        else:
            shutil.copyfile(new, pdf)
            print(f"{pdf.name}: 作り直した")
