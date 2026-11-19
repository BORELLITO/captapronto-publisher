"""CAPTAPRONTO account isolation: local, deterministic, no Meta/API calls."""
from __future__ import annotations

import unittest

from motor_guard import validate_account_isolation


class AccountIsolationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.manifest = {
            "target_account": "@metodocaptapronto",
            "excluded_account": "@victorborelli.imoveis",
        }
        self.config = {"account": "@metodocaptapronto"}

    def test_canonical_identity_is_valid(self) -> None:
        validate_account_isolation(self.manifest, self.config)

    def test_typo_in_excluded_profile_is_blocked(self) -> None:
        self.manifest["excluded_account"] = "@victorborrelli.imoveis"
        with self.assertRaisesRegex(SystemExit, "perfil excluído"):
            validate_account_isolation(self.manifest, self.config)

    def test_missing_exclusion_is_blocked(self) -> None:
        self.manifest.pop("excluded_account")
        with self.assertRaisesRegex(SystemExit, "perfil excluído"):
            validate_account_isolation(self.manifest, self.config)

    def test_wrong_editorial_account_is_blocked(self) -> None:
        self.config["account"] = "@victorborelli.imoveis"
        with self.assertRaisesRegex(SystemExit, "configuração editorial"):
            validate_account_isolation(self.manifest, self.config)

    def test_wrong_manifest_target_is_blocked(self) -> None:
        self.manifest["target_account"] = "@victorborelli.imoveis"
        with self.assertRaisesRegex(SystemExit, "conta de destino"):
            validate_account_isolation(self.manifest, self.config)


if __name__ == "__main__":
    unittest.main()
