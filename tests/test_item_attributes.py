import json
from copy import deepcopy
from unittest.mock import Mock

import pytest
from typer.testing import CliRunner

from goofish_cli.cli import app
from goofish_cli.commands.item import publish as pub
from goofish_cli.commands.item import update as upd
from goofish_cli.core.errors import GoofishError
from goofish_cli.core.item_attributes import build_labels, normalize_properties, validate_title

CAT = {"cat_id": "10", "cat_name": "散热器", "channel_cat_id": "20"}
# Small synthetic fixtures mirroring the recorded recommendation/editDetail shapes.
OPTIONS = {"categoryPredictResult": {"channelCatId": "20", "catName": "散热器"},
    "cardList": [{"cardData": {"propertyId": "-10000", "propertyName": "分类", "valuesList": [
        {"channelCatId": "20", "catName": "散热器", "isClicked": "1"}]}},
        {"cardData": {"propertyId": 1, "propertyName": "品牌", "required": "1",
            "valuesList": [{"valueId": 2, "valueName": "雅浚", "channelCatId": "20",
                            "transportData": {"valueId": "2", "valueName": "雅浚", "channelCateId": "20"}},
                           {"valueId": 3, "valueName": "其他"}]}}]}
CATEGORY_LABEL = {"propertyId": "-10000", "valueId": "20", "channelCateId": "20",
    "isUserClick": "0", "labelType": "common", "from": "newPublishChoice", "text": "散热器",
    "properties": "-10000##分类:20##散热器"}
SELECTED = {"propertyId": "1", "valueId": "2", "channelCateId": "20", "isUserClick": "1",
    "labelType": "common", "from": "newPublishChoice", "text": "雅浚", "properties": "1##品牌:2##雅浚"}
OLD = [{**SELECTED, "valueId": "3", "text": "其他", "properties": "1##品牌:3##其他", "labelId": "42"},
       {"propertyId": "9", "valueId": "8", "channelCateId": "20", "text": "保留", "properties": "9##成色:8##保留"},
       {**CATEGORY_LABEL, "labelId": "43"}]


@pytest.mark.parametrize("title", ["a" * 60, "字" * 30, "字" * 29 + "ab"])
def test_title_boundary(title):
    validate_title(title)


@pytest.mark.parametrize("title,match", [("字" * 30 + "a", "61"), ("😀", "GBK"), (" ", "0")])
def test_title_invalid(title, match):
    with pytest.raises(GoofishError, match=match):
        validate_title(title)


def test_normalize_and_merge():
    props = normalize_properties(OPTIONS)
    assert props[0]["required"] is True
    assert props[0]["values"][0] == {"value_id": "2", "value_name": "雅浚"}
    before = deepcopy(OLD)
    named = build_labels(["品牌=雅浚"], OPTIONS, OLD)
    assert named == build_labels(["1:2"], OPTIONS, OLD)
    assert named[0] == OLD[1]
    assert named[1] == OLD[2]
    assert named[2] == SELECTED
    assert build_labels(["1:3"], OPTIONS, OLD)[-1] == OLD[0]
    assert before == OLD
    assert build_labels(None, existing=OLD) == OLD
    assert build_labels(None, existing=OLD, clear=True) == [OLD[2]]
    with pytest.raises(GoofishError, match="缺少名称"):
        build_labels(["1:7"], {"itemLabelExtList": OLD}, OLD)


@pytest.mark.parametrize("attrs", [["品牌=未知"], ["未知=雅浚"], ["1:999"], ["999:2"], ["1:2", "1:3"], ["bad"], ["a:b"], ["品牌="]])
def test_bad_selections(attrs):
    with pytest.raises(GoofishError):
        build_labels(attrs, OPTIONS)


def test_ambiguous_names():
    source = deepcopy(OPTIONS)
    source["cardList"].append({"cardData": {**OPTIONS["cardList"][1]["cardData"], "propertyId": 9}})
    with pytest.raises(GoofishError, match="歧义"):
        build_labels(["品牌=雅浚"], source)


