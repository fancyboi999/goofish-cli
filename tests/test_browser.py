"""浏览器域：商品详情、搜索、启动与复用、导入登录态、扫码登录。

替身只有两处：Playwright 启动的浏览器、浏览器里的闲鱼页面。
"""
from __future__ import annotations

import asyncio
import json
import sys
import time
from contextlib import asynccontextmanager
from http.cookiejar import CookieJar
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest
from playwright.async_api import Error as PlaywrightError
from typer.testing import CliRunner

from goofish_cli.cli import app
from goofish_cli.commands.item import view as view_command
from goofish_cli.commands.item.get import get
from goofish_cli.commands.search import search as search_command
from goofish_cli.core import browser, browser_cookie, browser_host
from goofish_cli.core.browser import goofish_page
from goofish_cli.core.errors import (
    AuthRequiredError,
    BrowserDisplayError,
    BrowserNotFoundError,
    GoofishError,
    RiskControlError,
)
from goofish_cli.core.item_page import ItemResponse, read_item_page
from goofish_cli.core.session import Session, write_cookies_json

from .conftest import Request, Response, Tab, showing

view, search = view_command.view, search_command.search
runner = CliRunner()


# ── 商品详情 ──────────────────────────────────────────────

DETAIL = "mtop.taobao.idle.pc.detail"


def detail(item_id="123", ret="SUCCESS::调用成功", seller=None, **item):
    item = {"itemId": item_id, "title": "机械 键盘", "soldPrice": "99.5", **item}
    return {"ret": [ret], "data": {"itemDO": item, "sellerDO": seller or {}}}


def answer(body, *, asked="123", status=200, **request):
    return Response(Request(DETAIL, {"itemId": asked}, **request), body, status)


def test_item_view_shows_what_a_buyer_sees(monkeypatch):
    body = detail(
        desc="九成新\n\n 自用", soldPrice="0", defaultPrice=False, originalPrice="199", transportFee="0.00",
        itemStatusStr="在线", wantCnt=0, browseCnt=12,
        itemLabelExtList=[{"propertyText": "成色", "text": "几乎全新"}, {"propertyText": "品牌", "text": "某牌"}],
        imageInfos=[{"url": "https://img/1"}, {"url": "https://img/2"}],
        seller={"nick": "卖家", "sellerId": 42, "city": "杭州", "itemCount": 7, "zhimaLevelInfo": {"levelName": "极好"}},
    )
    monkeypatch.setattr(view_command, "goofish_page", showing(Tab(answer(f" mtopjsonp1({json.dumps(body)});"))))
    result = view("123")
    expected = {
        "title": "机械 键盘", "description": "九成新 自用", "price": "¥0", "original_price": "199", "freight": "0.00",
        "status": "在线", "want_count": "0", "browse_count": "12", "condition": "几乎全新", "brand": "某牌",
        "image_urls": ["https://img/1", "https://img/2"], "seller_name": "卖家", "seller_id": "42", "location": "杭州",
        "seller_item_count": 7, "seller_credit": "极好", "seller_url": "https://www.goofish.com/personal?userId=42",
    }
    assert {key: result[key] for key in expected} == expected


def test_item_get_returns_typed_fields_and_optional_raw(account, gateway):
    body = detail(
        wantCnt="0", defaultPrice=True, skuList=[
            {"propertyList": [{"valueText": "黑"}, {"actualValueText": "大"}], "priceInCent": "1250", "quantity": "3"},
        ],
    )["data"]
    gateway.on(DETAIL, body)
    result = get("123")
    assert (result["price"], result["price_kind"], result["want_count"]) == ("99.5", "negotiable", 0)
    assert result["sku_list"] == [{"label": "黑 / 大", "price": "12.5", "quantity": 3}]
    assert result["raw"]["data"] == body
    assert "raw" not in get("123", compact=True)


def test_malformed_item_id_never_opens_a_browser():
    with pytest.raises(GoofishError, match="必须是数字"):
        view("123&x=1")


async def test_only_the_genuine_response_for_the_requested_item_is_used():
    tab = Tab(
        answer(detail(title="伪造"), host="h5api.m.goofish.com.example.com"),
        answer(detail("456", title="推荐商品"), asked="456"),
        answer(detail(title="目标")),
    )
    assert (await read_item_page(tab, "123"))["data"]["itemDO"]["title"] == "目标"
    assert not any(tab.listeners.values())


