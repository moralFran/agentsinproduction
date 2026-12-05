#!/usr/bin/env python3
"""V8 analysis after judging (01/12): unblinds the judge's votes and applies the frozen reading rule of the protocol
(criteria.md, "Reading rule" and "Known-bug detection"; in the private copy this pointed to the script's protocol):
  - detection: "yes" only (partial reported apart), paired over the 14 bug cases; five comparisons: A, B, C vs P; C vs A;
    B vs A. A difference is declared only if the exact two-sided sign test on the discordant pairs gives p <= 0.10;
    otherwise "we didn't detect a difference on these PRs". No correction for multiple comparisons (said as a limit).
  - Codex (block 2) is descriptive: same answer key and noise measure, but the model changes too.
  - noise: refuted + inconclusive claims (sampled K=2 per review on bug cases; all claims on the 4 controls, i.e. PRs with
    no known fix, not "clean" PRs), per review
    and per method; "noisier" only with twice as many or more and at least 2 more per review. Maintenance apart.
  - cost and time per review, read after quality.
Writes judge/results.json and judge/results.md. Reads only; never calls a model.
"""
import json, math, pathlib, statistics as st

HERE = pathlib.Path(__file__).resolve().parent
import paths  # public copy (05/12): reads the run's directory: review/ (the archived run) unless V08_RUN_DIR is set
J = paths.JUDGE
S = json.load(open(HERE.parent / "cases" / "sample.json"))
KEY, DET, NOI, CL = (json.load(open(J / f)) for f in ("key.json", "detect.json", "noise.json", "claims.json"))
METHODS = ["P", "A", "B", "C", "codex"]
NAMES = {"P": "Plain", "A": "Generalist", "B": "Specialists", "C": "Ready-made skill", "codex": "Codex CLI review"}
PAIRS = [("A", "P"), ("B", "P"), ("C", "P"), ("C", "A"), ("B", "A")]

rid_of = {(v["case"], v["condition"]): rid for rid, v in KEY.items()}


def sign_p(a, b):
    """Exact two-sided sign test on discordant pairs: a wins for the first, b for the second."""
    n, k = a + b, min(a, b)
    if n == 0:
        return 1.0
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n)


det = {m: {} for m in METHODS}
for case in S["bug_cases"]:
    for m in METHODS:
        det[m][case] = DET[rid_of[(case, m)]]["verdict"]

comparisons = []
for x, y in PAIRS:
    xw = sum(1 for c in S["bug_cases"] if det[x][c] == "yes" and det[y][c] != "yes")
    yw = sum(1 for c in S["bug_cases"] if det[y][c] == "yes" and det[x][c] != "yes")
    p = sign_p(xw, yw)
    comparisons.append({"pair": f"{x} vs {y}", "only_first": xw, "only_second": yw, "p": round(p, 4),
                        "verdict": (f"difference detected ({x} more)" if xw > yw else f"difference detected ({y} more)")
                        if p <= 0.10 else "we didn't detect a difference on these PRs"})

noise = {m: {"reviews": 0, "judged": 0, "refuted": 0, "inconclusive": 0, "confirmed": 0, "maintenance": 0,
             "ctl_claims": 0, "ctl_alarms": 0, "ctl_confirmed": 0, "ctl_maintenance": 0} for m in METHODS}
per_review_alarms = {m: [] for m in METHODS}
for rid, v in KEY.items():
    m, ctl = v["condition"], v["case"] in S["controls"]
    votes = [NOI[k]["verdict"] for k in NOI if k.split("#")[0] == rid]
    noise[m]["reviews"] += 1; noise[m]["judged"] += len(votes)
    for vv in votes:
        noise[m][vv] = noise[m].get(vv, 0) + 1
    alarms = sum(1 for vv in votes if vv in ("refuted", "inconclusive"))
    per_review_alarms[m].append(alarms)
    if ctl:
        noise[m]["ctl_claims"] += len(CL.get(rid, []))
        noise[m]["ctl_alarms"] += alarms
        noise[m]["ctl_confirmed"] += sum(1 for vv in votes if vv == "confirmed")
        noise[m]["ctl_maintenance"] += sum(1 for vv in votes if vv == "maintenance")
for m in METHODS:
    noise[m]["claims_per_review"] = round(sum(len(CL.get(r, [])) for r, v in KEY.items() if v["condition"] == m) / noise[m]["reviews"], 2)
    noise[m]["alarms_per_review"] = round(st.mean(per_review_alarms[m]), 2)


def final_run(case, m):
    if m == "codex":
        c = json.load(open(paths.CODEX_RUNS / f"{case}.json"))
        return {"usd": None, "secs": c["secs"]}
    att = sorted(paths.RUNS.glob(f"{case}__{m}__r1__a*.json"), key=lambda p: int(p.stem.rsplit("__a", 1)[1]))
    good = [json.load(open(p)) for p in att]
    good = [g for g in good if g.get("stop") not in ("infra_error", "account_refused")]
    return good[-1]


