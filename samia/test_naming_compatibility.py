"""STAM/TIDE public naming must leave existing clients and stores usable."""

import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import re
import unittest
from unittest.mock import patch

from samia import _install_probe, cli
from samia.core.spine_cord import agnostic_parent


ROOT = Path(__file__).resolve().parents[1]


class NamingCompatibilityTests(unittest.TestCase):
    def test_console_entry_points_alias_same_code(self):
        section = (ROOT / "pyproject.toml").read_text().split("[project.scripts]", 1)[1]
        section = section.split("\n[", 1)[0]
        scripts = dict(re.findall(r'^([\w-]+)\s*=\s*"([^"]+)"', section, re.MULTILINE))
        for suffix in ("", "-init", "-mcp-server"):
            self.assertEqual(scripts[f"stam-tide{suffix}"], scripts[f"samia{suffix}"])

    def test_init_preserves_existing_store_and_wires_canonical_launcher(self):
        with tempfile.TemporaryDirectory() as temp:
            store = Path(temp)
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                self.assertEqual(cli.main(["init", "--memory-dir", temp]), 0)
                self.assertEqual(cli.init_main(["--memory-dir", temp]), 0)

            self.assertIn("stam-tide init", output.getvalue())
            self.assertIn('"command": "stam-tide-mcp-server"', output.getvalue())
            self.assertIn("claude mcp add asthenos-memory -- stam-tide-mcp-server", output.getvalue())
            self.assertIn("already initialized", output.getvalue())
            # Do not rename historical producer fields or MCP tool IDs.
            self.assertEqual(json.loads((store / "index.json").read_text())["created_by"],
                             "samia init")
            self.assertEqual(json.loads((store / "config.json").read_text())["mcp_server_name"],
                             "asthenos-memory")

    def test_compiler_intent_taxonomy_keeps_legacy_records_compatible(self):
        for intent in ("compile.mantle", "compile.anvil", "compile.ubeloer"):
            self.assertEqual(agnostic_parent(intent), "fix")

    def test_probe_recognizes_each_canonical_or_legacy_executable(self):
        for binary in ("stam-tide", "stam-tide-mcp-server", "samia", "samia-mcp-server"):
            with self.subTest(binary=binary), \
                    patch.object(_install_probe.importlib.util, "find_spec", return_value=None), \
                    patch.object(_install_probe.shutil, "which",
                                 side_effect=lambda name: "/synthetic/bin/" + name if name == binary else None):
                self.assertTrue(_install_probe.probe_package()["ok"])

    def test_probe_recommends_canonical_entry_points_without_reading_host(self):
        with tempfile.TemporaryDirectory() as temp, \
                patch.dict(os.environ, {"ASTHENOS_MEMORY_DIR": temp}), \
                patch.object(_install_probe, "probe_daemon", return_value={"ok": True, "optional": True}), \
                patch.object(_install_probe, "probe_mcp", return_value={"ok": True}):
            self.assertEqual(_install_probe.run_probe()["next_step"]["command"], "stam-tide init")

    def test_installer_canonical_legacy_explicit_path_precedence(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            env = {"PATH": os.environ["PATH"], "HOME": temp,
                   "STAM_TIDE_WITH_CLAUDE": "0", "STAM_TIDE_SERVICE": "0",
                   "STAM_TIDE_CUDA": "0", "STAM_TIDE_ENABLE_ARMS": "0"}

            def dry(**options):
                result = subprocess.run(["bash", str(ROOT / "install.sh"), "--dry-run", "--yes"],
                                        env=env | options, text=True, capture_output=True, check=True)
                self.assertIn("Dry-run complete. No changes made.", result.stdout)
                return result.stdout

            result = dry()
            self.assertIn(f"{home}/stam-tide_venv", result)
            self.assertIn(f"{home}/.local/share/samia/memory", result)
            self.assertEqual(list(home.iterdir()), [])
            (home / "samia_venv").mkdir()
            old_store = home / ".local/share/samia/memory"
            old_store.mkdir(parents=True)
            sentinel = old_store / "synthetic-node"
            sentinel.write_text("unchanged")
            result = dry()
            self.assertIn(f"{home}/samia_venv", result)
            self.assertIn(str(old_store), result)
            self.assertEqual(sentinel.read_text(), "unchanged")

            result = dry(SAMIA_VENV="/legacy-override", SAMIA_WITH_LLM="1")
            self.assertIn("/legacy-override  [env]", result)
            self.assertIn("With LLM extras:     ON", result)
            result = dry(SAMIA_VENV="/legacy-override", STAM_TIDE_VENV="/new-override",
                         SAMIA_WITH_LLM="1", STAM_TIDE_WITH_LLM="0",
                         ASTHENOS_MEMORY_DIR="/explicit-store")
            self.assertIn("/new-override  [env]", result)
            self.assertNotIn("/legacy-override", result)
            self.assertIn("/explicit-store", result)
            self.assertIn("With LLM extras:     OFF", result)
            self.assertEqual(sentinel.read_text(), "unchanged")


if __name__ == "__main__":
    unittest.main()