@pytest.mark.parametrize("body", [
    detail("456"),
    detail(ret="SUCCESSFUL::伪成功"),
    detail(imageInfos="不是列表"),
    detail(seller="不是对象"),
    {"ret": [], "data": {}},
    {"ret": ["SUCCESS::"], "data": {}},
    "<html>",
])
async def test_unverifiable_details_are_errors_not_items(body):
    with pytest.raises(GoofishError):
        await read_item_page(Tab(answer(body)), "123")


async def test_token_rotation_inside_the_page_is_not_a_failure():
    expired = answer(detail(ret="FAIL_SYS_TOKEN_EXOIRED::令牌过期"))
    interrupted = answer(PlaywrightError("导航取消了读取"))
    assert await read_item_page(Tab(expired, interrupted, answer(detail())), "123")
    with pytest.raises(AuthRequiredError):
        await read_item_page(Tab(expired), "123", timeout=0.02)


async def test_verification_is_left_to_the_user_and_ends_at_the_deadline():
    risk = answer(detail(ret="RGV587_ERROR::SM"))
    with pytest.raises(RiskControlError, match="人工验证"):
        await read_item_page(Tab(risk), "123")

    async def verify(*later):
        tab = Tab()
        observer = ItemResponse(tab, "123")
        try:
            tab.respond(risk, *later)
            return await observer.wait(0.05, allow_verification=True)
        finally:
            await observer.close()

    assert await verify(answer(detail()))
    with pytest.raises(RiskControlError):
        await verify(risk)


# ── 搜索 ──────────────────────────────────────────────────

SEARCH = "mtop.taobao.idlemtopsearch.pc.search"


def card(item_id, **fields):
    content = {"itemId": item_id, "title": f"商品{item_id}", "price": [{"type": "integer", "text": "10"}], **fields}
    return {"data": {"item": {"main": {"exContent": content}}}}


def results(*cards, **control):
    cards = [c if isinstance(c, dict) else card(c) for c in cards]
    control = {"hasItems": True, "numFound": len(cards), **control}
    return {"ret": ["SUCCESS::"], "data": {"resultList": cards, "resultInfo": {"searchResControlFields": control}}}


class SearchSite(Tab):
    """按页应答的搜索页。每一页是商品 ID 列表、失败业务码、原始响应体或浏览器异常。"""

    def __init__(self, *pages, visits=None):
        super().__init__()
        self.pages, self.visits, self.number, self.opened = pages, visits, 1, 0

    def body(self, number):
        page = self.pages[number - 1]
        if isinstance(page, str):
            return {"ret": [page]}
        return results(*page) if isinstance(page, list) else page

    def show(self, number):
        body = self.body(number)
        if isinstance(body, Exception):
            raise body
        self.number = number
        request = Request(SEARCH, {"keyword": "键盘", "pageNumber": number})
        self.respond(Response(request, body))

    async def goto(self, url, **_):
        self.opened += 1
        if self.visits:
            self.pages = self.visits.pop(0)
        self.show(1)

    def first(self, number):
        rows = self.body(number).get("data", {}).get("resultList") or [card("")]
        return str(rows[0]["data"]["item"]["main"]["exContent"]["itemId"])

    async def evaluate(self, script, argument=None):
        if script == search_command._PAGINATION_JS:
            return {"hasNext": self.number < len(self.pages), "totalPages": len(self.pages)}
        if script == search_command._WAIT_PAGE_CHANGE_JS:
            assert argument == self.first(self.number - 1), "翻页等待的基准不是上一页的首张卡片"
            return self.first(self.number) != argument
        if script == search_command._EXTRACT_JS:
            return {"items": [{"title": "页面推荐", "url": "/item?id=999"}], "empty": False}

    def locator(self, _):
        return self

    def nth(self, _):
        return self

    async def click(self, **_):
        self.show(self.number + 1)


@pytest.fixture
def site(monkeypatch, instant):
    def install(*pages, **options):
        tab = SearchSite(*pages, **options)
        monkeypatch.setattr(search_command, "goofish_page", showing(tab))
        return tab

    return install


