#!/usr/bin/env python3
"""
ant-workflow CLI (`ant.py`) — Zero-dependency Stigmergic Collaboration Toolkit
for Multi-Human & Multi-Agent Git Repositories.

Requires only Python 3.9+ standard library.

Subcommands:
  sniff     One-command pre-work briefing: recent commits, active pheromones (- [ ] items),
            inline ⏳ markers, and gitignored local-config split-brain checks.
  new       Create a standardized YYYY-MM-DD-<title>.md pheromone file with HEAD baseline.
  check     Validate pheromone frontmatter, evaporation readiness, TTL staleness, and secret/PII redlines.
  archive   Evaporate a digested pheromone into docs/_archive/ after all - [ ] items are [x].
  init      Bootstrap docs/_archive/, .ant.yaml, and AGENTS.md / CLAUDE.md integration.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import date, datetime
from pathlib import Path

VALID_STATUSES = ("pending", "partial", "archived", "superseded")
DATE_FILE_RE = re.compile(r"^(20\d{2}-\d{2}-\d{2})-(.+)\.md$")
ANCHORED_HOURGLASS_RE = re.compile(r"⏳\s*[\[\(]\s*(20\d{2}-\d{2}-\d{2})")

# Basic desensitization patterns to catch accidental credential / card / phone leaks in pheromone docs
SENSITIVE_PATTERNS = [
    ("API/Token prefix", re.compile(r"\b(?:sk-[A-Za-z0-9]{20,}|gh[pousr]_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16})\b")),
    ("Mainland mobile number", re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")),
    ("Bank card / long account number (16-19 digits)", re.compile(r"(?<!\d)\d{16,19}(?!\d)")),
]


# ---------------- ZERO-DEPENDENCY CONFIG & FRONTMATTER PARSERS ----------------

def parse_simple_kv_block(text: str) -> dict:
    """Parse flat YAML-like key-value & simple list syntax using pure stdlib."""
    data: dict = {}
    current_list_key: str | None = None
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        # Strip inline comment outside quotes
        if " #" in line and not (line.count('"') % 2 or line.count("'") % 2):
            line = line.split(" #", 1)[0].strip()
        if line.startswith("- ") and current_list_key:
            val = line[2:].strip().strip("'\"")
            data.setdefault(current_list_key, []).append(val)
            continue
        current_list_key = None
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        k = k.strip()
        v = v.strip()
        if not v:
            current_list_key = k
            data[k] = []
        elif v.startswith("[") and v.endswith("]"):
            inner = v[1:-1].strip()
            items = [x.strip().strip("'\"") for x in inner.split(",") if x.strip()] if inner else []
            data[k] = items
        elif v.lower() in ("true", "false"):
            data[k] = v.lower() == "true"
        elif re.match(r"^-?\d+$", v):
            data[k] = int(v)
        else:
            data[k] = v.strip("'\"")
    return data


def load_project_config(repo_root: Path) -> dict:
    cfg = {
        "docs_dir": "docs",
        "archive_dir": "docs/_archive",
        "default_ttl_days": 14,
        "pheromone_exclude_dirs": ["_archive", "superpowers", "plans", "plan"],
        "marker_scan_paths": ["config", "docs"],
        "marker_exclude_globs": ["local.*", "*.example.*", "_archive"],
        "config_pairs": [
            ("config/local.example.yaml", "config/local.yaml"),
            ("config/local.example.yml", "config/local.yml"),
            (".env.example", ".env"),
        ],
    }
    ant_cfg = repo_root / ".ant.yaml"
    if ant_cfg.exists():
        parsed = parse_simple_kv_block(ant_cfg.read_text(encoding="utf-8"))
        for k in (
            "docs_dir",
            "archive_dir",
            "default_ttl_days",
            "pheromone_exclude_dirs",
            "marker_scan_paths",
            "marker_exclude_globs",
        ):
            if k in parsed and parsed[k] != []:
                cfg[k] = parsed[k]
    return cfg


def extract_frontmatter(md_text: str) -> tuple[dict, str, bool]:
    """Return (frontmatter_dict, body_text, has_frontmatter)."""
    if not md_text.startswith("---\n") and not md_text.startswith("---\r\n"):
        return {}, md_text, False
    lines = md_text.splitlines(keepends=True)
    end_idx = None
    for i in range(1, min(len(lines), 40)):
        if lines[i].strip() == "---":
            end_idx = i
            break
    if end_idx is None:
        return {}, md_text, False
    fm_raw = "".join(lines[1:end_idx])
    body = "".join(lines[end_idx + 1:])
    return parse_simple_kv_block(fm_raw), body, True


def render_frontmatter(meta: dict) -> str:
    lines = ["---"]
    for k, v in meta.items():
        if isinstance(v, list):
            if not v:
                lines.append(f"{k}: []")
            elif all(len(str(x)) < 30 and ":" not in str(x) for x in v):
                lines.append(f"{k}: [" + ", ".join(str(x) for x in v) + "]")
            else:
                lines.append(f"{k}:")
                for item in v:
                    lines.append(f'  - "{item}"')
        elif isinstance(v, bool):
            lines.append(f"{k}: {'true' if v else 'false'}")
        else:
            lines.append(f"{k}: {v}")
    lines.append("---\n")
    return "\n".join(lines)


# ---------------- RESILIENT GIT HELPERS (WITH PURE-PYTHON FALLBACK) ----------------

def _find_working_git() -> str | None:
    candidates = [
        "/opt/homebrew/bin/git",
        "/usr/local/bin/git",
        "/Library/Developer/CommandLineTools/usr/bin/git",
        shutil.which("git") or "",
    ]
    seen = set()
    for c in candidates:
        if not c or c in seen or not os.path.exists(c):
            continue
        seen.add(c)
        try:
            p = subprocess.run([c, "--version"], capture_output=True, text=True, timeout=1.5)
            if p.returncode == 0 and "git version" in p.stdout:
                return c
        except Exception:
            continue
    return None


def current_head_short(repo_root: Path) -> str:
    git_bin = _find_working_git()
    if git_bin:
        try:
            p = subprocess.run(
                [git_bin, "-C", str(repo_root), "rev-parse", "--short", "HEAD"],
                capture_output=True, text=True, timeout=2.0,
            )
            if p.returncode == 0 and p.stdout.strip():
                return p.stdout.strip()
        except Exception:
            pass

    head_file = repo_root / ".git" / "HEAD"
    if not head_file.exists():
        return "uncommitted"
    ref_txt = head_file.read_text(encoding="utf-8").strip()
    if ref_txt.startswith("ref: "):
        ref_rel = ref_txt[5:].strip()
        ref_path = repo_root / ".git" / ref_rel
        if ref_path.exists():
            return ref_path.read_text(encoding="utf-8").strip()[:7]
        packed = repo_root / ".git" / "packed-refs"
        if packed.exists():
            for ln in packed.read_text(encoding="utf-8").splitlines():
                if ln.endswith(" " + ref_rel):
                    return ln.split()[0][:7]
        return "uncommitted"
    return ref_txt[:7]


def read_recent_commits(repo_root: Path, limit: int = 8) -> list[dict]:
    git_bin = _find_working_git()
    if git_bin:
        try:
            p = subprocess.run(
                [git_bin, "-C", str(repo_root), "log", f"-n{limit}", "--date=short", "--pretty=format:%h|%ad|%s"],
                capture_output=True, text=True, timeout=2.5,
            )
            if p.returncode == 0 and p.stdout.strip():
                out = []
                for ln in p.stdout.strip().splitlines():
                    parts = ln.split("|", 2)
                    if len(parts) == 3:
                        out.append({"sha": parts[0], "date": parts[1], "subject": parts[2]})
                return out
        except Exception:
            pass

    # Pure-Python fallback via .git/logs/HEAD
    log_head = repo_root / ".git" / "logs" / "HEAD"
    if not log_head.exists():
        return []
    commits = []
    for ln in reversed(log_head.read_text(encoding="utf-8", errors="ignore").splitlines()):
        if "\tcommit" not in ln and "\tpull" not in ln:
            continue
        left, msg = ln.split("\t", 1)
        tokens = left.split()
        new_sha = tokens[1][:7] if len(tokens) >= 2 else ""
        ts = int(tokens[-2]) if len(tokens) >= 2 and tokens[-2].isdigit() else 0
        dt_str = datetime.fromtimestamp(ts).strftime("%Y-%m-%d") if ts else ""
        clean_msg = re.sub(r"^commit(?: \(initial\))?:\s*", "", msg.strip())
        commits.append({"sha": new_sha, "date": dt_str, "subject": clean_msg})
        if len(commits) >= limit:
            break
    return commits


# ---------------- PHEROMONE, MARKER & SPLIT-BRAIN SCANNERS ----------------

def scan_pheromones(repo_root: Path, cfg: dict, scope_filter: str | None = None, today: date | None = None) -> list[dict]:
    today = today or date.today()
    docs_root = repo_root / cfg["docs_dir"]
    archive_root = (repo_root / cfg["archive_dir"]).resolve()
    excl_dirs = set(cfg.get("pheromone_exclude_dirs", ["_archive", "superpowers", "plans", "plan"]))
    default_ttl = int(cfg.get("default_ttl_days", 14))
    if not docs_root.exists():
        return []

    results = []
    for root, dirs, files in os.walk(docs_root):
        root_path = Path(root).resolve()
        if root_path == archive_root or archive_root in root_path.parents:
            dirs[:] = []
            continue
        dirs[:] = [d for d in sorted(dirs) if not d.startswith(".") and d not in excl_dirs]

        for fn in sorted(files):
            if not fn.endswith(".md") or fn == "README.md":
                continue
            fp = Path(root) / fn
            txt = fp.read_text(encoding="utf-8", errors="ignore")
            fm, body, has_fm = extract_frontmatter(txt)
            m_date = DATE_FILE_RE.match(fn)

            is_pheromone = bool(m_date) or ("status" in fm and fm.get("status") in VALID_STATUSES)
            if not is_pheromone:
                continue

            status = str(fm.get("status", "pending")).lower()
            if status in ("archived", "superseded"):
                continue

            scopes = fm.get("scope", [])
            if isinstance(scopes, str):
                scopes = [scopes]
            if scope_filter and scopes and scope_filter not in scopes:
                continue

            # Parse checklist items in body (ignoring fenced code blocks)
            open_items = []
            done_items = []
            in_fence = False
            for ln in body.splitlines():
                stripped = ln.strip()
                if stripped.startswith("```"):
                    in_fence = not in_fence
                    continue
                if in_fence:
                    continue
                m_open = re.match(r"^[-*]\s+\[\s\]\s+(.+)$", stripped)
                m_done = re.match(r"^[-*]\s+\[[xX]\]\s+(.+)$", stripped)
                if m_open:
                    open_items.append(m_open.group(1).strip())
                elif m_done:
                    done_items.append(m_done.group(1).strip())

            # Extract baseline commit (frontmatter first, fallback to '> 基线版本：`sha`')
            baseline = str(fm.get("baseline", "")).strip()
            if not baseline:
                m_base = re.search(r"基线(?:版本|commit)?[：:]\s*`?([0-9a-f]{6,12})`?", txt, flags=re.I)
                baseline = m_base.group(1) if m_base else "unknown"

            created_str = str(fm.get("created") or (m_date.group(1) if m_date else ""))
            age_days = None
            if re.match(r"^20\d{2}-\d{2}-\d{2}$", created_str):
                try:
                    c_dt = datetime.strptime(created_str, "%Y-%m-%d").date()
                    age_days = max(0, (today - c_dt).days)
                except ValueError:
                    age_days = None

            ttl = int(fm.get("ttl_days", default_ttl))
            is_stale = bool(age_days is not None and age_days > ttl)
            ready_to_archive = bool(done_items and not open_items)

            local_checks = fm.get("local_check", [])
            if isinstance(local_checks, str):
                local_checks = [local_checks]

            results.append({
                "path": str(fp.relative_to(repo_root)),
                "has_frontmatter": has_fm,
                "status": status,
                "baseline": baseline,
                "created": created_str,
                "age_days": age_days,
                "ttl_days": ttl,
                "is_stale": is_stale,
                "scope": scopes,
                "open_items": open_items,
                "done_count": len(done_items),
                "open_count": len(open_items),
                "ready_to_archive": ready_to_archive,
                "local_checks": local_checks,
            })
    return results


def scan_inline_markers(repo_root: Path, cfg: dict) -> dict:
    """Scan rule/doc files for ⏳ markers (skipping gitignored local files and _archive)."""
    markers = []
    excl_tokens = tuple(cfg.get("marker_exclude_globs", ["local.", ".example.", "_archive"]))
    scan_dirs = cfg.get("marker_scan_paths", ["config", "docs"])

    for rel_dir in scan_dirs:
        target = repo_root / rel_dir
        if not target.exists():
            continue
        files_to_scan = [target] if target.is_file() else [
            Path(r) / f
            for r, ds, fs in os.walk(target)
            if "_archive" not in Path(r).parts and not any(p.startswith(".") for p in Path(r).parts)
            for f in sorted(fs)
        ]
        for fp in files_to_scan:
            rel_str = str(fp.relative_to(repo_root))
            if any(tok.replace("*", "") in fp.name or tok.replace("*", "") in rel_str for tok in excl_tokens):
                continue
            if DATE_FILE_RE.match(fp.name) or fp.name == "README.md":
                continue
            if fp.suffix.lower() not in (".yaml", ".yml", ".md", ".toml"):
                continue
            for idx, line in enumerate(fp.read_text(encoding="utf-8", errors="ignore").splitlines(), start=1):
                if "⏳" in line:
                    anchored = bool(ANCHORED_HOURGLASS_RE.search(line))
                    snippet = line.strip()
                    if len(snippet) > 95:
                        snippet = snippet[:92] + "..."
                    markers.append({
                        "file": rel_str,
                        "line": idx,
                        "anchored": anchored,
                        "snippet": snippet,
                    })

    return {
        "total": len(markers),
        "unanchored_count": sum(1 for m in markers if not m["anchored"]),
        "items": markers,
    }


def _extract_env_keys(fp: Path) -> set[str]:
    keys = set()
    for ln in fp.read_text(encoding="utf-8", errors="ignore").splitlines():
        s = ln.strip()
        if not s or s.startswith("#"):
            continue
        if s.startswith("export "):
            s = s[7:].strip()
        m = re.match(r"^([A-Za-z_][A-Za-z0-9_]*)\s*=", s)
        if m:
            keys.add(m.group(1))
    return keys


def _extract_yaml_structure_keys(fp: Path) -> set[str]:
    """Extract top-level and 2-space second-level key names ONLY (never reads values!)."""
    keys = set()
    current_top = None
    for ln in fp.read_text(encoding="utf-8", errors="ignore").splitlines():
        if not ln.strip() or ln.lstrip().startswith("#"):
            continue
        m_top = re.match(r"^([A-Za-z_][A-Za-z0-9_-]*)\s*:", ln)
        if m_top:
            current_top = m_top.group(1)
            keys.add(current_top)
            continue
        m_sub = re.match(r"^  ([A-Za-z_][A-Za-z0-9_-]*)\s*:", ln)
        if m_sub and current_top:
            keys.add(f"{current_top}.{m_sub.group(1)}")
    return keys


def check_local_config_drift(repo_root: Path, cfg: dict, active_pheromones: list[dict]) -> dict:
    """
    Detect split-brain config drift between committed *.example.* templates and gitignored local files
    WITHOUT ever reading or printing any secret/private values.
    """
    missing_keys_report = []
    for ex_rel, loc_rel in cfg.get("config_pairs", []):
        ex_fp = repo_root / ex_rel
        loc_fp = repo_root / loc_rel
        if not ex_fp.exists() or not loc_fp.exists():
            continue
        if ex_fp.name.startswith(".env"):
            ex_keys = _extract_env_keys(ex_fp)
            loc_keys = _extract_env_keys(loc_fp)
        else:
            ex_keys = _extract_yaml_structure_keys(ex_fp)
            loc_keys = _extract_yaml_structure_keys(loc_fp)
        missing_in_local = sorted(ex_keys - loc_keys)
        if missing_in_local:
            missing_keys_report.append({
                "local_file": loc_rel,
                "template_file": ex_rel,
                "missing_keys": missing_in_local,
            })

    pheromone_local_alerts = []
    for p in active_pheromones:
        for lc in p.get("local_checks", []):
            pheromone_local_alerts.append({"from_pheromone": p["path"], "check": lc})

    return {
        "schema_drift": missing_keys_report,
        "pheromone_local_alerts": pheromone_local_alerts,
    }


# ---------------- CLI COMMAND IMPLEMENTATIONS ----------------

def cmd_sniff(args, repo_root: Path, cfg: dict) -> int:
    commits = read_recent_commits(repo_root, limit=args.commits)
    pheromones = scan_pheromones(repo_root, cfg, scope_filter=args.scope)
    markers = scan_inline_markers(repo_root, cfg)
    drift = check_local_config_drift(repo_root, cfg, pheromones)

    payload = {
        "head": current_head_short(repo_root),
        "scope_filter": args.scope,
        "recent_commits": commits,
        "active_pheromones": pheromones,
        "inline_markers": markers,
        "local_config_checks": drift,
    }

    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0

    print(f"🐜 Ant-Workflow Sniff Report (HEAD: {payload['head']})")
    print("=" * 64)

    print(f"\n[1] 最近提交 ({len(commits)} 条):")
    if commits:
        for c in commits:
            print(f"  • {c['sha']} ({c['date']}) {c['subject']}")
    else:
        print("  (暂无 Git 提交记录)")

    scope_note = f" [scope={args.scope}]" if args.scope else ""
    print(f"\n[2] 活跃信息素文档{scope_note} ({len(pheromones)} 篇):")
    if not pheromones:
        print("  ✓ 当前无待评估信息素文档")
    for p in pheromones:
        flags = []
        if p["ready_to_archive"]:
            flags.append("🎉全部勾选->请执行 archive 挥发归档!")
        if p["is_stale"]:
            flags.append(f"⚠️超期未挥发({p['age_days']}天 > TTL {p['ttl_days']}天)")
        if not p["has_frontmatter"]:
            flags.append("旧版无Frontmatter")
        flag_str = ("  " + " | ".join(flags)) if flags else ""
        sc_str = ",".join(p["scope"]) if p["scope"] else "all"
        print(
            f"  📄 {p['path']} [status={p['status']} | baseline={p['baseline']} | scope={sc_str} "
            f"| 待办={p['open_count']}/已完成={p['done_count']}]{flag_str}"
        )
        for item in p["open_items"][:8]:
            print(f"     - [ ] {item}")
        if len(p["open_items"]) > 8:
            print(f"     ... 其余 {len(p['open_items']) - 8} 项待办见原文档")

    print(f"\n[3] 规则/文档内联 ⏳ 标记 (共 {markers['total']} 处, 未锚定日期 {markers['unanchored_count']} 处):")
    by_file: dict[str, int] = {}
    for m in markers["items"]:
        by_file[m["file"]] = by_file.get(m["file"], 0) + 1
    if not by_file:
        print("  ✓ 无遗留 ⏳ 标记")
    else:
        for f_rel, cnt in by_file.items():
            print(f"  • {f_rel}: {cnt} 处 ⏳")

    print("\n[4] 私有配置脑裂预检 (.gitignore 层):")
    if not drift["schema_drift"] and not drift["pheromone_local_alerts"]:
        print("  ✓ 本地配置键与模板一致，无跨机人工核对告警")
    for sd in drift["schema_drift"]:
        print(f"  ⚠️ {sd['local_file']} 缺少模板 ({sd['template_file']}) 中的配置键: {', '.join(sd['missing_keys'])}")
    for pa in drift["pheromone_local_alerts"]:
        print(f"  🔔 [{pa['from_pheromone']}] 跨机私有配置提醒: {pa['check']}")

    return 0


def cmd_new(args, repo_root: Path, cfg: dict) -> int:
    today_str = args.date or date.today().strftime("%Y-%m-%d")
    slug = re.sub(r"[\\/:*?\"<>|\s]+", "-", args.title.strip()).strip("-")
    domain = args.domain.strip().strip("/")
    dest_dir = repo_root / cfg["docs_dir"] / domain
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest_fp = dest_dir / f"{today_str}-{slug}.md"
    if dest_fp.exists():
        print(f"[ERROR] Pheromone file already exists: {dest_fp}", file=sys.stderr)
        return 1

    head_sha = current_head_short(repo_root)
    scopes = [s.strip() for s in args.scope.split(",") if s.strip()] if args.scope else [domain]
    local_checks = [args.local_check] if args.local_check else []

    meta = {
        "status": "pending",
        "created": today_str,
        "baseline": head_sha,
        "scope": scopes,
        "ttl_days": args.ttl,
    }
    if local_checks:
        meta["local_check"] = local_checks

    content = (
        render_frontmatter(meta)
        + f"\n# {today_str} {args.title.strip()}\n\n"
        f"> 基线版本：`{head_sha}`  \n"
        "> 脱敏声明：本文严格遵守脱敏红线，不含真实金额、企业/对方户名、个人姓名、账号及凭据。\n\n"
        "---\n\n"
        "## 一、已确认事实（无代码冲突项须在本提交同步清理对应 ⏳）\n\n"
        "- <填写已确认的外部口径、线上实测结论或接口现象>\n\n"
        "## 二、冲突与待评估动作清单（全部勾选 `[x]` 并合入主文档后执行 `archive` 挥发）\n\n"
        "- [ ] <待评估/待修改事项 1（注明涉及文件或规则编号）>\n"
        "- [ ] <待评估/待修改事项 2>\n\n"
        "## 三、备注与回滚边界\n\n"
        "- <可选：风险边界或方案 A/B 权衡说明；远期 Backlog 请直接记入 docs/plan/，勿留在本单阻塞挥发>\n"
    )
    dest_fp.write_text(content, encoding="utf-8")
    print(f"[OK] Created pheromone: {dest_fp.relative_to(repo_root)} (baseline={head_sha})")
    return 0


def cmd_check(args, repo_root: Path, cfg: dict) -> int:
    pheromones = scan_pheromones(repo_root, cfg)
    errors = []
    warnings = []

    for p in pheromones:
        fp = repo_root / p["path"]
        raw = fp.read_text(encoding="utf-8", errors="ignore")
        if not p["has_frontmatter"]:
            warnings.append(f"{p['path']}: Missing YAML frontmatter (status/baseline/scope).")
        if p["ready_to_archive"]:
            msg = f"{p['path']}: All {p['done_count']} checklist items are [x]; run `ant.py archive {p['path']}` to evaporate."
            if args.strict:
                errors.append(msg)
            else:
                warnings.append(msg)
        if p["is_stale"]:
            warnings.append(f"{p['path']}: Stale pheromone ({p['age_days']} days > TTL {p['ttl_days']} days).")

        # Desensitization redline scan on active pheromone docs
        for label, pat in SENSITIVE_PATTERNS:
            m = pat.search(raw)
            if m:
                errors.append(f"{p['path']}: Potential sensitive data detected ({label}: '{m.group(0)[:6]}***')!")

    result = {"passed": len(errors) == 0, "errors": errors, "warnings": warnings}
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        for w in warnings:
            print(f"[WARN] {w}")
        for e in errors:
            print(f"[FAIL] {e}", file=sys.stderr)
        if not errors:
            print(f"[OK] Pheromone hygiene check passed ({len(pheromones)} active, {len(warnings)} warnings).")
    return 1 if errors else 0


def cmd_archive(args, repo_root: Path, cfg: dict) -> int:
    src = (repo_root / args.file).resolve()
    if not src.exists():
        print(f"[ERROR] File not found: {args.file}", file=sys.stderr)
        return 1

    txt = src.read_text(encoding="utf-8")
    fm, body, has_fm = extract_frontmatter(txt)

    open_items = []
    in_fence = False
    for ln in body.splitlines():
        s = ln.strip()
        if s.startswith("```"):
            in_fence = not in_fence
            continue
        if not in_fence and re.match(r"^[-*]\s+\[\s\]\s+", s):
            open_items.append(s)

    if open_items and not args.force:
        print(
            f"[ERROR] Cannot archive {args.file}: {len(open_items)} unchecked `- [ ]` item(s) remain! "
            "Check them off (`- [x]`) first or pass --force.",
            file=sys.stderr,
        )
        return 1

    resolved_sha = args.commit or current_head_short(repo_root)
    fm["status"] = "archived"
    fm["archived_at"] = date.today().strftime("%Y-%m-%d")
    fm["resolved_by"] = resolved_sha

    docs_root = (repo_root / cfg["docs_dir"]).resolve()
    archive_root = (repo_root / cfg["archive_dir"]).resolve()
    try:
        rel_under_docs = src.relative_to(docs_root)
    except ValueError:
        rel_under_docs = Path(src.name)

    dest = archive_root / rel_under_docs
    dest.parent.mkdir(parents=True, exist_ok=True)
    new_content = render_frontmatter(fm) + (body if has_fm else "\n" + txt)
    dest.write_text(new_content, encoding="utf-8")
    src.unlink()
    print(f"[OK] Evaporated & archived: {args.file} -> {dest.relative_to(repo_root)} (resolved_by={resolved_sha})")
    return 0


AGENTS_SNIPPET = """
## 协作工作流（蚂蚁信息素 / Ant-Workflow）