def test_dry_runs_and_cli_offline(monkeypatch):
    monkeypatch.setattr(pub.Session, "load", Mock(side_effect=AssertionError("session access")))
    cat = {**CAT, "properties": normalize_properties(OPTIONS)}
    receipt = {"url": "https://img.alicdn.com/test.jpg", "width": 1, "height": 1}
    result = pub.publish("标题", "描述", price=1, images_json=json.dumps([receipt]),
                         category_json=json.dumps(cat), attr=["品牌=雅浚"], dry_run=True)
    assert result["itemLabelExtList"] == [CATEGORY_LABEL, SELECTED]
    result = upd.update("123", attr=["1:2"], attributes_json=json.dumps(OPTIONS), dry_run=True)
    assert result["would_overwrite"]["itemLabelExtList"] == [SELECTED]
    assert result["labels_complete"] is False
    result = CliRunner().invoke(app, ["item", "update", "123", "--attr", "1:3", "--attr", "9:8", "--attributes-json", json.dumps({"itemLabelExtList": OLD}), "--dry-run", "--format", "json"])
    assert result.exit_code == 0, result.output


def test_payload_labels():
    labels = build_labels(["品牌=雅浚"], OPTIONS)
    data = pub._build_publish_data(title="标题", desc="描述", image_infos=[], price=1,
        original_price=None, delivery="无需邮寄", post_price=0, can_self_pickup=True,
        cat_info=CAT, location={"selected": {"divisionId": "1"}}, labels=labels)
    assert data["itemLabelExtList"] == labels
    detail = {"itemLabelExtList": OLD}
    assert upd._build_edit_payload(detail, item_id="1")["itemLabelExtList"] == OLD
    assert upd._build_edit_payload(detail, item_id="1", labels=[])["itemLabelExtList"] == []
    assert detail["itemLabelExtList"] == OLD


def test_update_attribute_submission(monkeypatch):
    from contextlib import nullcontext

    detail = {"itemStatus": "0", "itemLabelExtList": OLD}
    request = Mock(side_effect=[{"data": detail}, {"ret": ["SUCCESS"]}])
    monkeypatch.setattr(upd.Session, "load", lambda: object())
    monkeypatch.setattr(upd, "call", request)
    monkeypatch.setattr(upd, "write_operation", lambda *a: nullcontext())
    result = upd.update("123", attr=["品牌=雅浚"], attributes_json=json.dumps(OPTIONS))
    payload = request.call_args_list[1].kwargs["data"]
    assert payload["itemLabelExtList"] == build_labels(["1:2"], OPTIONS, OLD)
    assert result["changed"]["labels"]["old"] == OLD
    assert detail["itemLabelExtList"] == OLD


def test_title_validation_precedes_session_and_upload(monkeypatch):
    monkeypatch.setattr(pub.Session, "load", Mock(side_effect=AssertionError("session access")))
    monkeypatch.setattr(pub, "upload", Mock(side_effect=AssertionError("upload")))
    with pytest.raises(GoofishError, match="61"):
        pub.publish("a" * 61, "description", price=1)
    with pytest.raises(GoofishError, match="61"):
        upd.update("123", title="a" * 61)


def test_editdetail_names_and_id_resolution():
    detail = {"properties": "1:3;9:8", "itemLabelExtList": OLD}
    props = normalize_properties({"data": detail})
    assert props[0] == {"property_id": "1", "property_name": "品牌",
                        "values": [{"value_id": "3", "value_name": "其他"}]}
    assert build_labels(["1:3"], detail, OLD) == build_labels(["品牌=其他"], detail, OLD)
    with pytest.raises(GoofishError, match="属性未知"):
        build_labels(["1:3"])
    with pytest.raises(GoofishError, match="缺少名称"):
        build_labels(["1:3"], {"properties": [{"property_id": "1", "values": [{"value_id": "3"}]}]})


def test_publish_category_and_defaults(monkeypatch):
    monkeypatch.setattr(pub.Session, "load", Mock(side_effect=AssertionError("session access")))
    for source in (OPTIONS, {"data": OPTIONS}, {**CAT, "raw": {"data": OPTIONS}}):
        assert build_labels(["1:2"], source, include_category=True) == [CATEGORY_LABEL, SELECTED]
        assert build_labels(None, source, include_category=True) == []
    receipt = {"url": "https://img.alicdn.com/fake.jpg", "width": 1, "height": 1}
    result = pub.publish("标题", "描述", price=1, category_json=json.dumps({**CAT, "raw": None}),
                         images_json=json.dumps([receipt]), dry_run=True)
    assert result["itemLabelExtList"] == []