def ids(result):
    return [item["item_id"] for item in result["items"]]


@pytest.mark.parametrize(("options", "found", "fetched", "reason"), [
    ({}, ["1", "2"], 1, "pages_reached"),
    ({"pages": 3}, ["1", "2", "3", "4"], 3, "pages_reached"),
    ({"pages": 9}, ["1", "2", "3", "4"], 3, "last_page"),
    ({"pages": 9, "limit": 3}, ["1", "2", "3"], 2, "limit"),
])
def test_search_collects_each_item_once_across_pages(site, options, found, fetched, reason):
    site([1, 2], [2, 3], [3, 4])
    result = search("键盘", **options)
    assert ids(result) == found
    assert [item["rank"] for item in result["items"]] == list(range(1, len(found) + 1))
    assert (result["pages_fetched"], result["pages_total"], result["stopped_reason"]) == (fetched, 3, reason)
    assert result["complete"]


def test_search_reads_card_fields_by_meaning(site):
    tags = {
        "r2": {"tagList": [{"data": {"propertyText": "成色", "content": "几乎全新"}},
                           {"data": {"propertyText": "品牌", "content": "某牌"}},
                           {"data": {"type": "img", "content": "图标"}}]},
        "r3": {"tagList": [{"data": {"type": "strikethroughText", "content": "¥199"}}]},
        "r4": {"tagList": [{"data": {"content": "百分百好评"}}]},
    }
    site([card(1, fishTags=tags, area="杭州", userNickName="卖家", detailParams={"soldPrice": "88.8"}),
          card(2, price=[{"type": "sign", "text": "¥"}, {"type": "integer", "text": "1"}, {"type": "decimal", "text": ".50"},
                         {"type": "unit", "text": "万"}]),
          card("abc")])
    first, second = search("键盘")["items"]
    expected = {"price": "¥88.8", "original_price": "¥199", "condition": "几乎全新", "brand": "某牌", "badge": "百分百好评",
                "location": "杭州", "seller_nick": "卖家", "url": "https://www.goofish.com/item?id=1"}
    assert {key: first[key] for key in expected} == expected
    assert (second["price"], second["condition"]) == ("¥1.50", None)


def test_recommendations_are_never_reported_as_matches(site):
    site(results(5, hasItems=False))
    result = search("键盘")
    assert result["items"] == []
    assert (result["result_kind"], result["recommendations_present"]) == ("empty", True)


@pytest.mark.parametrize(("page", "error", "code"), [
    ("RGV587_ERROR::SM", "blocked", 76),
    ("FAIL_SYS_SESSION_EXPIRED::", "authentication_required", 77),
    ("FAIL_BIZ::拒绝", "search_response_rejected", 1),
    ({"ret": ["SUCCESS::"], "data": {}}, "schema_changed", 1),
    (PlaywrightError("页面崩溃"), "browser_error", 1),
    ([1, 2], "page_stale", 1),
])
def test_interrupted_paging_keeps_results_but_reports_failure(site, page, error, code):
    site([1, 2], page)
    result = runner.invoke(app, ["search", "items", "键盘", "--pages", "2", "--format", "json"])
    data = json.loads(result.stdout)
    assert (result.exit_code, data["errors"][0]["error_type"], data["complete"]) == (code, error, False)
    assert ids(data) == ["1", "2"]


def test_page_without_new_items_ends_the_search(site):
    site([1, 2], [2, 1], [3])
    result = search("键盘", pages=3)
    assert (ids(result), result["stopped_reason"], result["complete"]) == (["1", "2"], "no_new", True)


def test_transient_login_wall_is_retried_once(site):
    wall = ["FAIL_SYS_SESSION_EXPIRED::"]
    site(visits=[wall, [[1]]])
    assert ids(search("键盘")) == ["1"]
    tab = site(visits=[wall, wall, [[1]]])
    with pytest.raises(AuthRequiredError):
        search("键盘")
    assert tab.opened == 2


@pytest.mark.parametrize(("page", "message"), [
    ("RGV587_ERROR::SM", "风控"), ("FAIL_BIZ::拒绝", "拒绝"), ({"ret": ["SUCCESS::"], "data": {}}, "响应结构"),
])
def test_first_page_failure_is_an_error_not_an_empty_result(site, page, message):
    tab = site(page)
    with pytest.raises(GoofishError, match=message):
        search("键盘")
    assert tab.opened == 1