多人与多 AI Agent 通过 Git 仓库异步痕记协同（Stigmergy），遵循「嗅探 → 留痕 → 逐项消痕 → 挥发归档」四步闭环：

1. **开工一键嗅探**：改代码前先运行 `python3 .agents/skills/ant-workflow/scripts/ant.py sniff`（可加 `--scope <模块>`），一次看清最近提交、未勾选的活跃信息素（`- [ ]`）、内联 `⏳` 与私有配置（`local.yaml` / `.env`）脑裂告警。
2. **干活标准留痕**：外部业务口径确认、跨人冲突预警或线上排查，运行 `ant.py new --domain <领域> --title <主题> --scope <模块>` 生成带 Frontmatter 与 `- [ ]` 清单的 `docs/<领域>/YYYY-MM-DD-<主题>.md`（无需手改 `docs/README.md` 索引表，避免合并冲突）。无冲突的已确认项须在当次提交同步清除对应 `⏳`；新留 `⏳` 统一带时间戳 `# ⏳[YYYY-MM-DD -> 关联文档]`；涉及 `.gitignore` 私有配置变更须填 `local_check` 或写进代码启动预检。严守脱敏红线。
3. **逐项消化与物理挥发**：落地某条待办后将其改为 `- [x] (commit)` 并把定论合入领域主文档；当全部 `- [ ]` 清零后，运行 `ant.py archive <文档路径>` 将其移入 `docs/_archive/` 完成信息素挥发，保持主目录零历史僵尸文档。
4. **遇冲突先留痕**：外部新口径与协作者刚提交的代码冲突时，未获明确指示前先建 `pending` 信息素列明方案 A/B，不静默覆盖对方设计。
""".lstrip()


def cmd_init(args, repo_root: Path, cfg: dict) -> int:
    archive_dir = repo_root / cfg["archive_dir"]
    archive_dir.mkdir(parents=True, exist_ok=True)
    gitkeep = archive_dir / ".gitkeep"
    if not gitkeep.exists():
        gitkeep.write_text("", encoding="utf-8")

    ant_cfg = repo_root / ".ant.yaml"
    if not ant_cfg.exists():
        ant_cfg.write_text(
            "# ant-workflow project configuration\n"
            f"docs_dir: {cfg['docs_dir']}\n"
            f"archive_dir: {cfg['archive_dir']}\n"
            f"default_ttl_days: {cfg['default_ttl_days']}\n"
            "marker_scan_paths: [config, docs]\n",
            encoding="utf-8",
        )

    if args.append_agents:
        agents_fp = repo_root / "AGENTS.md"
        existing = agents_fp.read_text(encoding="utf-8") if agents_fp.exists() else "# Project Agent Rules\n\n"
        if "ant-workflow" not in existing and "蚂蚁信息素" not in existing:
            agents_fp.write_text(existing.rstrip() + "\n\n" + AGENTS_SNIPPET, encoding="utf-8")
            print(f"[OK] Appended Ant-Workflow section to {agents_fp}")
        if args.with_claude:
            claude_fp = repo_root / "CLAUDE.md"
            if not claude_fp.exists():
                claude_fp.write_text(
                    "# Claude Code Entry\n\n> Rules are maintained in [`AGENTS.md`](./AGENTS.md).\n\n@AGENTS.md\n",
                    encoding="utf-8",
                )

    print(f"[OK] Initialized ant-workflow in {repo_root} (archive={cfg['archive_dir']})")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Ant-Workflow: Stigmergic Multi-Agent Collaboration CLI")
    p.add_argument("--repo", default=".", help="Path to repository root (default: current directory)")
    sub = p.add_subparsers(dest="cmd", required=True)

    s_sniff = sub.add_parser("sniff", help="Pre-work briefing: commits, active pheromones, ⏳, and config drift")
    s_sniff.add_argument("--scope", help="Filter active pheromones by module scope tag")
    s_sniff.add_argument("--commits", type=int, default=8, help="Number of recent commits to display")
    s_sniff.add_argument("--json", action="store_true", help="Output machine-readable JSON")

    s_new = sub.add_parser("new", help="Create a new standardized pheromone markdown document")
    s_new.add_argument("--domain", required=True, help="Subdirectory under docs/, e.g. accounting or ihg")
    s_new.add_argument("--title", required=True, help="Short descriptive title")
    s_new.add_argument("--scope", default="", help="Comma-separated module tags, e.g. ledger,close")
    s_new.add_argument("--local-check", default="", help="Optional reminder for gitignored local config files")
    s_new.add_argument("--ttl", type=int, default=14, help="Days before pheromone is flagged stale (default: 14)")
    s_new.add_argument("--date", default="", help="Override YYYY-MM-DD creation date")

    s_chk = sub.add_parser("check", help="Validate pheromone frontmatter, evaporation, TTL, and PII redlines")
    s_chk.add_argument("--strict", action="store_true", help="Fail if 100%%-completed pheromones are unarchived")
    s_chk.add_argument("--json", action="store_true", help="Output JSON")

    s_arch = sub.add_parser("archive", help="Evaporate a completed pheromone document into docs/_archive/")
    s_arch.add_argument("file", help="Relative path to the pheromone markdown file")
    s_arch.add_argument("--commit", default="", help="Commit SHA that resolved this pheromone (defaults to HEAD)")
    s_arch.add_argument("--force", action="store_true", help="Archive even if unchecked `- [ ]` items remain")

    s_init = sub.add_parser("init", help="Bootstrap ant-workflow directories and config in a repository")
    s_init.add_argument("--append-agents", action="store_true", help="Append workflow rules to AGENTS.md")
    s_init.add_argument("--with-claude", action="store_true", help="Create CLAUDE.md importing @AGENTS.md if absent")

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    repo_root = Path(args.repo).resolve()
    cfg = load_project_config(repo_root)

    dispatch = {
        "sniff": cmd_sniff,
        "new": cmd_new,
        "check": cmd_check,
        "archive": cmd_archive,
        "init": cmd_init,
    }
    return dispatch[args.cmd](args, repo_root, cfg)


if __name__ == "__main__":
    sys.exit(main())
