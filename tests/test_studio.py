import json

import pytest

from studio import checks, package, project


@pytest.fixture()
def data(tmp_path, monkeypatch):
    from studio import config
    monkeypatch.setattr(config.S.__class__, "data_dir", property(lambda self: tmp_path))
    return tmp_path


def test_parse_list_md(tmp_path):
    f = tmp_path / "l.md"
    f.write_text("# 제목\n1. 우유값\n   ghi chú: thuế 0%\n- [x] 소금\n- 김 가격\n\n쌀값\n", encoding="utf-8")
    items = project.parse_list(f)
    assert [i["topic"] for i in items] == ["우유값", "김 가격", "쌀값"]
    assert items[0]["notes"] == "thuế 0%"


def test_parse_list_lang(tmp_path):
    f = tmp_path / "l.txt"
    f.write_text("우유값\n[ja] 米の値段\nlang: ja\n卵の値段\n  メモ: 物価の優等生\n[ko] 김 가격\n", encoding="utf-8")
    items = project.parse_list(f)
    assert [(i["lang"], i["topic"]) for i in items] == [
        ("ko", "우유값"), ("ja", "米の値段"), ("ja", "卵の値段"), ("ko", "김 가격")]
    assert items[2]["notes"] == "物価の優等生"


def test_ja_rules(data):
    _write(data, "j", "brief.json", {"lang": "ja"})
    _write(data, "j", "facts.json", {"facts": [{"id": "f01", "claim": "価格は7,114円", "value": "7114",
                                            "source": {"url": "u", "published": "2026"}}]})
    _write(data, "j", "script.json", {"format": "top7", "coined_term": "x", "characters": [{"fictional": True}],
        "sections": [{"id": "s01", "kind": "hook", "lines": [
            {"id": "s01-01", "text": "第1位は7,114円", "tts": "だいいちいはななせんひゃくじゅうよえん", "facts": ["f01"]},
            {"id": "s01-02", "text": "第3位です"}]}], "ab_question": {}})
    msgs = [i[2] for i in checks.script("j")]
    assert any("架空" in m for m in msgs)             # nhân vật hư cấu phải nói 架空
    assert not any("1位" in m for m in msgs)          # hook đã hé lộ 1位
    assert not [i for i in checks.script("j") if i[1] == "s01-02" and "facts" in i[2]]   # "第3位" không cần fact
    _write(data, "j", "package.json", {"title": "「飲む量は減ったのに」牛乳の本当の理由",
        "thumbnail": {"line1": "「裏を見て驚いた」", "line2": "x", "tag": "?!", "images": ["a"]}, "tags": []})
    assert not [i for i in checks.package("j", need_assets=False) if i[1] == "title"]


def test_josa():
    assert package.josa("장부") == "장부는"
    assert package.josa("앞면 값") == "앞면 값은"
    assert package.josa("'창고'") == "'창고'는"


def _write(d, slug, name, obj):
    p = d / slug / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")


def _project(d, card_value, tts="삼 년 전보다 칠천 원"):
    _write(d, "t", "facts.json", {"facts": [{"id": "f01", "claim_ko": "가격 7,114원", "value": "7114",
                                            "source": {"url": "u", "published": "2026"}}]})
    _write(d, "t", "script.json", {"format": "single", "coined_term": "x", "sections": [
        {"id": "s01", "kind": "hook", "lines": [{"id": "s01-01", "text": "3년 전보다 7,000원", "tts": tts,
                                                 "facts": ["f01"]}]}], "ab_question": {}})
    _write(d, "t", "beats.json", {"beats": [{"line": "s01-01", "bg": "b",
                                            "cards": [{"type": "stat", "value": card_value, "unit": "원"}]}]})


def test_card_numbers_must_match_narration_or_facts(data):
    _project(data, "7,114")
    assert not [i for i in checks.beats("t", need_assets=False) if "không khớp" in i[2]]
    _project(data, "8,500")
    assert [i for i in checks.beats("t", need_assets=False) if "8500" in i[2]]


def test_digits_need_hangul_tts(data):
    _project(data, "7,114", tts="3년 전보다 7,000원")
    assert any("tts" in i[2] for i in checks.script("t"))
