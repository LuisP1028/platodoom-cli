#!/usr/bin/env python3
"""Unit tests for Google Colab DBSC & rotated cookie profile synchronization."""

from __future__ import annotations

import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import scripts.provision_colab_serving as pcs


def _create_cookies_db(db_path: Path, cookies: list[tuple[str, str, int]]) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(db_path))
    try:
        con.execute(
            """
            CREATE TABLE IF NOT EXISTS cookies (
                host_key TEXT NOT NULL,
                name TEXT NOT NULL,
                last_update_utc INTEGER NOT NULL
            )
            """
        )
        con.execute("DELETE FROM cookies")
        con.executemany(
            "INSERT INTO cookies (host_key, name, last_update_utc) VALUES (?, ?, ?)",
            cookies,
        )
        con.commit()
    finally:
        con.close()


def _create_dbsc_db(db_path: Path, rows: list[tuple[str, bytes]]) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(db_path))
    try:
        con.execute(
            """
            CREATE TABLE IF NOT EXISTS dbsc_session_tbl (
                key TEXT PRIMARY KEY,
                proto BLOB NOT NULL
            )
            """
        )
        con.execute("DELETE FROM dbsc_session_tbl")
        con.executemany(
            "INSERT INTO dbsc_session_tbl (key, proto) VALUES (?, ?)",
            rows,
        )
        con.commit()
    finally:
        con.close()