def test_late_response_from_the_previous_page_is_ignored(site):
    tab = site([1], [2])
    late = Request(SEARCH, {"keyword": "键盘", "pageNumber": 1})
    show = tab.show

    def show_with_late_response(number):
        if number == 1:
            tab.emit("request", late)
        else:
            tab.emit("response", Response(late, results(9)))
        show(number)

    tab.show = show_with_late_response
    assert ids(search("键盘", pages=2)) == ["1", "2"]


# ── 启动与复用 ────────────────────────────────────────────


class Context:
    def __init__(self):
        self.pages, self.closed, self.on_close, self.jar = [], False, [], []

    def on(self, _event, handler):
        self.on_close.append(handler)

    async def new_page(self):
        self.pages.append(Tab(context=self))
        return self.pages[-1]

    async def add_cookies(self, cookies):
        self.jar += cookies

    async def cookies(self):
        return self.jar

    async def add_init_script(self, _):
        pass

    async def close(self):
        self.closed = True
        for handler in self.on_close:
            handler()


class Chrome:
    """代替 Playwright 真正启动的浏览器进程。"""

    def __init__(self):
        self.launches, self.contexts, self.error = [], [], None
        self.prepare = lambda context: None

    @asynccontextmanager
    async def playwright(self):
        yield SimpleNamespace(chromium=self)

    async def launch_persistent_context(self, **options):
        assert Path(options["user_data_dir"]).is_dir()
        self.launches.append(options)
        if self.error:
            raise PlaywrightError(self.error)
        self.contexts.append(Context())
        self.prepare(self.contexts[-1])
        return self.contexts[-1]

    @property
    def users(self):
        """每次启动注入的账号。"""
        return [next((c["value"] for c in x.jar if c["name"] == "unb"), None) for x in self.contexts]


@pytest.fixture
def chrome(home, monkeypatch):
    fake = Chrome()
    monkeypatch.setattr("playwright.async_api.async_playwright", fake.playwright)
    monkeypatch.setattr(browser, "PROFILES_PARENT", home / "profiles")
    monkeypatch.setenv("GOOFISH_HEADLESS", "1")
    return fake


async def visit():
    async with goofish_page() as page:
        return page


def test_each_command_gets_its_own_browser_and_leaves_nothing_behind(account, chrome, home):
    asyncio.run(visit())
    asyncio.run(visit())
    assert len({options["user_data_dir"] for options in chrome.launches}) == 2
    assert all(context.closed for context in chrome.contexts)
    assert list((home / "profiles").iterdir()) == []
    assert chrome.launches[0]["channel"] == "chrome"


def test_missing_login_never_opens_a_browser(chrome):
    with pytest.raises(AuthRequiredError):
        asyncio.run(visit())
    assert chrome.launches == []


def test_cookies_keep_their_original_domain_and_path(home, chrome):
    records = [
        {"name": "same", "value": "a", "domain": ".goofish.com", "path": "/im"},
        {"name": "same", "value": "b", "domain": ".taobao.com", "path": "/"},
        *({"name": n, "value": "v", "domain": "", "path": ""} for n in ("unb", "_m_h5_tk", "cookie2")),
    ]
    write_cookies_json(home / "cookies.json", records)
    asyncio.run(visit())
    assert {(c["name"], c["value"], c["domain"], c["path"]) for c in chrome.contexts[0].jar} == {
        ("same", "a", ".goofish.com", "/im"), ("same", "b", ".taobao.com", "/"),
        # 没有来源信息的旧记录：签名链路归淘宝域，其余归闲鱼域。
        ("unb", "v", ".goofish.com", "/"), ("_m_h5_tk", "v", ".taobao.com", "/"), ("cookie2", "v", ".taobao.com", "/"),
    }


def test_browser_choice_follows_the_environment(monkeypatch, tmp_path):
    monkeypatch.setenv("GOOFISH_CHROME_CHANNEL", "msedge")
    assert browser.browser_launch_options() == {"channel": "msedge"}
    monkeypatch.setenv("GOOFISH_CHROME_CHANNEL", "")
    assert browser.browser_launch_options() == {}
    path = tmp_path / "chrome"
    monkeypatch.setenv("GOOFISH_CHROME_PATH", str(path))
    with pytest.raises(BrowserNotFoundError):
        browser.browser_launch_options()
    path.touch()
    assert browser.browser_launch_options() == {"executable_path": str(path)}


