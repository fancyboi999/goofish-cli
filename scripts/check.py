"""本地、PR 和发布共用的全部检查，互不依赖的部分并行。

测试跑在刚构建的 wheel 上，依赖版本取自 uv.lock：漏打包的文件会在这里暴露，
通过检查的 dist/ 就是要发布的产物。
"""
from __future__ import annotations

import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PYTHONS = ("3.11", "3.12")


def run(name: str, *commands: list[str], **env: str) -> bool:
    """依次执行一组命令，结束后一次性输出，避免并行日志交错。"""
    started, output, code = time.monotonic(), "", 0
    for command in commands:
        result = subprocess.run(
            command, cwd=ROOT, env={**os.environ, **env}, text=True,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        )
        output, code = result.stdout, result.returncode
        if code:
            break
    print(f"{'失败' if code else '通过'} {name} {time.monotonic() - started:.1f}s\n{output}", flush=True)
    return code == 0


def main() -> int:
    with ThreadPoolExecutor() as pool:
        built = pool.submit(run, "构建", ["uv", "build", "--clear"])

        def test(version: str) -> bool:
            env = {"UV_PROJECT_ENVIRONMENT": str(ROOT / "build" / f"python-{version}")}
            python = f"{env['UV_PROJECT_ENVIRONMENT']}/bin/python"
            ready = run(
                f"依赖 {version}",
                ["uv", "sync", "--quiet", "--locked", "--extra", "dev", "--no-install-project", "--python", version],
                **env,
            )
            if not ready or not built.result():
                return False
            wheel = str(next((ROOT / "dist").glob("*.whl")))
            return run(
                f"测试 {version}",
                ["uv", "pip", "install", "--python", python, "--no-deps", "--reinstall", wheel],
                [python, "-m", "ruff", "check", "."],
                [python, "-m", "pytest", "-q", "--durations=3"],
            )

        results = [
            built,
            *(pool.submit(test, version) for version in PYTHONS),
            pool.submit(run, "敏感标识", [sys.executable, "scripts/check_sensitive_identifiers.py"]),
            pool.submit(run, "版本契约", [sys.executable, "scripts/release_metadata.py", "--check"]),
            pool.submit(run, "OpenClaw 插件", ["npm", "test"]),
        ]
    return 0 if all(result.result() for result in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
