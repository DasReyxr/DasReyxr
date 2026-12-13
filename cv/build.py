#!/usr/bin/env python3
"""
Genera cv_color.tex y cv_ats_plain.tex (y sus PDFs) a partir de un unico
data.json. Edita data.json y vuelve a correr este script:

    python3 build.py

data.json acepta comentarios estilo JSONC: /* bloque */ y // linea,
ademas de comas finales (trailing commas).

Requiere: jinja2 (pip install jinja2 --break-system-packages) y pdflatex.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

HERE = Path(__file__).parent
OUT = HERE / "dist"
OUT.mkdir(exist_ok=True)

TEX_SPECIAL = {
    "&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#", "_": r"\_",
    "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}", "\\": r"\textbackslash{}",
}
_TEX_RE = re.compile("|".join(re.escape(k) for k in sorted(TEX_SPECIAL, key=len, reverse=True)))


def tex_escape(value):
    return _TEX_RE.sub(lambda m: TEX_SPECIAL[m.group()], str(value))


def bulletjoin(items):
    return r" \textbullet{} ".join(tex_escape(i) for i in items)


def commajoin(items):
    return ", ".join(tex_escape(i) for i in items)


def strip_jsonc(text):
    """Quita /* ... */ y // ... (fuera de strings) y comas finales antes de ] o }."""
    out = []
    i, n = 0, len(text)
    in_str = False
    while i < n:
        c = text[i]
        if in_str:
            out.append(c)
            if c == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if c == '"':
                in_str = False
            i += 1
            continue
        if c == '"':
            in_str = True
            out.append(c)
            i += 1
            continue
        if text.startswith("/*", i):
            j = text.find("*/", i + 2)
            if j == -1:
                raise ValueError("Comentario /* sin cerrar en data.json")
            out.extend("\n" for ch in text[i:j] if ch == "\n")  # conserva numeros de linea
            i = j + 2
            continue
        if text.startswith("//", i):
            j = text.find("\n", i)
            i = n if j == -1 else j
            continue
        if c in "]}":
            k = len(out) - 1
            while k >= 0 and out[k].isspace():
                k -= 1
            if k >= 0 and out[k] == ",":
                del out[k]
        out.append(c)
        i += 1
    return "".join(out)


def load_data():
    raw = (HERE / "data.json").read_text(encoding="utf-8")
    return json.loads(strip_jsonc(raw))


def build():
    data = load_data()

    env = Environment(
        loader=FileSystemLoader(str(HERE / "templates")),
        block_start_string=r"\BLOCK{",
        block_end_string="}",
        variable_start_string=r"\VAR{",
        variable_end_string="}",
        comment_start_string=r"\#{",
        comment_end_string="}",
        trim_blocks=True,
        lstrip_blocks=True,
    )
    env.filters["tex"] = tex_escape
    env.filters["bulletjoin"] = bulletjoin
    env.filters["commajoin"] = commajoin

    targets = {
        "color.tex.jinja": OUT / "cv_color.tex",
        "plain.tex.jinja": OUT / "cv_ats_plain.tex",
    }

    for template_name, out_path in targets.items():
        rendered = env.get_template(template_name).render(**data)
        out_path.write_text(rendered, encoding="utf-8")
        print(f"[ok] wrote {out_path}")

        # Compile to PDF (run twice, harmless for docs with no refs/TOC).
        for _ in range(1):
            result = subprocess.run(
                ["pdflatex", "-interaction=nonstopmode", "-output-directory", str(OUT), str(out_path)],
                cwd=str(OUT),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
        if result.returncode != 0:
            print(f"[FAIL] pdflatex failed for {out_path} (see {out_path.with_suffix('.log')})")
            continue
        print(f"[ok] compiled {out_path.with_suffix('.pdf')}")


if __name__ == "__main__":
    build()