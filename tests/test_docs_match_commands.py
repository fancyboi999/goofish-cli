"""README 命令表和 skills 里的工具调用必须与命令注册表一致，否则 Agent 会照着过时文档调用失败。"""
import inspect
import re
from pathlib import Path

import pytest

from goofish_cli.core.registry import discover, iter_commands

ROOT = Path(__file__).resolve().parents[1]
SKILL_DOCS = sorted((ROOT / "skills").rglob("*.md"))
TOOL_INDEX = ROOT / "skills/goofish-overview/references/mcp-tools-index.md"


@pytest.fixture(scope="module")
def commands():
    discover()
    return list(iter_commands())


@pytest.fixture(scope="module")
def tools(commands):
    return {f"{c.namespace}_{c.name}".replace("-", "_"): c for c in commands}


def _problems(text: str, tools: dict) -> list[str]:
    """找出 `工具名(参数=...)` 示例里不存在的参数，以及漏写的必填参数。"""
    found = []
    pattern = rf"\b({'|'.join(tools)})\(((?:[^()]|\([^()]*\))*)\)"
    for name, body in re.findall(pattern, text):
        body = re.sub(r"#.*", "", body)
        used = set(re.findall(r"(?<![\w.])([a-z_]+)\s*=(?!=)", body))
        params = inspect.signature(tools[name].func).parameters
        if unknown := used - params.keys():
            found.append(f"{name} 没有参数 {sorted(unknown)}")
        # 只写位置参数的简写（如 item_view(item_id)）不判断必填项
        required = {n for n, p in params.items() if p.default is p.empty}
        if used and (missing := required - used):
            found.append(f"{name} 漏了必填参数 {sorted(missing)}")
    return found


def test_readme_table_matches_registry(commands):
    rows = re.findall(r"^\| `([a-z]+ [a-z-]+)` \|.*\| (✅|❌) \|$", (ROOT / "README.md").read_text("utf-8"), re.M)
    assert sorted(rows) == sorted((f"{c.namespace} {c.name}", "✅" if c.write else "❌") for c in commands)


def test_tool_index_covers_business_tools(tools):
    listed = set(re.findall(r"^\| `([a-z_]+)` \|", TOOL_INDEX.read_text("utf-8"), re.M))
    # skills_install 由用户在终端执行，不放进给 Agent 看的速查表
    assert listed == tools.keys() - {"skills_install"}


@pytest.mark.parametrize("path", SKILL_DOCS, ids=lambda p: str(p.relative_to(ROOT)))
def test_skill_tool_calls_match_signatures(path, tools):
    text = path.read_text("utf-8")
    unknown = set(re.findall(r"mcp__goofish__([a-z_]+)", text)) - tools.keys()
    assert not unknown, f"不存在的工具：{sorted(unknown)}"
    assert not _problems(text, tools)


@pytest.mark.parametrize(("example", "expected"), [
    ('search_items(\n    keyword="镜头",  # 价格(元) filter=x\n)', ["search_items 没有参数 ['keyword']", "search_items 漏了必填参数 ['query']"]),
    ('message_send(cid=..., text="在的")', ["message_send 漏了必填参数 ['toid']"]),
    ("message_send(cid=a, toid=b, text=JSON.stringify(x))", []),
    ("item_view(item_id)", []),
])
def test_example_checker_catches_wrong_arguments(tools, example, expected):
    assert _problems(example, tools) == expected