@pytest.mark.parametrize(("message", "error", "advice"), [
    ("Chromium distribution 'chrome' is not found at /opt", BrowserNotFoundError, "GOOFISH_CHROME_PATH"),
    ("Executable doesn't exist at /x\nplaywright install", BrowserNotFoundError, "playwright install chromium"),
    ("Host system is missing dependencies: playwright install-deps", PlaywrightError, "install-deps"),
])
def test_launch_failures_point_to_the_right_fix(account, chrome, home, message, error, advice):
    chrome.error = message
    with pytest.raises(error, match=advice):
        asyncio.run(visit())
    assert list((home / "profiles").iterdir()) == []


@pytest.fixture
def linux(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "platform", "linux")
    for name in ("GOOFISH_HEADLESS", "DISPLAY", "WAYLAND_DISPLAY"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("PATH", str(tmp_path))
    return tmp_path


def test_linux_without_a_display_explains_the_options(account, chrome, linux):
    with pytest.raises(BrowserDisplayError, match="GOOFISH_HEADLESS=1"):
        asyncio.run(visit())
    assert chrome.launches == []


def test_linux_uses_a_private_virtual_display_and_stops_it(account, chrome, linux):
    log = linux / "stopped"
    (linux / "Xvfb").write_text(
        f"#!{sys.executable} -S\nimport os, signal, sys, time\n"
        f"signal.signal(signal.SIGTERM, lambda *_: (open({str(log)!r}, 'w'), os._exit(0)))\n"
        "os.write(int(sys.argv[2]), b'99\\n')\ntime.sleep(30)\n"
    )
    (linux / "Xvfb").chmod(0o755)
    asyncio.run(visit())
    assert chrome.launches[0]["env"]["DISPLAY"] == ":99"
    assert log.exists()


@pytest.fixture
def shared(account, chrome):
    host = browser_host.start(60)
    yield host
    browser_host.stop()
    assert all(context.closed for context in chrome.contexts)


def test_mcp_reuses_one_browser_with_a_tab_per_call(shared, chrome):
    async def two_at_once():
        async with goofish_page() as a, goofish_page() as b:
            return a is not b and a.context is b.context

    assert browser_host.run_async(two_at_once())
    browser_host.run_async(visit())
    assert len(chrome.launches) == 1
    assert chrome.contexts[0].pages == []


def test_switching_accounts_never_reuses_the_old_login(shared, chrome, home):
    def switch(user):
        write_cookies_json(home / "cookies.json", {"unb": user, "_m_h5_tk": "tk_1", "cookie2": "c"})

    async def switch_during_a_call():
        async with goofish_page():
            switch("u2")
            await visit()
            assert not chrome.contexts[0].closed

    browser_host.run_async(switch_during_a_call())
    assert chrome.users == ["u1", "u2"]
    browser_host.run_async(visit())
    assert chrome.contexts[0].closed
    assert chrome.users == ["u1", "u2", "u2"]


def test_shared_browser_restarts_after_the_user_closes_it(shared, chrome):
    browser_host.run_async(visit())
    browser_host.run_async(chrome.contexts[0].close())
    browser_host.run_async(visit())
    assert len(chrome.launches) == 2


def test_isolated_logins_stay_out_of_the_shared_browser(shared, chrome):
    async def isolated():
        async with goofish_page(cookies={"unb": "other"}):
            pass

    browser_host.run_async(visit())
    browser_host.run_async(isolated())
    assert chrome.users == ["u1", "other"]
    assert not chrome.contexts[0].closed


def test_idle_shared_browser_closes_itself(account, chrome):
    browser_host.start(0.01)
    try:
        browser_host.run_async(visit())
        deadline = time.monotonic() + 2
        while not chrome.contexts[0].closed and time.monotonic() < deadline:
            time.sleep(0.005)
        assert chrome.contexts[0].closed
    finally:
        browser_host.stop()


@pytest.mark.parametrize(("value", "seconds"), [("", 300), ("abc", 300), ("5", 5), ("-1", 0)])
def test_idle_time_is_configurable(monkeypatch, value, seconds):
    monkeypatch.setenv(browser_host.IDLE_ENV, value)
    assert browser_host.idle_seconds_from_env() == seconds
    if not seconds:
        assert browser_host.start() is None


# ── 从本机浏览器导入登录态 ────────────────────────────────


@pytest.fixture
def installed(monkeypatch):
    """本机装了哪些浏览器、各自存着哪些 cookie。"""

    def install(**browsers):
        module = ModuleType("browser_cookie3")
        for name, cookies in browsers.items():

            def loader(domain_name="", cookies=cookies):
                if isinstance(cookies, Exception):
                    raise cookies
                return [SimpleNamespace(name=n, value=v, domain=d, path="/") for n, v, d in cookies] or CookieJar()

            setattr(module, name, loader)
        monkeypatch.setitem(sys.modules, "browser_cookie3", module)
        browser_cookie.available_browsers.cache_clear()

    def no_subprocess(*_, **__):
        raise OSError("测试不启动子进程")

    monkeypatch.setattr(browser_cookie.subprocess, "run", no_subprocess)
    yield install
    browser_cookie.available_browsers.cache_clear()


LOGGED_IN = [("unb", "u9", ".goofish.com"), ("_m_h5_tk", "tk_9", ".taobao.com")]


def test_import_finds_the_logged_in_browser_and_takes_only_alibaba_cookies(home, installed):
    installed(
        chrome=PermissionError("数据库被锁"), edge=LOGGED_IN[:1], safari=[],
        firefox=[*LOGGED_IN, ("bank", "secret", ".bank.example.com")],
    )
    result = runner.invoke(app, ["auth", "login", "--format", "json"])
    assert json.loads(result.stdout)["source"] == "browser:firefox"
    assert {(c["name"], c["domain"]) for c in Session.load().cookie_records} == {
        ("unb", ".goofish.com"), ("_m_h5_tk", ".taobao.com"),
    }


@pytest.mark.parametrize(("name", "message"), [
    ("auto", "所有浏览器都没找到"), ("edge", "edge 里没找到"), ("netscape", "不认识的浏览器"),
])
def test_failed_import_explains_why(home, installed, name, message):
    installed(edge=LOGGED_IN[:1])
    result = runner.invoke(app, ["auth", "login", "--browser", name])
    assert (result.exit_code, message in result.output) == (77, True)
    assert not (home / "cookies.json").exists()


# ── 扫码登录 ──────────────────────────────────────────────


@pytest.fixture
def login_page(chrome, instant):
    """手机确认后，登录页下发 `granted` 里的 cookie。"""
    granted = []

    class Frame:
        url = "https://passport.goofish.com/mini_login.htm"

        async def wait_for_selector(self, *_, **__):
            pass

    def prepare(context):
        page = Tab(context=context)
        page.frames = [Frame()]
        context.pages.append(page)
        polls = []

        async def cookies():
            polls.append(1)
            return granted if len(polls) > 2 else granted[:1]

        context.cookies = cookies

    chrome.prepare = prepare
    return granted


def test_qr_login_starts_clean_and_waits_for_the_full_session(account, home, chrome, login_page):
    login_page += [
        {"name": n, "value": f"new-{n}", "domain": ".goofish.com", "path": "/"} for n in ("unb", "_m_h5_tk", "cookie2")
    ]
    result = runner.invoke(app, ["auth", "login", "--qr", "--format", "json"])
    assert json.loads(result.stdout)["unb"] == "new-unb"
    assert chrome.users == [None]
    assert Session.load().unb == "new-unb"


def test_qr_login_timeout_keeps_the_existing_login(account, chrome, login_page, monkeypatch):
    monkeypatch.setenv("GOOFISH_QR_TIMEOUT", "0")
    assert runner.invoke(app, ["auth", "login", "--qr"]).exit_code == 77
    assert Session.load().unb == "u1"


def test_qr_login_without_a_browser_says_so(chrome):
    chrome.error = "Chromium distribution 'chrome' is not found at /opt"
    result = runner.invoke(app, ["auth", "login", "--qr"])
    assert result.exit_code == 1
    assert "找不到可用的浏览器" in result.output