def test_transport_options_and_duplicate_property_names():
    source = {"cardList": [{"cardData": {"propertyId": str(pid), "propertyName": "型号",
        "valuesList": [{"transportData": {"valueId": "7", "valueName": "测试型号"}}]}}
        for pid in (5, 6)], "categoryPredictResult": {"channelCatId": "20", "catName": "散热器"}}
    assert len(normalize_properties(source)) == 2
    with pytest.raises(GoofishError, match="歧义"):
        build_labels(["型号=测试型号"], source)
    assert build_labels(["5:7"], source)[0]["properties"] == "5##型号:7##测试型号"


def test_unknown_update_names_explain_attributes_json(monkeypatch):
    detail = {"itemStatus": "0", "itemLabelExtList": OLD}
    request = Mock(return_value={"data": detail})
    monkeypatch.setattr(upd.Session, "load", lambda: object())
    monkeypatch.setattr(upd, "call", request)
    with pytest.raises(GoofishError, match="goofish category recommend.*--attributes-json"):
        upd.update("123", attr=["品牌=雅浚"])
    request.assert_called_once()  # No uploads or writes after failed resolution.


def test_clear_retains_category_and_existing_extras():
    result = build_labels(["1:2"], OPTIONS, OLD, clear=True)
    assert result == [OLD[2], SELECTED]


def test_category_from_editdetail_dto():
    source = {"itemCatDTO": {"channelCatId": "30", "catName": "其他分类"},
              "itemLabelExtList": OLD}
    with pytest.raises(GoofishError, match="类目不匹配"):
        build_labels(["1:3"], source, OLD)


@pytest.mark.parametrize("category", [
    {"channel_cat_id": "126856282", "cat_id": "50025387"},
    {"categoryPredictResult": {"channelCatId": 126856282}},
    {"channel_cat_id": "126856277", "cat_id": "999"},
])
@pytest.mark.parametrize("attr", [["1:2"], None])
def test_update_rejects_incompatible_category_before_upload(monkeypatch, tmp_path, category, attr):
    detail = {"itemStatus": "0", "itemCatDTO": {"channelCatId": "126856277", "catId": "50025387"}}
    request = Mock(return_value={"data": detail})
    monkeypatch.setattr(upd.Session, "load", lambda: object())
    monkeypatch.setattr(upd, "call", request)
    monkeypatch.setattr(upd, "media_upload", Mock(side_effect=AssertionError("upload")))
    photo = tmp_path / "cover.jpg"
    photo.write_bytes(b"photo")
    source = {**category, "properties": normalize_properties(OPTIONS)}
    with pytest.raises(GoofishError, match="类目不匹配"):
        upd.update("123", images=[str(photo)], attr=attr, attributes_json=json.dumps(source))
    request.assert_called_once()
    assert request.call_args.kwargs["api"].endswith(".editDetail")


def test_mcp_recommendation_envelope_and_tty_preview(monkeypatch, capsys):
    import sys

    from goofish_cli.core.output import Format, render

    monkeypatch.setattr(sys.stdout, "isatty", lambda: True)
    cat = {**CAT, "properties": normalize_properties(OPTIONS)}
    wrapped = json.dumps({"ok": True, "data": cat})
    receipt = {"url": "https://img.alicdn.com/test.jpg", "width": 1, "height": 1}
    publish = pub.publish("标题", "描述", price=1, images_json=json.dumps([receipt]),
                          category_json=wrapped, attr=["品牌=雅浚"], dry_run=True)
    render(publish, Format.TABLE, ["item_id", "title", "ok"])
    assert json.loads(capsys.readouterr().out)["itemLabelExtList"] == [CATEGORY_LABEL, SELECTED]
    update = upd.update("123", attr=["1:2"], attributes_json=wrapped, dry_run=True)
    render(update, Format.TABLE, ["item_id", "changed", "ok"])
    assert json.loads(capsys.readouterr().out)["would_overwrite"]["itemLabelExtList"] == [SELECTED]


def test_piped_default_cooldown(monkeypatch):
    from goofish_cli.core.errors import EditCooldownError

    monkeypatch.setattr(upd.Session, "load", lambda: object())
    monkeypatch.setattr(upd, "call", Mock(side_effect=EditCooldownError("wait", raw={}, item_id="123")))
    result = CliRunner().invoke(app, ["item", "update", "123", "--price", "1"])
    assert result.exit_code == 75
    assert json.loads(result.stdout)["error"]["retry_after_seconds"] == 60
