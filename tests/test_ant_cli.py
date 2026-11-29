"""Unit tests for ant-workflow CLI (scripts/ant.py). Zero external dependencies."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
ANT_PY = REPO_ROOT / "scripts" / "ant.py"


class AntWorkflowCliTest(unittest.TestCase):
    def _run(self, repo: Path, *args: str, expect_rc: int = 0) -> subprocess.CompletedProcess:
        p = subprocess.run(
            [sys.executable, str(ANT_PY), "--repo", str(repo), *args],
            capture_output=True,
            text=True,
        )
        if p.returncode != expect_rc:
            self.fail(
                f"Expected rc={expect_rc}, got rc={p.returncode} for args={args}\n"
                f"STDOUT:\n{p.stdout}\nSTDERR:\n{p.stderr}"
            )
        return p

    def test_full_pheromone_lifecycle_and_split_brain_detection(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp)
            # Simulate git HEAD & reflog without requiring external git config
            (proj / ".git" / "refs" / "heads").mkdir(parents=True)
            (proj / ".git" / "logs").mkdir(parents=True)
            (proj / ".git" / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
            (proj / ".git" / "refs" / "heads" / "main").write_text("a1b2c3d4e5f60000\n", encoding="utf-8")
            (proj / ".git" / "logs" / "HEAD").write_text(
                "0000000 a1b2c3d4e5f60000 dev <dev@example.com> 1764400000 +0800\tcommit: feat(core): baseline commit\n",
                encoding="utf-8",
            )

            # 1. Init repository
            self._run(proj, "init", "--append-agents", "--with-claude")
            self.assertTrue((proj / "AGENTS.md").exists())
            self.assertTrue((proj / "CLAUDE.md").exists())
            self.assertTrue((proj / "docs" / "_archive" / ".gitkeep").exists())

            # 2. Setup rules with anchored & unanchored ⏳, plus local config drift
            (proj / "config").mkdir(parents=True, exist_ok=True)
            (proj / "config" / "rules.yaml").write_text(
                "tax_rate: 0.06 # ⏳[2026-11-29 -> docs/billing/x.md] anchored\n"
                "legacy_rule: true # ⏳ unanchored\n",
                encoding="utf-8",
            )
            (proj / "config" / "local.example.yaml").write_text(
                "api:\n  endpoint: https://example.com\n  timeout_sec: 30\nnew_section:\n  enabled: true\n",
                encoding="utf-8",
            )
            (proj / "config" / "local.yaml").write_text(
                "api:\n  endpoint: https://secret.internal\n",
                encoding="utf-8",
            )
            (proj / ".env.example").write_text("APP_PORT=8000\nNEW_WEBHOOK_URL=\n", encoding="utf-8")
            (proj / ".env").write_text("APP_PORT=8000\nSECRET_KEY=super_secret_do_not_print\n", encoding="utf-8")

            # 3. Create new pheromone
            self._run(
                proj, "new",
                "--domain", "billing",
                "--title", "发票口径评估",
                "--scope", "billing,recon",
                "--local-check", "config/local.yaml: 核对移除旧模板",
                "--date", "2026-11-29",
            )
            doc_rel = "docs/billing/2026-11-29-发票口径评估.md"
            doc_fp = proj / doc_rel
            self.assertTrue(doc_fp.exists())

            # Customize checklist: 1 done, 1 open, plus fenced code block `- [ ]` that must be ignored
            doc_fp.write_text(
                "---\n"
                "status: partial\n"
                "created: 2026-11-29\n"
                "baseline: a1b2c3d\n"
                "scope: [billing, recon]\n"
                "ttl_days: 14\n"
                "local_check:\n"
                '  - "config/local.yaml: 核对移除旧模板"\n'
                "---\n\n"
                "# 2026-11-29 发票口径评估\n\n"
                "- [x] (a1b2c3d) 已清理无争议规则\n"
                "- [ ] 待确认跨月暂估方案 A/B\n"
                "```markdown\n"
                "- [ ] 代码块里的示例不应被计入待办\n"
                "```\n",
                encoding="utf-8",
            )

            # Verify docs/superpowers/plans/ dated files are excluded from pheromone scan by default
            sp_plan = proj / "docs" / "superpowers" / "plans" / "2026-11-20-old-plan.md"
            sp_plan.parent.mkdir(parents=True, exist_ok=True)
            sp_plan.write_text("# Historical Plan\n- [ ] old step\n", encoding="utf-8")

            # 4. Sniff JSON & verify scope filtering + config drift without leaking secrets
            sniff_raw = self._run(proj, "sniff", "--json").stdout
            self.assertNotIn("super_secret_do_not_print", sniff_raw)
            self.assertNotIn("secret.internal", sniff_raw)
            sniff = json.loads(sniff_raw)

            self.assertEqual(len(sniff["active_pheromones"]), 1)
            p_info = sniff["active_pheromones"][0]
            self.assertEqual(p_info["open_count"], 1)
            self.assertEqual(p_info["done_count"], 1)
            self.assertEqual(p_info["open_items"], ["待确认跨月暂估方案 A/B"])

            self.assertEqual(sniff["inline_markers"]["total"], 2)
            self.assertEqual(sniff["inline_markers"]["unanchored_count"], 1)

            drift_files = {d["local_file"]: d["missing_keys"] for d in sniff["local_config_checks"]["schema_drift"]}
            self.assertIn("api.timeout_sec", drift_files["config/local.yaml"])
            self.assertIn("new_section", drift_files["config/local.yaml"])
            self.assertEqual(drift_files[".env"], ["NEW_WEBHOOK_URL"])
            self.assertEqual(len(sniff["local_config_checks"]["pheromone_local_alerts"]), 1)

            # Scope filter that doesn't match returns 0 active pheromones
            sniff_ui = json.loads(self._run(proj, "sniff", "--scope", "frontend", "--json").stdout)
            self.assertEqual(len(sniff_ui["active_pheromones"]), 0)

            # 5. Archive must refuse while open item remains
            self._run(proj, "archive", doc_rel, expect_rc=1)

            # 6. Mark final item [x] -> check --strict must flag unarchived completed pheromone
            doc_fp.write_text(doc_fp.read_text(encoding="utf-8").replace("- [ ] 待确认", "- [x] 待确认"), encoding="utf-8")
            self._run(proj, "check", "--strict", expect_rc=1)

            # 7. Archive -> moves to docs/_archive/billing/ and sniff shows 0 active pheromones
            self._run(proj, "archive", doc_rel, "--commit", "f9e8d7c")
            self.assertFalse(doc_fp.exists())
            archived_fp = proj / "docs" / "_archive" / "billing" / "2026-11-29-发票口径评估.md"
            self.assertTrue(archived_fp.exists())
            self.assertIn("status: archived", archived_fp.read_text(encoding="utf-8"))
            self.assertIn("resolved_by: f9e8d7c", archived_fp.read_text(encoding="utf-8"))

            sniff_after = json.loads(self._run(proj, "sniff", "--json").stdout)
            self.assertEqual(len(sniff_after["active_pheromones"]), 0)

    def test_desensitization_redline_check_blocks_sensitive_patterns(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp)
            self._run(proj, "init")
            bad_doc = proj / "docs" / "ops" / "2026-11-29-leak-test.md"
            bad_doc.parent.mkdir(parents=True, exist_ok=True)
            bad_doc.write_text(
                "---\nstatus: pending\ncreated: 2026-11-29\nbaseline: abc1234\nscope: [ops]\n---\n"
                "误贴了客户手机号 13812345678 和密钥 sk-proj1234567890abcdefghijklmnop\n",
                encoding="utf-8",
            )
            chk = json.loads(self._run(proj, "check", "--json", expect_rc=1).stdout)
            self.assertFalse(chk["passed"])
            self.assertGreaterEqual(len(chk["errors"]), 2)


if __name__ == "__main__":
    unittest.main()
