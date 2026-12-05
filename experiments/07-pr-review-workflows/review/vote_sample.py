#!/usr/bin/env python3
"""V8: a fixed, blind sample of the judge's votes for Francisco to check (01/12), drawn with a seed BEFORE unblinding.
6 detection votes (3 yes, 2 no, 1 partial) and 6 noise votes (2 confirmed, 2 maintenance, 2 inconclusive). No method
name appears; review ids are the blind R-numbers. Writes judge/vote-check.md and judge/vote-check.json."""
import json, pathlib, random, re, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from judge import excerpt, known_defect, numbered      # noqa: E402
from snap import WORK                                  # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent
import paths  # public copy (05/12): reads the run's directory: review/ (the archived run) unless V08_RUN_DIR is set
J = paths.JUDGE
SEED = 20261201
REP, DET, NOI, CL = (json.load(open(J / f)) for f in ("reports.json", "detect.json", "noise.json", "claims.json"))
rng = random.Random(SEED)


def pick(pool, n):
    pool = sorted(pool)
    return sorted(rng.sample(pool, min(n, len(pool))))


det_pick = []
for verdict, n in (("yes", 3), ("no", 2), ("partial", 1)):
    det_pick += pick([r for r, v in DET.items() if v["verdict"] == verdict], n)
noi_pick = []
for verdict, n in (("confirmed", 2), ("maintenance", 2), ("inconclusive", 2)):
    noi_pick += pick([k for k, v in NOI.items() if v["verdict"] == verdict], n)
json.dump({"seed": SEED, "detect": det_pick, "noise": noi_pick}, open(J / "vote-check.json", "w"), indent=1)

L = ["# V8 · conferência de votos do juiz (amostra fixa, às cegas)", "",
     f"Sorteio com semente {SEED}, feito antes de abrir a chave. Nenhum método aparece aqui. Para cada voto: concordo ou",
     "discordo, e por quê, se discordar. Basta responder com o número do item.", ""]
L += ["## Detecção: o revisor achou o bug conhecido?", ""]
for i, rid in enumerate(det_pick, 1):
    case = REP[rid]["case"]; v = DET[rid]
    L += [f"### D{i} · {case} · voto do juiz: **{v['verdict']}** (alegações {v['claim_ids'] or '—'})", "",
          "**Bug conhecido:**", "", known_defect(case).strip(), "",
          f"**Motivo do juiz:** {v['reason']}", "",
          "**Problemas que o revisor apontou** (lista neutra):", ""]
    claims = CL.get(rid, [])
    L += [f"{j}. `{c.get('location', '')}` {c.get('claim', '')}" for j, c in enumerate(claims, 1)] or ["(nenhum)"]
    L += [""]
L += ["## Ruído: a alegação procede?", ""]
for i, k in enumerate(noi_pick, 1):
    rid, n = k.split("#"); n = int(n)
    case = REP[rid]["case"]; c = CL[rid][n - 1]; v = NOI[k]
    title = (WORK / "snapshots" / case / "pr.md").read_text().splitlines()[0].lstrip("# ").strip()
    ex = excerpt(case, c.get("location", ""))
    loc = re.match(r"\s*[^\s:]+:?L?(\d+)?", c.get("location", "") or "")
    lines = ex.splitlines()
    if loc and loc.group(1) and len(lines) > 1:            # show ~12 lines around the cited line, not the whole excerpt
        a = int(loc.group(1))
        keep = [ln for ln in lines[1:] if ln.strip() and ln.split()[0].isdigit() and abs(int(ln.split()[0]) - a) <= 6]
        ex = lines[0] + "\n" + "\n".join(keep)
    L += [f"### N{i} · {case} · voto do juiz: **{v['verdict']}**", "", f"PR: {title}", "",
          f"**Alegação** (`{c.get('location', '')}`): {c.get('claim', '')}",
          f"Gatilho: {c.get('trigger', '') or '—'} · Consequência: {c.get('consequence', '') or '—'}", "",
          f"**Motivo do juiz:** {v['reason']}", "", "```", ex[:2500], "```", ""]
(J / "vote-check.md").write_text("\n".join(L) + "\n")
print("detect:", det_pick, "noise:", noi_pick)