cost = {}
for m in METHODS:
    runs = [final_run(c, m) for c in S["bug_cases"] + S["controls"]]
    secs = [r["secs"] for r in runs]
    usd = [r["usd"] for r in runs if r["usd"] is not None]
    cost[m] = {"usd_total": round(sum(usd), 2) if usd else None, "usd_median": round(st.median(usd), 3) if usd else None,
               "secs_median": round(st.median(secs)), "secs_max": round(max(secs))}

res = {"detection": {m: {"yes": sum(v == "yes" for v in det[m].values()), "partial": sum(v == "partial" for v in det[m].values()),
                         "no": sum(v == "no" for v in det[m].values()), "per_case": det[m]} for m in METHODS},
       "comparisons": comparisons, "noise": noise, "cost": cost, "n_bug_cases": len(S["bug_cases"]),
       "n_controls": len(S["controls"])}
json.dump(res, open(J / "results.json", "w"), indent=1)

L = ["# V8 · resultados (desblindados em 01/12, regra congelada)", "",
     f"Detecção do bug conhecido, {len(S['bug_cases'])} PRs com bug ('yes' conta; 'partial' à parte):", "",
     "| Método | Achou | Parcial | Não achou |", "|---|---|---|---|"]
for m in METHODS:
    d = res["detection"][m]; L.append(f"| {NAMES[m]} | {d['yes']} | {d['partial']} | {d['no']} |")
L += ["", "Por PR:", "", "| PR | " + " | ".join(NAMES[m] for m in METHODS) + " |", "|---" * (len(METHODS) + 1) + "|"]
sym = {"yes": "✓", "partial": "½", "no": "✗"}
for c in S["bug_cases"]:
    L.append(f"| {c} | " + " | ".join(sym[det[m][c]] for m in METHODS) + " |")
L += ["", "Comparações pareadas (teste do sinal exato, bilateral, p ≤ 0,10; sem correção para múltiplas):", "",
      "| Par | Só o primeiro achou | Só o segundo achou | p | Leitura |", "|---|---|---|---|---|"]
for c in comparisons:
    L.append(f"| {c['pair']} | {c['only_first']} | {c['only_second']} | {c['p']} | {c['verdict']} |")
L += ["", "Ruído (refutadas + inconclusivas; amostra de 2 alegações por revisão nas PRs com bug, todas nos 4 controles, que são PRs sem correção conhecida, não PRs sem bug):", "",
      "| Método | Alegações por revisão | Julgadas | Confirmadas | Manutenção | Inconclusivas | Refutadas | Alarmes por revisão | Controles: alegações / alarmes / confirmadas |",
      "|---|---|---|---|---|---|---|---|---|"]
for m in METHODS:
    n = noise[m]
    L.append(f"| {NAMES[m]} | {n['claims_per_review']} | {n['judged']} | {n['confirmed']} | {n['maintenance']} | "
             f"{n['inconclusive']} | {n['refuted']} | {n['alarms_per_review']} | {n['ctl_claims']} / {n['ctl_alarms']} / {n['ctl_confirmed']} |")
L += ["", "Custo e tempo por revisão (18 PRs; o Codex roda no plano ChatGPT, sem custo de API medido):", "",
      "| Método | US$ total | US$ mediana | Tempo mediano | Tempo máximo |", "|---|---|---|---|---|"]
for m in METHODS:
    c = cost[m]
    L.append(f"| {NAMES[m]} | {c['usd_total'] if c['usd_total'] is not None else '—'} | "
             f"{c['usd_median'] if c['usd_median'] is not None else '—'} | {c['secs_median']} s | {c['secs_max']} s |")
AUD = J / "noise-audit.json"
if AUD.exists():                                   # post-unblinding audit of the inconclusive votes (01/12)
    aud = json.load(open(AUD))
    L += ["", "Auditoria **depois de abrir a chave** dos votos inconclusivos, com contexto ampliado (diff inteiro e os arquivos "
          "dos locais citados, cada um até 120 mil caracteres e 300 mil no total, o que cortou 10 dos 32 pacotes; `audit_inconclusive.py`). Os votos originais continuam valendo na tabela acima:", "",
          "| Método | Inconclusivos | → confirmados | → manutenção | → refutados | → continuam inconclusivos | Alarmes por revisão depois da auditoria |",
          "|---|---|---|---|---|---|---|"]
    res["noise_audit"] = {}
    for m in METHODS:
        ks = [k for k in aud if KEY[k.split("#")[0]]["condition"] == m]
        cnt = {v: sum(1 for k in ks if aud[k]["verdict"] == v) for v in ("confirmed", "maintenance", "refuted", "inconclusive")}
        after = round((noise[m]["refuted"] + cnt["refuted"] + cnt["inconclusive"]) / noise[m]["reviews"], 2)
        res["noise_audit"][m] = {"audited": len(ks), **cnt, "alarms_per_review_after": after}
        L.append(f"| {NAMES[m]} | {len(ks)} | {cnt['confirmed']} | {cnt['maintenance']} | {cnt['refuted']} | "
                 f"{cnt['inconclusive']} | {after} |")
    json.dump(res, open(J / "results.json", "w"), indent=1)
(J / "results.md").write_text("\n".join(L) + "\n")
print("\n".join(L))
