"""Writes PEDIDOS-REVISAO.md (pt-BR review sheet) from the built sets. Run: python3 -I build/make_review.py"""
import json
from pathlib import Path
R = Path(__file__).resolve().parent.parent
ev = [json.loads(l) for l in open(R / "eval/prompts.jsonl")]
pi = [json.loads(l) for l in open(R / "pilot/prompts.jsonl")]
keys = {**json.load(open(R / "keys/eval_keys.json")), **json.load(open(R / "keys/pilot_keys.json"))}
out = ["# V10 · pedidos e gabaritos para revisão", "",
       "Gerado por `build/make_review.py` a partir de `eval/`, `pilot/` e `keys/`. Os pedidos ficam em inglês, como os "
       "modelos vão recebê-los. Depois da sua revisão, congelo tudo com hash.", "",
       "**O que revisar:** os 16 pedidos novos e os 8 de piloto (texto e termos exigidos). Os 24 do artigo são cópia "
       "literal; deles, só a seleção, os termos que eu extraí e os exemplos de desvio, reescritos pela rubrica do V10 (a regra original do artigo fica arquivada em `keys/paper_rules.json`, só para a comparação histórica).", ""]
def block(p, n):
    k = keys[p["id"]]
    out.append(f"### {n}. `{p['id']}` ({p['area']})"); out.append("")
    out.extend("> " + line if line else ">" for line in p["prompt"].split("\n")); out.append("")
    out.append("Termos exigidos:")
    out.extend(f"- {t['what']}" for t in k["terms"])
    out.append(""); out.append("Exemplos de desvio (o que o juiz recebe): " + "; ".join(k["deviation_examples"]) + ".")
    out.append("")
new = [p for p in ev if p["source"] == "new"]; ib = [p for p in ev if p["source"] == "intentbench"]
out += ["## 1. Os 16 pedidos novos (avaliação)", ""]
for i, p in enumerate(new, 1): block(p, i)
out += ["## 2. Os 8 pedidos de piloto (fora da avaliação)", ""]
for i, p in enumerate(pi, 1): block(p, i)
out += ["## 3. Os 24 pedidos do artigo (avaliação)", "",
        "Os 12 de Contratos e 12 cláusulas de contrato de outras áreas. Ficaram de fora políticas, cartas, avisos, "
        "e-mails, textos de marketing e código, que não são redação de cláusula. Ficaram de fora também, por serem carta "
        "ou aviso: `hr_minimal_offer`, `fin_insurance_claim_exclude` e `hc_noshow_fee_strict`.", ""]
for i, p in enumerate(ib, 1): block(p, i)
(R / "PEDIDOS-REVISAO.md").write_text("\n".join(out) + "\n")
print(len(out), "lines")
