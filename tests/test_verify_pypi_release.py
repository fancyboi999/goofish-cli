"""发布验证脚本的 MCP 握手必须能与当前 SDK 和本仓库 server 跑通（发布后才运行，CI 需提前覆盖）。"""

import asyncio
import importlib.util
import os
import sys
from pathlib import Path

from mcp import StdioServerParameters

spec = importlib.util.spec_from_file_location(
    "verify_pypi_release", Path(__file__).resolve().parents[1] / "scripts/verify_pypi_release.py"
)
verify_pypi_release = importlib.util.module_from_spec(spec)
spec.loader.exec_module(verify_pypi_release)


def test_mcp_handshake_against_local_server():
    params = StdioServerParameters(
        command=sys.executable, args=["-m", "goofish_cli.mcp_server"], env=os.environ.copy()
    )

    assert asyncio.run(verify_pypi_release.mcp_handshake(params, timeout=60)) >= 5