class TestColabAuthDbscSync(unittest.TestCase):
    def test_forward_sync_copies_dbsc_trust_tokens_and_clears_stale_sidecars(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            fake_home = Path(td)
            profiles_root = fake_home / ".mcp-colab" / "chrome_profiles"
            auth_dir = profiles_root / "colab_auth_mock"
            auth_default = auth_dir / "Default"
            auth_default.mkdir(parents=True, exist_ok=True)

            (auth_dir / "Local State").write_text('{"profile": {}}', encoding="utf-8")
            (auth_default / "Preferences").write_text('{"a": 1}', encoding="utf-8")
            (auth_default / "Secure Preferences").write_text('{"b": 2}', encoding="utf-8")
            (auth_default / "Network Persistent State").write_text('{"net": 3}', encoding="utf-8")
            _create_cookies_db(
                auth_default / "Cookies",
                [
                    (".google.com", "SID", 1000),
                    (".google.com", "__Secure-1PSID", 1000),
                    (".google.com", "__Secure-1PSIDTS", 2000),
                ],
            )
            _create_dbsc_db(
                auth_default / "Device Bound Sessions",
                [
                    ("https://google.com", b"google-dbsc-proto"),
                    ("https://youtube.com", b"yt-dbsc-proto"),
                ],
            )
            _create_dbsc_db(
                auth_default / "Trust Tokens",
                [("https://google.com", b"tt-proto")],
            )

            # Pre-seed stale WAL/journal sidecars in the destination headless profile
            dst_default = profiles_root / "headless_testslug" / "Default"
            dst_default.mkdir(parents=True, exist_ok=True)
            stale_wal = dst_default / "Cookies-wal"
            stale_dbsc_journal = dst_default / "Device Bound Sessions-journal"
            stale_wal.write_bytes(b"corrupt-stale-wal")
            stale_dbsc_journal.write_bytes(b"corrupt-stale-journal")

            with mock.patch.object(pcs.Path, "home", return_value=fake_home):
                out_dir = pcs._sync_headless_browser_profile(fake_home, session_slug="testslug")

            self.assertEqual(out_dir, profiles_root / "headless_testslug")
            self.assertFalse(stale_wal.exists(), "Stale Cookies-wal must be removed before atomic replace")
            self.assertFalse(stale_dbsc_journal.exists(), "Stale DBSC journal must be removed before atomic replace")

            dbsc_state = pcs._inspect_dbsc_state(out_dir / "Default" / "Device Bound Sessions")
            self.assertIsNotNone(dbsc_state)
            self.assertEqual(dbsc_state["row_count"], 2)
            self.assertTrue(dbsc_state["has_google"])

            ck_state = pcs._inspect_google_cookie_state(out_dir / "Default" / "Cookies")
            self.assertIsNotNone(ck_state)
            self.assertTrue(ck_state["has_sid"])
            self.assertTrue(ck_state["has_psid"])
            self.assertEqual(ck_state["psidts_max_update_utc"], 2000)
            self.assertTrue((out_dir / "Default" / "Network Persistent State").is_file())
            self.assertTrue((out_dir / "Default" / "Trust Tokens").is_file())
            self.assertEqual((out_dir / "Default" / "Device Bound Sessions").stat().st_mode & 0o777, 0o600)

    def test_persist_writeback_updates_fresher_rotated_cookies_and_preserves_dbsc(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            profiles_root = Path(td) / "chrome_profiles"
            auth_default = profiles_root / "colab_auth_mock" / "Default"
            headless_dir = profiles_root / "headless_sess1"
            headless_default = headless_dir / "Default"

            _create_cookies_db(
                auth_default / "Cookies",
                [
                    (".google.com", "SID", 1000),
                    (".google.com", "__Secure-1PSID", 1000),
                    (".google.com", "__Secure-1PSIDTS", 2000),
                    (".google.com", "SIDCC", 2000),
                ],
            )
            _create_dbsc_db(
                auth_default / "Device Bound Sessions",
                [("https://google.com", b"v1"), ("https://youtube.com", b"yt1")],
            )

            # Headless session rotated PSIDTS & SIDCC forward to 5000
            _create_cookies_db(
                headless_default / "Cookies",
                [
                    (".google.com", "SID", 1000),
                    (".google.com", "__Secure-1PSID", 1000),
                    (".google.com", "__Secure-1PSIDTS", 5000),
                    (".google.com", "__Secure-3PSIDTS", 5000),
                    (".google.com", "SIDCC", 5100),
                ],
            )
            _create_dbsc_db(
                headless_default / "Device Bound Sessions",
                [("https://google.com", b"v2-rotated"), ("https://youtube.com", b"yt1")],
            )

            res = pcs._persist_headless_browser_auth_state(headless_dir, profiles_root=profiles_root)
            self.assertTrue(res["updated"])
            self.assertTrue(res["cookies_updated"])
            self.assertTrue(res["dbsc_updated"])

            canon_ck = pcs._inspect_google_cookie_state(auth_default / "Cookies")
            self.assertEqual(canon_ck["psidts_max_update_utc"], 5000)
            self.assertEqual(canon_ck["rotating_max_update_utc"], 5100)

            canon_dbsc = pcs._inspect_dbsc_state(auth_default / "Device Bound Sessions")
            self.assertEqual(canon_dbsc["row_count"], 2)
            self.assertTrue(canon_dbsc["has_google"])

    def test_persist_writeback_rejects_stale_or_unauthenticated_or_dbsc_downgrade(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            profiles_root = Path(td) / "chrome_profiles"
            auth_default = profiles_root / "colab_auth_mock" / "Default"
            headless_dir = profiles_root / "headless_stale"
            headless_default = headless_dir / "Default"

            _create_cookies_db(
                auth_default / "Cookies",
                [
                    (".google.com", "SID", 1000),
                    (".google.com", "__Secure-1PSID", 1000),
                    (".google.com", "__Secure-1PSIDTS", 9000),
                    (".google.com", "SIDCC", 9000),
                ],
            )
            _create_dbsc_db(
                auth_default / "Device Bound Sessions",
                [("https://google.com", b"canon-proto"), ("https://youtube.com", b"yt")],
            )

            # Case 1: Stale cookies + wiped DBSC (0 rows) must NEVER overwrite canonical
            _create_cookies_db(
                headless_default / "Cookies",
                [
                    (".google.com", "SID", 1000),
                    (".google.com", "__Secure-1PSID", 1000),
                    (".google.com", "__Secure-1PSIDTS", 3000),
                    (".google.com", "SIDCC", 9500),  # newer SIDCC, but older PSIDTS!
                ],
            )
            _create_dbsc_db(headless_default / "Device Bound Sessions", [])

            res_stale = pcs._persist_headless_browser_auth_state(headless_dir, profiles_root=profiles_root)
            self.assertFalse(res_stale["updated"])
            self.assertFalse(res_stale["cookies_updated"])
            self.assertFalse(res_stale["dbsc_updated"])
            self.assertEqual(pcs._inspect_google_cookie_state(auth_default / "Cookies")["psidts_max_update_utc"], 9000)
            self.assertEqual(pcs._inspect_dbsc_state(auth_default / "Device Bound Sessions")["row_count"], 2)

            # Case 2: Unauthenticated candidate (missing SID) must NEVER overwrite canonical
            _create_cookies_db(
                headless_default / "Cookies",
                [(".google.com", "__Secure-1PSIDTS", 99999)],
            )
            res_unauth = pcs._persist_headless_browser_auth_state(headless_dir, profiles_root=profiles_root)
            self.assertFalse(res_unauth["updated"])
            self.assertEqual(res_unauth["reason"], "candidate_unauthenticated")

            # Case 3: Active SingletonLock on colab_auth_mock must skip write-back
            _create_cookies_db(
                headless_default / "Cookies",
                [
                    (".google.com", "SID", 1000),
                    (".google.com", "__Secure-1PSID", 1000),
                    (".google.com", "__Secure-1PSIDTS", 99999),
                ],
            )
            os.symlink(f"localhost-{os.getpid()}", profiles_root / "colab_auth_mock" / "SingletonLock")
            res_busy = pcs._persist_headless_browser_auth_state(headless_dir, profiles_root=profiles_root)
            self.assertFalse(res_busy["updated"])
            self.assertEqual(res_busy["reason"], "canonical_profile_busy")


if __name__ == "__main__":
    unittest.main()
