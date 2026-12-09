"""Offline checks of run_local.py (no model is loaded):
  - C, CR and D never see a key, a signal or the checklist: their messages hold only the rule (CR) and the request;
  - the only place that opens keys/ is mode T (training requests), through train_filter, imported inside run_T;
  - the CR rule is byte for byte the B rule of run_api.py (and so the appendix);
  - mode T puts every required term and every forbidden item in the prompt.
"""
import ast
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
ROOT = Path(__file__).resolve().parent.parent
import run_local  # noqa: E402

src = (ROOT / "harness/run_local.py").read_text()
tree = ast.parse(src)
top_imports = [n for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom))]
assert not any("train_filter" in ast.dump(n) for n in top_imports), "train_filter imported at module level"
run_T = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "run_T")
other = [n for n in tree.body if not (isinstance(n, ast.FunctionDef) and n.name == "run_T")
         and not (isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant))]          # the docstring may name keys/
assert not any("keys" in ast.unparse(n) for n in other), "keys/ outside run_T"
assert "train_filter" in ast.unparse(run_T)

api = ast.parse((ROOT / "harness/run_api.py").read_text())
api_rule = next(ast.literal_eval(n.value) for n in api.body
                if isinstance(n, ast.Assign) and any(getattr(t, "id", "") == "RULE" for t in n.targets))
assert run_local.RULE == api_rule

req = json.loads(open(ROOT / "train/requests.jsonl").readline())
for arm, n_sys in (("C", 0), ("D", 0), ("CR", 1)):
    m = run_local.messages(arm, req["prompt"])
    assert [x["role"] for x in m] == ["system"] * n_sys + ["user"], arm
    assert m[-1]["content"] == req["prompt"], arm
    assert "Checklist" not in json.dumps(m), arm
t = run_local.messages("T", None, req)
assert t[0]["content"] == api_rule and t[1]["content"].startswith(req["prompt"])
assert all(x["what"] in t[1]["content"] for x in req["terms"]) and all(f in t[1]["content"] for f in req["forbid"])
assert not any(s in t[1]["content"] for x in req["terms"] for s in x["signals"] if "\\" in s), "signals leaked into T"
print("run_local isolation checks passed")
