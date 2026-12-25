"""Build the website: each file of pages/ inside the layout, into public/.

    python3 site/make.py

Only the standard library.  A page starts with lines of ``key: value``
(title, summary, nav, lang) and a blank line; the rest is its HTML.
"""

from __future__ import annotations

import shutil
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "public"
NAV = {
    "en": [("play", "Play"), ("create", "Make a game"), ("tui", "The interface"),
           ("benchmark", "Test a model")],
    "es": [("es/jugar", "Jugar"), ("create", "Crear un juego"), ("tui", "La interfaz"),
           ("benchmark", "Probar un modelo")],
}
OTHER = {"en": ("es/", "Español"), "es": ("", "English")}
FOOT = {
    "en": "Fortress Engine is free software (GPLv3). The games belong to their authors.",
    "es": "Fortress Engine es software libre (GPLv3). Los juegos pertenecen a sus autores.",
}
LAYOUT = """<!doctype html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} · Fortress</title>
<meta name="description" content="{summary}">
<meta property="og:title" content="{title} · Fortress">
<meta property="og:description" content="{summary}">
<meta property="og:image" content="/img/fortaleza.png">
<link rel="stylesheet" href="/style.css">
</head>
<body>
<header class="top">
  <a class="brand" href="/{home}">F&nbsp;O&nbsp;R&nbsp;T&nbsp;R&nbsp;E&nbsp;S&nbsp;S</a>
  <nav>{nav}<a class="lang" href="/{other_href}">{other_name}</a></nav>
</header>
<main>
{body}
</main>
<footer>
  <p>{foot}</p>
  <p><a href="https://github.com/efirvida/fortress-engine">Engine</a> ·
     <a href="https://github.com/efirvida/fortress-tui">Interface</a> ·
     <a href="https://github.com/efirvida/fortress-games">Games</a></p>
</footer>
</body>
</html>
"""


def build() -> list[str]:
    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir()
    shutil.copy(HERE / "style.css", OUT / "style.css")
    shutil.copytree(HERE / "img", OUT / "img")
    made = []
    for source in sorted((HERE / "pages").rglob("*.html")):
        head, _, body = source.read_text(encoding="utf-8").partition("\n\n")
        told = dict(line.split(": ", 1) for line in head.splitlines())
        lang = told.get("lang", "en")
        name = source.relative_to(HERE / "pages").with_suffix("").as_posix()
        other_href, other_name = OTHER[lang]
        page = LAYOUT.format(
            lang=lang,
            title=escape(told["title"]),
            summary=escape(told["summary"]),
            home="es/" if lang == "es" else "",
            nav="".join(
                f'<a href="/{href}"{" class=here" if href == name else ""}>{label}</a>'
                for href, label in NAV[lang]
            ),
            other_href=other_href,
            other_name=other_name,
            foot=FOOT[lang],
            body=body,
        )
        target = OUT / f"{name}.html"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(page, encoding="utf-8")
        made.append(name)
    return made


if __name__ == "__main__":
    print("\n".join(build()))
