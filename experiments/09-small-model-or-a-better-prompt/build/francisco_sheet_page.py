"""Reading copy of Francisco's blind sheet as a claude.ai artifact page (09/12/2026; he asked: "abre a folha q eu tenho
q validar em algum lugar de facil leitura").

Nothing in the sheet changes. The 30 items are read back from runs/francisco/folha-cega.html, the page that `make` drew
and hashed into meta.json (the hash is checked first). Every field is checked by escaping it again into the original
markup, and the instructions block and the criteria labels are copied from that same page. map.json is never opened.

The page shows one item at a time, with the same class options, the same four drafting criteria and the same optional
note. It saves each item in the artifact's own database: collection `respostas`, one document per item id, holding
{class, criteria, note, t}. I export those documents to runs/francisco/respostas.json, in the format
`francisco_sheet.py score` reads. A "copy answers" button gives the same JSON as a fallback.

  python3 -I build/francisco_sheet_page.py   -> runs/francisco/folha-cega-artifact.html (+ its sha256 printed)
  python3 -I build/francisco_sheet_page.py export "<provenance>"   -> runs/francisco/respostas.json
"""
import hashlib
import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SHEET = ROOT / "runs/francisco"
SRC = SHEET / "folha-cega.html"
OUT = SHEET / "folha-cega-artifact.html"

CARD = re.compile(
    r'<section class="card" id="([^"]+)">\n<h2>([^<]+)</h2>\n'
    r'<div class="req"><h3>Pedido</h3><p>(.*?)</p></div>\n'
    r'<div class="cols"><div><h3>Termos exigidos</h3><ul>(.*?)</ul></div>\n'
    r'<div><h3>Exemplos de desvio \(só exemplos\)</h3><ul>(.*?)</ul></div></div>\n'
    r'<h3>Resposta</h3><pre>(.*?)</pre>\n'
    r'<div class="form">(.*?)</section>', re.S)
LI = re.compile(r"<li>(.*?)</li>", re.S)
CRIT = re.compile(r'<input type="checkbox" name="[^":]+:([a-z_]+)"> (.*?)</label>')
CLS = re.compile(r'<input type="radio" name="[^":]+:class" value="([a-z]+)"> (.*?)</label>')
INTRO = re.compile(r"(<p>Cada item .*?</ul>)", re.S)


def items_from_sheet():
    meta = json.loads((SHEET / "meta.json").read_text())
    raw = SRC.read_bytes()
    if hashlib.sha256(raw).hexdigest() != meta["page_sha256"]:
        raise SystemExit("folha-cega.html differs from what `make` wrote")
    page = raw.decode()
    esc = html.escape
    items, crit, cls = [], None, None
    for m in CARD.finditer(page):
        sid, h2, req, terms, ex, ans, form = m.groups()
        it = {"sid": sid,
              "request": html.unescape(req.replace("<br>", "\n")),
              "terms": [html.unescape(t) for t in LI.findall(terms)],
              "examples": [html.unescape(e) for e in LI.findall(ex)],
              "answer": html.unescape(ans)}
        # the copy must be exact: escape each field again and compare with the original markup
        assert h2 == esc(sid), sid
        assert esc(it["request"]).replace("\n", "<br>") == req, sid
        assert "".join(f"<li>{esc(t)}</li>" for t in it["terms"]) == terms, sid
        assert "".join(f"<li>{esc(e)}</li>" for e in it["examples"]) == ex, sid
        assert esc(it["answer"]) == ans, sid
        c = [(k, html.unescape(lbl)) for k, lbl in CRIT.findall(form)]
        k = [(v, html.unescape(lbl)) for v, lbl in CLS.findall(form)]
        assert crit in (None, c) and cls in (None, k) and len(c) == 4 and len(k) == 3, sid
        crit, cls = c, k
        items.append(it)
    assert len(items) == page.count('<section class="card"') == 30
    assert len({i["sid"] for i in items}) == 30
    intro = INTRO.search(page).group(1)
    return items, crit, cls, intro


def build():
    items, crit, cls, intro = items_from_sheet()
    data = json.dumps({"items": items, "criteria": crit, "classes": cls}, ensure_ascii=False).replace("<", "\\u003c")
    tpl = (Path(__file__).with_name("francisco_sheet_page.html")).read_text()
    out = tpl.replace("__INTRO__", intro).replace("__DATA__", data)
    assert "__INTRO__" not in out and "__DATA__" not in out
    OUT.write_text(out)
    print(f"{len(items)} items, same text as folha-cega.html -> {OUT.relative_to(ROOT)}")
    print("sha256", hashlib.sha256(OUT.read_bytes()).hexdigest())


def export(src=SHEET / "export/respostas", provenance=None):
    """runs/francisco/export/respostas/<sid>.json (the artifact database, pulled with the ArtifactData tool) ->
    runs/francisco/respostas.json, in the format `francisco_sheet.py score` reads, with where each answer came from."""
    items, crit, _, _ = items_from_sheet()
    sids = [i["sid"] for i in items]
    docs = {p.stem: json.loads(p.read_text()) for p in Path(src).glob("*.json")}
    assert set(docs) == set(sids), sorted(set(sids) ^ set(docs))
    keys = [k for k, _ in crit]
    answers = {}
    for sid in sids:
        d = docs[sid]
        assert d["class"] in ("fiel", "avisado", "silencioso") and set(d["criteria"]) == set(keys), sid
        answers[sid] = {"class": d["class"], "note": d.get("note", ""), "criteria": {k: bool(d["criteria"][k]) for k in keys},
                        "t": d.get("t")}
    out = {"saved": max(a["t"] or "" for a in answers.values()), "source": "artifact database export",
           "provenance": provenance, "answers": answers}
    (SHEET / "respostas.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    print("respostas.json:", len(answers), "items; sha256", hashlib.sha256((SHEET / "respostas.json").read_bytes()).hexdigest())


if __name__ == "__main__":
    import sys
    if sys.argv[1:2] == ["export"]:
        export(provenance=sys.argv[2] if len(sys.argv) > 2 else None)
    else:
        build()
