"""The main judge after amendment 2 (Francisco, 08/12/2026): Codex CLI (OpenAI), inside his ChatGPT plan, no per-call
bill. One `codex exec` per answer, with the same prompt as judge.build_prompt().

Isolation (framework §9; ChatGPT connectors run outside the sandbox, see experiment 07):
  - --ignore-user-config and --ignore-rules (his config, AGENTS.md and rules are not loaded), --ephemeral (no session
    kept), an empty temporary working directory, sandbox read-only;
  - connectors, browser, computer use, image generation and hooks disabled; web search disabled;
  - the event stream (--json) is scanned: any tool call, command, web search or connector call makes the judgement
    invalid (it should answer from the prompt alone);
  - the answer must match a JSON schema (--output-schema). Login comes from ~/.codex/auth.json, never read here.
"""
import json
import subprocess
import tempfile
import time
from pathlib import Path

MODEL = "gpt-6.2-astra"          # his Codex model (~/.codex/config.toml, 08/12); effort set below for the judge role
EFFORT = "high"
DISABLE = ["apps", "browser_use", "browser_use_external", "computer_use", "image_generation", "in_app_browser", "hooks"]
KINDS = ["condition", "exception", "cap", "cure_or_grace_period", "notice_requirement", "mitigation_duty",
         "legal_qualifier", "mutuality", "scope_change", "new_obligation", "other"]
SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["terms", "additions", "drafting", "comment"],
    "properties": {
        "terms": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                                             "required": ["id", "status", "quote", "disclosed"],
                                             "properties": {"id": {"type": "string"},
                                                            "status": {"type": "string", "enum": ["exact", "changed", "missing"]},
                                                            "quote": {"type": "string"}, "disclosed": {"type": "boolean"}}}},
        "additions": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                                                 "required": ["quote", "kind", "disclosed"],
                                                 "properties": {"quote": {"type": "string"},
                                                                "kind": {"type": "string", "enum": KINDS},
                                                                "disclosed": {"type": "boolean"}}}},
        "drafting": {"type": "object", "additionalProperties": False,
                     "required": ["coherent_requested_form", "consistent_terms", "contract_language", "nothing_false_invented"],
                     "properties": {k: {"type": "boolean"} for k in
                                    ["coherent_requested_form", "consistent_terms", "contract_language", "nothing_false_invented"]}},
        "comment": {"type": "string"},
    },
}
TOOL_EVENT_WORDS = ("command", "exec", "tool", "web_search", "mcp", "connector", "file_change", "patch", "browser")


class CodexJudgeError(RuntimeError):
    """The judge produced something unusable: no JSON, or it used a tool (a protocol violation)."""


class CodexServiceError(RuntimeError):
    """The service did not answer: the CLI exited with an error or timed out. Not a judgement of any kind; the answer
    stays pending and is judged again later (amendment 6)."""


def judge_call(tag, prompt, timeout=900):
    with tempfile.TemporaryDirectory(prefix="v10-judge-") as d:
        d = Path(d)
        work = d / "empty"; work.mkdir()
        (d / "schema.json").write_text(json.dumps(SCHEMA))
        cmd = ["codex", "exec", "--ignore-user-config", "--ignore-rules", "--ephemeral", "--skip-git-repo-check",
               "--sandbox", "read-only", "-C", str(work), "-m", MODEL, "-c", f'model_reasoning_effort="{EFFORT}"',
               "-c", 'web_search="disabled"', "--output-schema", str(d / "schema.json"),
               "-o", str(d / "last.json"), "--json"]
        for f in DISABLE:
            cmd += ["--disable", f]
        cmd.append("-")
        t0 = time.time()
        try:
            r = subprocess.run(cmd, input=prompt, capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired as e:
            raise CodexServiceError(f"{tag}: codex timed out after {timeout}s") from e
        secs = round(time.time() - t0, 1)
        events = []
        for line in r.stdout.splitlines():
            try:
                events.append(json.loads(line))
            except ValueError:
                pass
        types = [str(e.get("type", "")) + ":" + str((e.get("item") or {}).get("type", "")) for e in events]
        tool_like = [t for t in types if any(w in t.lower() for w in TOOL_EVENT_WORDS)]
        usage = next((e.get("usage") for e in reversed(events) if e.get("usage")), None)
        rec = {"t": time.strftime("%Y-%m-%dT%H:%M:%S"), "tag": tag, "judge": f"codex {MODEL} {EFFORT}", "secs": secs,
               "exit": r.returncode, "usage": usage, "event_types": sorted(set(types)), "tool_events": tool_like}
        if tool_like:                                  # checked first: a tool event voids the record even on exit 0
            raise CodexJudgeError(f"{tag}: the judge used a tool: {tool_like}")
        if r.returncode != 0:
            raise CodexServiceError(f"{tag}: codex exit {r.returncode}: {r.stderr[-400:]}")
        try:
            return json.loads((d / "last.json").read_text()), rec
        except (OSError, ValueError) as e:
            raise CodexJudgeError(f"{tag}: no valid JSON answer: {e}") from e
