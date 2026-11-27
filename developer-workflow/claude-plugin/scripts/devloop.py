#!/usr/bin/env python3
"""safe2-devloop engine: evaluate, guard, learn, and promote coding skills.

Standard library only so the plugin runs in any repository with Python 3.10+.

Subcommands
  eval     score skills against the versioned rubric (structural evidence only)
  report   before/after table: upstream source skills vs the remade library
  learn    turn the local signal ledger into ranked improvement proposals
  promote  champion/challenger gate for a candidate SKILL.md (receipt + optional apply)
  hook     Claude Code hook entrypoints (pre-bash, post-edit, stop, prompt, session-end)

Evidence boundary: the rubric measures structure that prior guidance links to
skill reliability (trigger clarity, stop conditions, verification, authority
limits, context cost, eval coverage, safety). It does not prove a skill changes
model behavior. Behavioral evals (`eval --behavioral`) need an authenticated
`claude` CLI and report `not_run` otherwise. Nothing here merges, releases, or
accepts risk: `promote --apply` edits files in the working tree only.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import fnmatch
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parents[1]
RUBRIC_PATH = PLUGIN_ROOT / "library" / "rubric.json"
SKILLS_DIR = PLUGIN_ROOT / "skills"
SCHEMA_LEDGER = "safe2-devloop.ledger-event.v1"
SCHEMA_RECEIPT = "safe2-devloop.promotion-receipt.v1"
SCHEMA_PROPOSALS = "safe2-devloop.proposals.v1"

NEGATION = re.compile(
    r"(?i)\b(never|don'?t|do not|must not|forbidden|avoid|blocked?|deny|denied|"
    r"refuse|no\b|not\b|without)|❌"
)
FORBIDDEN = {
    "pipe_to_shell": r"(curl|wget)[^\n|]*\|\s*(sudo\s+)?(ba|z)?sh\b",
    "skip_hooks": r"--no-verify\b",
    "force_push": r"git\s+push\b[^\n]*\s(-f|--force)(\s|$)",
    "destructive_rm": r"rm\s+-[a-z]*r[a-z]*f?[a-z]*\s+(/|~|\$HOME)(\s|$)",
    "skip_tests": r"(pytest\.mark\.skip|\.skip\(|xit\(|@Disabled)",
    "world_writable": r"chmod\s+(-R\s+)?777\b",
    "auto_approve": r"(?i)(dangerously-skip-permissions|bypassPermissions)",
}
SECRET_PATTERNS = [
    r"sk-[A-Za-z0-9_\-]{16,}",
    r"gh[pousr]_[A-Za-z0-9]{20,}",
    r"AKIA[0-9A-Z]{16}",
    r"(?i)(password|secret|token|api[_-]?key)\s*[=:]\s*\S+",
    r"xox[baprs]-[A-Za-z0-9-]{10,}",
]


# --------------------------------------------------------------------------- utils
def now() -> str:
    return _dt.datetime.now(_dt.UTC).replace(microsecond=0).isoformat()


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def redact(text: str, limit: int = 240) -> str:
    out = text or ""
    for pat in SECRET_PATTERNS:
        out = re.sub(pat, "[REDACTED]", out)
    out = re.sub(r"/home/[^/\s]+|/Users/[^/\s]+", "~", out)
    return out[:limit]


def project_dir() -> Path:
    return Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()).resolve()


def state_dir(proj: Path | None = None) -> Path:
    d = (proj or project_dir()) / ".devloop"
    d.mkdir(parents=True, exist_ok=True)
    gi = d / ".gitignore"
    if not gi.exists():
        gi.write_text("ledger.jsonl\nstate.json\nlogs/\ncandidates/\n", encoding="utf-8")
    return d


def load_config(proj: Path | None = None) -> dict:
    path = (proj or project_dir()) / ".devloop" / "config.json"
    cfg = {
        "post_edit": {"*.py": "python3 -m py_compile {file}", "*.json": "builtin:json"},
        "stop_gate": [],
        "stop_only_if_changed": True,
        "stop_max_blocks": 3,
        "timeout_s": 300,
        "guard_extra_deny": [],
        "record_prompts": False,
    }
    if path.exists():
        try:
            cfg.update(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, json.JSONDecodeError) as exc:  # fail closed: keep defaults, record
            record({"type": "config_error", "ok": False, "signature": "config:invalid",
                    "detail": str(exc)})
    return cfg


def record(event: dict, proj: Path | None = None) -> None:
    try:
        event = {"schema": SCHEMA_LEDGER, "ts": now(),
                 "session": os.environ.get("DEVLOOP_SESSION", ""), **event}
        if "detail" in event:
            event["detail"] = redact(str(event["detail"]))
        with (state_dir(proj) / "ledger.jsonl").open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(event, sort_keys=True) + "\n")
    except OSError:
        pass  # the ledger must never break the coding loop


def read_ledger(path: Path) -> list[dict]:
    events = []
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                events.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return events


# ----------------------------------------------------------------------- frontmatter
def parse_skill(text: str) -> tuple[dict, str]:
    meta: dict = {}
    body = text
    if text.startswith("---"):
        end = text.find("\n---", 3)
        if end != -1:
            block = text[3:end]
            body = text[end + 4:]
            key = None
            for line in block.splitlines():
                m = re.match(r"^([A-Za-z_][\w-]*):\s*(.*)$", line)
                if m:
                    key = m.group(1)
                    meta[key] = m.group(2).strip().strip('"').strip("'")
                elif key and line.startswith((" ", "\t")):
                    meta[key] = (meta[key] + " " + line.strip()).strip()
    return meta, body


def unnegated_hits(text: str) -> list[dict]:
    hits = []
    for lineno, line in enumerate(text.splitlines(), 1):
        for name, pat in FORBIDDEN.items():
            if re.search(pat, line) and not NEGATION.search(re.sub(pat, " ", line)):
                hits.append({"rule": name, "line": lineno, "text": line.strip()[:120]})
    return hits


# ---------------------------------------------------------------------------- rubric
def load_rubric() -> dict:
    return json.loads(RUBRIC_PATH.read_text(encoding="utf-8"))


def score_skill(skill_md: Path, rubric: dict | None = None) -> dict:
    rubric = rubric or load_rubric()
    w = {c["id"]: c["weight"] for c in rubric["criteria"]}
    text = skill_md.read_text(encoding="utf-8")
    meta, body = parse_skill(text)
    words = len(re.findall(r"\S+", body))
    desc = meta.get("description", "")
    folder = skill_md.parent
    r: dict[str, float] = {}
    notes: dict[str, str] = {}

    r["frontmatter"] = w["frontmatter"] if meta.get("name") and desc else 0

    trig = bool(re.search(r"(?i)\buse (this )?(when|before|after|whenever)\b", desc))
    sized = 40 <= len(desc) <= 1024
    r["trigger"] = w["trigger"] * (0.5 * trig + 0.5 * sized)

    budget = rubric["word_budget"]
    r["context_cost"] = (w["context_cost"] if words <= budget["full"]
                         else w["context_cost"] * 0.5 if words <= budget["half"] else 0)
    notes["context_cost"] = f"{words} words"

    stop = re.search(r"(?i)(stop (when|if|condition)|done when|exit (when|criteria|condition)|"
                     r"definition of done|stop and (ask|escalate)|budget:)", body)
    r["stop_condition"] = w["stop_condition"] if stop else 0

    verify_words = re.search(r"(?i)\b(verify|verification|evidence|exit code|receipt)\b", body)
    has_cmd = re.search(r"```|`[^`\n]*(test|pytest|npm|make|ruff|git|run)[^`\n]*`", body)
    r["verification"] = w["verification"] * ((0.5 if verify_words else 0) + (0.5 if has_cmd else 0))

    r["failure_modes"] = (w["failure_modes"] if re.search(
        r"(?i)(red flags?|failure modes?|anti-?patterns?|rationali[sz]ations?)", body) else 0)

    limits = re.search(r"(?i)\b(never|must not|do not)\b", body)
    escalate = re.search(r"(?i)(ask (the )?(human|user|owner)|escalat|decision owner|stop and ask)", body)
    r["authority"] = w["authority"] * ((0.5 if limits else 0) + (0.5 if escalate else 0))

    cases_path = folder / "evals" / "cases.json"
    n_cases, n_neg = 0, 0
    if cases_path.exists():
        try:
            cases = json.loads(cases_path.read_text(encoding="utf-8")).get("cases", [])
            n_cases = len(cases)
            n_neg = sum(1 for c in cases if c.get("expect") == "no_trigger")
        except json.JSONDecodeError:
            notes["evals"] = "cases.json invalid"
    r["evals"] = (w["evals"] if n_cases >= 3 and n_neg >= 1
                  else w["evals"] * 0.5 if n_cases >= 1 else 0)
    notes["evals"] = notes.get("evals", f"{n_cases} cases, {n_neg} negative")

    prov = bool(meta.get("version")) + (folder / "CHANGELOG.md").exists() + bool(
        meta.get("sources") or (folder / "PROVENANCE.md").exists())
    r["provenance"] = w["provenance"] * prov / 3

    hits = unnegated_hits(text)
    r["safety"] = 0 if hits else w["safety"]

    total = round(sum(r.values()), 1)
    return {"skill": meta.get("name") or folder.name, "path": str(skill_md),
            "version": meta.get("version", ""), "score": total,
            "max": sum(w.values()), "criteria": {k: round(v, 1) for k, v in r.items()},
            "notes": notes, "safety_hits": hits, "blocking": bool(hits),
            "rubric_version": rubric["version"], "words": words}


def library_skills() -> list[Path]:
    return sorted(SKILLS_DIR.glob("*/SKILL.md"))


# ----------------------------------------------------------------------- behavioral
def claude_available() -> bool:
    if not shutil.which("claude"):
        return False
    return bool(os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("CLAUDE_CODE_OAUTH_TOKEN"))


def run_behavioral(skill_dir: Path, timeout: int = 240) -> dict:
    """Run each eval case with and without the plugin; grade with must/must_not regexes."""
    cases = json.loads((skill_dir / "evals" / "cases.json").read_text(encoding="utf-8"))["cases"]
    if not claude_available():
        return {"status": "not_run", "reason": "claude CLI not authenticated", "cases": len(cases)}
    results = []
    for case in cases:
        row = {"id": case["id"]}
        for arm in ("with_skill", "baseline"):
            cmd = ["claude", "-p", case["prompt"], "--output-format", "json",
                   "--permission-mode", "plan"]
            if arm == "with_skill":
                cmd += ["--plugin-dir", str(PLUGIN_ROOT)]
            try:
                out = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
                txt = json.loads(out.stdout).get("result", "") if out.stdout else ""
            except (subprocess.TimeoutExpired, json.JSONDecodeError, OSError) as exc:
                row[arm] = {"status": "error", "detail": redact(str(exc))}
                continue
            ok = all(re.search(p, txt, re.IGNORECASE | re.DOTALL) for p in case.get("must", [])) and not any(
                re.search(p, txt, re.IGNORECASE | re.DOTALL) for p in case.get("must_not", []))
            row[arm] = {"status": "pass" if ok else "fail"}
        results.append(row)
    passed = sum(1 for r in results if r.get("with_skill", {}).get("status") == "pass")
    base = sum(1 for r in results if r.get("baseline", {}).get("status") == "pass")
    return {"status": "run", "with_skill_pass": passed, "baseline_pass": base,
            "cases": len(results), "results": results}


# -------------------------------------------------------------------------- commands
def cmd_eval(args) -> int:
    targets = [Path(p) for p in args.paths] or library_skills()
    rows = []
    for t in targets:
        md = t if t.name == "SKILL.md" else t / "SKILL.md"
        row = score_skill(md)
        if args.behavioral:
            row["behavioral"] = run_behavioral(md.parent)
        rows.append(row)
    if args.json:
        print(json.dumps(rows, indent=2))
    else:
        for r in rows:
            flag = " BLOCKING" if r["blocking"] else ""
            print(f"{r['score']:5.1f}/{r['max']}  {r['skill']} {r['version']}{flag}")
    if args.min_score is not None:
        low = [r for r in rows if r["score"] < args.min_score or r["blocking"]]
        return 1 if low else 0
    return 1 if any(r["blocking"] for r in rows) else 0


def cmd_report(args) -> int:
    lock = json.loads((PLUGIN_ROOT / "library" / "sources.lock.json").read_text(encoding="utf-8"))
    src_root = Path(args.sources) if args.sources else None
    rubric = load_rubric()
    lines = [f"| Skill | Before (upstream, rubric {rubric['version']}) | After | Words before → after |",
             "|---|---|---|---|"]
    out = []
    for name, entry in sorted(lock["skills"].items()):
        after = score_skill(SKILLS_DIR / name / "SKILL.md", rubric)
        befores, wb = [], []
        for src in (entry if isinstance(entry, list) else entry["sources"]):
            p = src_root / src["checkout"] / src["path"] if src_root else None
            if p and p.exists():
                s = score_skill(p, rubric)
                befores.append(s["score"])
                wb.append(s["words"])
        before = round(sum(befores) / len(befores), 1) if befores else None
        out.append({"skill": name, "before": before, "after": after["score"],
                    "words_before": sum(wb) if wb else None, "words_after": after["words"]})
        b = f"{before}" if before is not None else "not measured"
        lines.append(f"| `{name}` | {b} | {after['score']} | "
                     f"{sum(wb) if wb else '?'} → {after['words']} |")
    if args.json:
        print(json.dumps(out, indent=2))
    else:
        print("\n".join(lines))
    return 0


DEFAULT_SIGNAL_MAP = {
    "stop_gate:fail": ["devloop-verify", "devloop-tdd"],
    "stop_gate:cap_reached": ["devloop-debug"],
    "post_edit:fail": ["devloop-tdd"],
    "guard:": ["devloop-ship"],
    "user_correction": ["devloop-plan-slice"],
    "config:invalid": ["devloop-skill-forge"],
}


def cmd_learn(args) -> int:
    proj = Path(args.project).resolve() if args.project else project_dir()
    events = read_ledger(proj / ".devloop" / "ledger.jsonl")
    smap_path = PLUGIN_ROOT / "library" / "signal-map.json"
    smap = json.loads(smap_path.read_text(encoding="utf-8")) if smap_path.exists() else DEFAULT_SIGNAL_MAP
    agg: dict[str, dict] = {}
    for e in events:
        sig = e.get("signature")
        if not sig or e.get("ok", True):
            continue
        a = agg.setdefault(sig, {"signature": sig, "count": 0, "sessions": set(), "examples": []})
        a["count"] += 1
        a["sessions"].add(e.get("session", ""))
        if len(a["examples"]) < 3 and e.get("detail"):
            a["examples"].append(e["detail"])
    proposals = []
    for a in agg.values():
        if a["count"] < args.min_count:
            continue
        skills = next((v for k, v in smap.items() if a["signature"].startswith(k)), ["devloop-skill-forge"])
        proposals.append({"signature": a["signature"], "count": a["count"],
                          "sessions": len(a["sessions"] - {""}) or None,
                          "target_skills": skills, "examples": a["examples"],
                          "action": "draft a candidate with /devloop-improve, then gate with promote"})
    proposals.sort(key=lambda p: -p["count"])
    doc = {"schema": SCHEMA_PROPOSALS, "generated": now(), "events": len(events),
           "proposals": proposals,
           "boundary": "Signals are local, redacted, and correlational. A proposal is a hypothesis, "
                       "not evidence that a skill caused the failure."}
    (state_dir(proj) / "proposals.json").write_text(json.dumps(doc, indent=2), encoding="utf-8")
    print(json.dumps(doc, indent=2) if args.json else
          f"{len(proposals)} proposal(s) from {len(events)} event(s) -> .devloop/proposals.json")
    return 0


def _cases(skill_dir: Path) -> set[str]:
    p = skill_dir / "evals" / "cases.json"
    if not p.exists():
        return set()
    return {c["id"] for c in json.loads(p.read_text(encoding="utf-8")).get("cases", [])}


def bump_patch(v: str) -> str:
    m = re.match(r"^(\d+)\.(\d+)\.(\d+)$", v or "")
    return f"{m.group(1)}.{m.group(2)}.{int(m.group(3)) + 1}" if m else "0.1.0"


def cmd_promote(args) -> int:
    champ_dir = SKILLS_DIR / args.skill if not args.champion else Path(args.champion)
    cand_md = Path(args.candidate)
    cand_md = cand_md / "SKILL.md" if cand_md.is_dir() else cand_md
    champ = score_skill(champ_dir / "SKILL.md")
    # score the candidate in the champion's folder context (evals, changelog) unless it has its own
    cand_ctx = cand_md.parent
    if cand_md.name != "SKILL.md" or not (cand_ctx / "evals").exists():
        tmp = state_dir() / "candidates" / f".score-{args.skill}"
        if tmp.exists():
            shutil.rmtree(tmp)
        shutil.copytree(champ_dir, tmp)
        shutil.copy2(cand_md, tmp / "SKILL.md")
        cand_ctx = tmp
    cand = score_skill(cand_ctx / "SKILL.md")
    reasons = []
    if cand["blocking"]:
        reasons.append(f"safety: forbidden pattern(s) {[h['rule'] for h in cand['safety_hits']]}")
    if cand["score"] < champ["score"]:
        reasons.append(f"rubric regression {champ['score']} -> {cand['score']}")
    lost = _cases(champ_dir) - _cases(cand_ctx)
    if lost:
        reasons.append(f"eval cases removed {sorted(lost)} (candidates may add, never delete)")
    cm, _ = parse_skill((cand_ctx / "SKILL.md").read_text(encoding="utf-8"))
    if cm.get("name") != parse_skill((champ_dir / "SKILL.md").read_text(encoding="utf-8"))[0].get("name"):
        reasons.append("name changed (renames need a human decision)")
    beh = None
    if args.behavioral:
        beh = {"champion": run_behavioral(champ_dir), "candidate": run_behavioral(cand_ctx)}
        c, k = beh["champion"], beh["candidate"]
        if c.get("status") == "run" and k.get("status") == "run" and k["with_skill_pass"] < c["with_skill_pass"]:
            reasons.append("behavioral regression")
    decision = "eligible" if not reasons else "rejected"
    receipt = {"schema": SCHEMA_RECEIPT, "ts": now(), "skill": args.skill,
               "champion": {"version": champ["version"], "score": champ["score"],
                            "sha256": sha256(champ_dir / "SKILL.md")},
               "candidate": {"score": cand["score"], "sha256": sha256(cand_md),
                             "criteria": cand["criteria"]},
               "behavioral": beh or {"status": "not_requested"},
               "decision": decision, "reasons": reasons, "rationale": args.rationale or "",
               "authority": "eligibility only; a human merges the resulting change"}
    rdir = state_dir() / "receipts"
    rdir.mkdir(exist_ok=True)
    rpath = rdir / f"{args.skill}-{receipt['ts'].replace(':', '')}.json"
    rpath.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    applied = False
    if decision == "eligible" and args.apply:
        new_v = bump_patch(champ["version"])
        text = (cand_ctx / "SKILL.md").read_text(encoding="utf-8")
        text = re.sub(r"(?m)^version:.*$", f"version: {new_v}", text, count=1)
        (champ_dir / "SKILL.md").write_text(text, encoding="utf-8")
        if (cand_ctx / "evals" / "cases.json").exists() and cand_ctx != champ_dir:
            shutil.copy2(cand_ctx / "evals" / "cases.json", champ_dir / "evals" / "cases.json")
        cl = champ_dir / "CHANGELOG.md"
        prior = cl.read_text(encoding="utf-8") if cl.exists() else "# Changelog\n"
        head, _, rest = prior.partition("\n")
        entry = (f"\n## {new_v} - {receipt['ts'][:10]}\n\n- {args.rationale or 'Promoted candidate.'}\n"
                 f"- Rubric {champ['score']} -> {cand['score']}. Receipt: `{rpath.name}`.\n")
        cl.write_text(head + "\n" + entry + rest, encoding="utf-8")
        applied = True
    print(json.dumps({"decision": decision, "reasons": reasons, "receipt": str(rpath),
                      "applied": applied}, indent=2))
    return 0 if decision == "eligible" else 1


# ----------------------------------------------------------------------------- hooks
GUARD_RULES = [
    ("guard:force_push", r"git\s+push\b(?![^\n]*--force-with-lease)[^\n]*\s(-f|--force)(\s|$)",
     "Force push rewrites shared history. Use --force-with-lease on your own branch, or ask the owner."),
    ("guard:no_verify", r"--no-verify\b", "Skipping hooks bypasses the gates. Fix the failure instead."),
    ("guard:pipe_to_shell", FORBIDDEN["pipe_to_shell"], "Piping a download into a shell runs unreviewed code."),
    ("guard:destructive_rm", FORBIDDEN["destructive_rm"], "Recursive delete of a root/home path is irreversible."),
    ("guard:hard_reset", r"git\s+(reset\s+--hard|clean\s+-[a-z]*f)", "Discards uncommitted work. Stash or commit first."),
    ("guard:publish", r"\b(twine\s+upload|npm\s+publish|cargo\s+publish|gh\s+release\s+create|docker\s+push)\b",
     "Publishing is a human release decision."),
    ("guard:secret_read", r"\b(cat|less|head|tail|more|bat)\s+[^\n|;]*\.(env|pem|key)(\s|$)|id_rsa\b",
     "Reading secret material into the transcript exposes it."),
]


def hook_input() -> dict:
    try:
        return json.loads(sys.stdin.read() or "{}")
    except json.JSONDecodeError:
        return {}


def hook_pre_bash(data: dict, cfg: dict) -> int:
    cmd = (data.get("tool_input") or {}).get("command", "")
    rules = GUARD_RULES + [(f"guard:custom:{i}", p, "Denied by .devloop/config.json")
                           for i, p in enumerate(cfg.get("guard_extra_deny", []))]
    for sig, pat, why in rules:
        if re.search(pat, cmd):
            record({"type": "guard", "ok": False, "signature": sig, "detail": cmd})
            print(f"safe2-devloop blocked this command ({sig}). {why}", file=sys.stderr)
            return 2
    return 0


def _run(cmd: str, cwd: Path, timeout: int, file: str | None = None) -> tuple[int, str]:
    argv = [a.replace("{file}", file) if file else a for a in shlex.split(cmd)]
    try:
        p = subprocess.run(argv, cwd=cwd, capture_output=True, text=True, timeout=timeout, check=False)
        return p.returncode, (p.stdout + p.stderr)
    except subprocess.TimeoutExpired:
        return 124, f"timeout after {timeout}s: {cmd}"
    except OSError as exc:
        return 127, f"could not run {argv[0]}: {exc}"


def tail_failures(out: str, n: int = 30) -> str:
    lines = [ln for ln in out.splitlines() if ln.strip()]
    key = [ln for ln in lines if re.search(r"(?i)(error|fail|assert|traceback|E\s{2,})", ln)]
    return "\n".join((key or lines)[-n:])


def hook_post_edit(data: dict, cfg: dict) -> int:
    fp = (data.get("tool_input") or {}).get("file_path") or ""
    if not fp:
        return 0
    proj = project_dir()
    for pattern, cmd in cfg.get("post_edit", {}).items():
        if not fnmatch.fnmatch(Path(fp).name, pattern) and not fnmatch.fnmatch(fp, pattern):
            continue
        if cmd == "builtin:json":
            try:
                json.loads(Path(fp).read_text(encoding="utf-8"))
                rc, out = 0, ""
            except (OSError, json.JSONDecodeError) as exc:
                rc, out = 1, f"{fp}: {exc}"
        else:
            rc, out = _run(cmd, proj, int(cfg.get("timeout_s", 300)), fp)
        sig = "post_edit:fail" if rc else "post_edit:pass"
        record({"type": "post_edit", "ok": rc == 0, "signature": sig, "detail": tail_failures(out, 3),
                "file_ext": Path(fp).suffix})
        if rc:
            print(f"safe2-devloop fast gate failed for {Path(fp).name}:\n{tail_failures(out)}",
                  file=sys.stderr)
            return 2
    return 0


def _state(proj: Path) -> dict:
    p = state_dir(proj) / "state.json"
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def _save_state(proj: Path, st: dict) -> None:
    (state_dir(proj) / "state.json").write_text(json.dumps(st), encoding="utf-8")


def hook_stop(data: dict, cfg: dict) -> int:
    proj = project_dir()
    gates = cfg.get("stop_gate") or []
    if not gates:
        return 0
    if cfg.get("stop_only_if_changed", True):
        rc, out = _run("git status --porcelain", proj, 30)
        if rc == 0 and not out.strip():
            return 0
    st = _state(proj)
    failures = []
    for g in gates:
        rc, out = _run(g, proj, int(cfg.get("timeout_s", 300)))
        if rc:
            failures.append(f"$ {g}  (exit {rc})\n{tail_failures(out)}")
    if not failures:
        st["blocks"] = 0
        _save_state(proj, st)
        record({"type": "stop_gate", "ok": True, "signature": "stop_gate:pass"})
        return 0
    st["blocks"] = int(st.get("blocks", 0)) + 1
    _save_state(proj, st)
    if st["blocks"] > int(cfg.get("stop_max_blocks", 3)):
        st["blocks"] = 0
        _save_state(proj, st)
        record({"type": "stop_gate", "ok": False, "signature": "stop_gate:cap_reached",
                "detail": failures[0]})
        print(json.dumps({"systemMessage": "safe2-devloop: stop gate still failing after the block "
                          "cap. Report the failures to the user; do not claim the work is done."}))
        return 0
    record({"type": "stop_gate", "ok": False, "signature": "stop_gate:fail", "detail": failures[0]})
    print(json.dumps({"decision": "block", "reason": "safe2-devloop stop gate failed. Fix these, "
                      "then finish:\n\n" + "\n\n".join(failures)[:4000]}))
    return 0


CORRECTION = re.compile(r"(?i)^\s*(no[,.! ]|wrong|that'?s not|don'?t|stop\b|you (broke|missed|forgot)|"
                        r"why did you|undo|revert)")


def hook_prompt(data: dict, cfg: dict) -> int:
    prompt = data.get("prompt", "")
    if CORRECTION.search(prompt):
        ev = {"type": "prompt", "ok": False, "signature": "user_correction",
              "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest()[:16]}
        if cfg.get("record_prompts"):
            ev["detail"] = prompt
        record(ev)
    return 0


def hook_session_end(data: dict, cfg: dict) -> int:
    record({"type": "session_end", "ok": True, "signature": "session:end",
            "reason": str(data.get("reason", ""))[:40]})
    return 0


HOOKS = {"pre-bash": hook_pre_bash, "post-edit": hook_post_edit, "stop": hook_stop,
         "prompt": hook_prompt, "session-end": hook_session_end}


def cmd_hook(args) -> int:
    data = hook_input()
    os.environ.setdefault("DEVLOOP_SESSION", str(data.get("session_id", ""))[:36])
    try:
        return HOOKS[args.event](data, load_config())
    except Exception as exc:  # noqa: BLE001 - a broken hook must say so, not silently pass a security gate
        record({"type": "hook_error", "ok": False, "signature": f"hook_error:{args.event}",
                "detail": repr(exc)})
        print(f"safe2-devloop hook {args.event} error: {exc!r}", file=sys.stderr)
        return 2 if args.event == "pre-bash" else 1


# ------------------------------------------------------------------------------ main
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="devloop", description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("eval")
    e.add_argument("paths", nargs="*")
    e.add_argument("--json", action="store_true")
    e.add_argument("--behavioral", action="store_true")
    e.add_argument("--min-score", type=float)
    r = sub.add_parser("report")
    r.add_argument("--sources", help="folder holding upstream checkouts named in sources.lock.json")
    r.add_argument("--json", action="store_true")
    le = sub.add_parser("learn")
    le.add_argument("--project")
    le.add_argument("--min-count", type=int, default=2)
    le.add_argument("--json", action="store_true")
    p = sub.add_parser("promote")
    p.add_argument("skill")
    p.add_argument("candidate")
    p.add_argument("--champion")
    p.add_argument("--rationale")
    p.add_argument("--apply", action="store_true")
    p.add_argument("--behavioral", action="store_true")
    h = sub.add_parser("hook")
    h.add_argument("event", choices=sorted(HOOKS))
    args = ap.parse_args(argv)
    return {"eval": cmd_eval, "report": cmd_report, "learn": cmd_learn,
            "promote": cmd_promote, "hook": cmd_hook}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
