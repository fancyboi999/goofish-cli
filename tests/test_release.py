"""发布与合规脚本：这些检查一旦失灵，问题会直接进入公开仓库或 PyPI。"""
from __future__ import annotations

import asyncio
import os
import sys

import pytest
from mcp import StdioServerParameters

from scripts import release_candidate, verify_pypi_release
from scripts.check_sensitive_identifiers import scan_text

# 拼接而成，避免本文件自己触发扫描。
ACCOUNT, TRACKNICK = "221" + "4350705775", "xy" + "575986224572"


@pytest.mark.parametrize("suffix", ["", " [skip ci]"])
def test_release_commit_on_main_never_skips_ci(suffix):
    assert release_candidate.merge_subject("chore(main): release 1.2.3" + suffix) == "chore(main): release 1.2.3"


@pytest.mark.parametrize("title", [
    "chore(main): release 1.2.3 [skip actions]", "chore(main): release 1.2.3-rc.1", "feat: release 1.2.3",
    "chore(main): release 1.2.3\n[skip ci]", "chore(main): release 1.2.3 [skip ci] [skip ci]",
])
def test_unexpected_release_titles_are_rejected(title):
    with pytest.raises(ValueError, match="标题"):
        release_candidate.merge_subject(title)


@pytest.mark.parametrize("text", [
    f'"unb": "{ACCOUNT}"', f"'cid':\n  '{ACCOUNT}'", f"senderUserId = {ACCOUNT}", f"Cookie: unb={ACCOUNT}", TRACKNICK,
    f'cookie("unb", "{ACCOUNT}")', f'generate_device_id("{ACCOUNT}")', f"{ACCOUNT}.PNM", f"{ACCOUNT}@goofish",
    f"goofish message send {ACCOUNT} {ACCOUNT} --text hi",
])
def test_real_account_identifiers_cannot_be_committed(text):
    assert scan_text("第一行\n" + text)[0][0] == 2


def test_placeholders_and_public_item_ids_are_allowed():
    assert scan_text('{"unb":"<masked-unb>","cid":"test-cid"}\ngoofish item get 1045171414271') == []


def test_release_verification_can_talk_to_the_real_server():
    params = StdioServerParameters(command=sys.executable, args=["-m", "goofish_cli.mcp_server"], env=os.environ.copy())
    assert asyncio.run(verify_pypi_release.mcp_handshake(params, timeout=9)) >= 5
