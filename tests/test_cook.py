import json

import pytest

from studio import checks, cook, package, project


@pytest.fixture()
def data(tmp_path, monkeypatch):
    from studio import config
    monkeypatch.setattr(config.S.__class__, "data_dir", property(lambda self: tmp_path))
    return tmp_path


def _w(d, slug, name, obj):
    p = d / slug / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")


RECIPE = {
    "dish": "소고기무국", "servings": 4,
    "fix": {"name": "끓는 물", "kind": "method", "why": "핏물이 거품으로 떠올라 걷어내기 쉽다"},
    "ingredients": [{"name": "국거리 양지", "amount": "500g", "everyday": "한 근 조금 안 되게"},
                    {"name": "무", "amount": "600g", "everyday": "중간 크기 무 3분의 1 토막"},
                    {"name": "물", "amount": "1.5L", "everyday": "큰 생수병 4분의 3"}],
    "steps": [{"n": 1, "do": "물 1.5L를 센 불에 끓인다", "heat": "센 불", "minutes": 5},
              {"n": 2, "do": "양지를 넣고 거품을 한 번 걷는다", "heat": "중불", "minutes": 15, "cue": "거품이 올라오면"},
              {"n": 3, "do": "무와 물 1L를 넣고 끓인다", "heat": "중불", "minutes": 15, "cue": "무가 반쯤 비쳐 보이면"}],
    "safety": [{"line": "냉장 보관 3일", "source": "https://www.mfds.go.kr/x"}],
    "tested": "cooked 2026-12-15 by owner",
    "topic_fit": {"scores": {"F1": 5, "F2": 4, "F3": 4, "F4": 4, "F5": 3}},
}


def _line(i, text, **kw):
    return {"id": f"l{i:02d}", "text": text, "vi": "x", **kw}


def _script(n_filler=0):
    """Kịch bản tối thiểu hợp lệ; n_filler câu đệm để đủ độ dài."""
    filler = [_line(100 + i, "국물이 맑아지고 고기 맛은 그대로 우러나서 정말 시원하고 개운합니다 그렇죠") for i in range(n_filler)]
    return {"ban": "고기부터 볶지", "hidden_fix": "끓는 물",
            "ab_question": {"q": "고기 볶으세요?", "a": "볶아요", "b": "안 볶아요"},
            "sections": [
                {"id": "s1", "kind": "hook", "chapter": "시작", "lines": [_line(1, "제발 고기부터 볶지 마세요")]},
                {"id": "s2", "kind": "why", "chapter": "이유", "lines": [_line(2, "볶으면 국물이 탁해집니다")]},
                {"id": "s3", "kind": "reveal", "chapter": "비법", "lines": [_line(3, "비법은 끓는 물에 바로 넣기입니다")]},
                {"id": "s4", "kind": "step", "chapter": "끓이기", "lines": [_line(4, "물 1.5L를 먼저 끓이세요", tts="물 일점오 리터를 먼저 끓이세요")] + filler},
                {"id": "s5", "kind": "step", "chapter": "끓이기", "lines": [_line(5, "거품은 한 번만 걷으세요")]},
                {"id": "s6", "kind": "step", "chapter": "끓이기", "lines": [_line(6, "무가 반쯤 비치면 다 익었습니다")]},
                {"id": "s7", "kind": "recap", "chapter": "정리", "lines": [_line(7, "첫째 볶지 않기"), _line(8, "둘째 거품 한 번"), _line(9, "셋째 간은 마지막")]},
                {"id": "s8", "kind": "outro", "chapter": "마무리", "lines": [_line(10, "볶아요 안 볶아요 남겨 주세요")]},
            ]}


def test_guess_niche_from_topic(tmp_path):
    from studio.project import guess_niche
    for t in ("소고기무국 제대로 끓이는 법", "황태국", "김치찌개", "무생채 만드는법", "계란말이 비법", "삼겹살 굽는 법"):
        assert guess_niche(t) == "cook", t
    for t in ("우유값이 오르는 진짜 이유", "한국 출산율", "국민연금 고갈", "미국 금리", "김치 가격이 폭등한 이유", "약국이 사라지는 이유"):
        assert guess_niche(t) == "econ", t
    f = tmp_path / "l.txt"
    f.write_text("황태국\n국민연금 고갈\n[econ] 김치찌개 원가\n[cook] 수육\nniche: econ\n미역국\n", encoding="utf-8")
    got = [(i["niche"], i["niche_guessed"]) for i in project.parse_list(f)]
    assert got == [("cook", True), ("econ", True), ("econ", False), ("cook", False), ("econ", False)]


def test_set_niche(data, tmp_path):
    f = tmp_path / "l.txt"
    f.write_text("수육 삶는 법\n", encoding="utf-8")
    rec = project.enqueue(f)[0]
    assert rec["niche"] == "cook" and rec["niche_guessed"]
    project.set_niche(rec["slug"], "econ")
    assert project.niche(rec["slug"]) == "econ" and project.queue()[0]["stage"] == "research"


def test_parse_list_niche(tmp_path):
    f = tmp_path / "l.txt"
    f.write_text("우유값\nniche: cook\n소고기무국\n[ko] 황태국\n", encoding="utf-8")
    items = project.parse_list(f)
    assert [(i["niche"], i["topic"]) for i in items] == [("econ", "우유값"), ("cook", "소고기무국"), ("cook", "황태국")]
    f.write_text("niche: baking\nx\n", encoding="utf-8")
    with pytest.raises(ValueError):
        project.parse_list(f)


def test_enqueue_cook_brief_and_stage(data, tmp_path):
    f = tmp_path / "l.txt"
    f.write_text("niche: cook\n소고기무국\n", encoding="utf-8")
    rec = project.enqueue(f)[0]
    assert rec["niche"] == "cook" and rec["stage"] == "recipe"
    assert project.niche(rec["slug"]) == "cook"
    f.write_text("niche: cook\nlang: ja\n味噌汁\n", encoding="utf-8")
    with pytest.raises(ValueError):          # cook mới có tiếng Hàn
        project.enqueue(f)


def test_recipe_gate(data):
    _w(data, "c", "brief.json", {"lang": "ko", "niche": "cook"})
    _w(data, "c", "recipe.json", RECIPE)
    assert not [i for i in checks.run("c", "recipe") if i[0] == "error"]
    bad = dict(RECIPE, tested="AI said so", safety=[{"line": "3일", "source": "blog"}],
               topic_fit={"scores": {"F1": 5, "F2": 1, "F3": 5, "F4": 5, "F5": 5}})
    _w(data, "c", "recipe.json", bad)
    where = {i[1] for i in checks.run("c", "recipe") if i[0] == "error"}
    assert {"tested", "safety[0]", "topic_fit"} <= where
    assert checks.run("c", "facts")[0][0] == "error"        # cook không có bước facts


def test_script_gate_numbers_ban_and_hidden_fix(data):
    _w(data, "c", "brief.json", {"lang": "ko", "niche": "cook"})
    _w(data, "c", "recipe.json", RECIPE)
    sc = _script(n_filler=95)
    _w(data, "c", "script.json", sc)
    assert not [i for i in checks.run("c", "script") if i[0] == "error"], checks.run("c", "script")
    sc["sections"][3]["lines"][0] = _line(4, "물 2.5L를 먼저 끓이세요", tts="물 이점오 리터를 먼저 끓이세요")   # 2.5L không có trong recipe
    sc["sections"][0]["lines"].append(_line(11, "비법은 끓는 물입니다"))                                 # lộ bí quyết trong hook
    _w(data, "c", "script.json", sc)
    errs = {(i[1], i[2][:8]) for i in checks.run("c", "script") if i[0] == "error"}
    assert any(w == "l04" for w, _ in errs)
    assert any(w == "hidden_fix" for w, _ in errs)


def test_script_ban_repeated_too_often(data):
    _w(data, "c", "brief.json", {"lang": "ko", "niche": "cook"})
    _w(data, "c", "recipe.json", RECIPE)
    sc = _script(n_filler=95)
    sc["sections"][1]["lines"] += [_line(20 + i, "고기부터 볶지 않아야 합니다") for i in range(4)]
    _w(data, "c", "script.json", sc)
    assert any(i[1] == "ban" and "lặp" in i[2] for i in checks.run("c", "script"))


def test_beats_gate_cook_cards(data):
    _w(data, "c", "brief.json", {"lang": "ko", "niche": "cook"})
    _w(data, "c", "recipe.json", RECIPE)
    _w(data, "c", "script.json", _script())
    beats = [{"line": f"l{i:02d}", "bg": "bg_pot" if i == 1 else "", "cards": []} for i in range(1, 11)]
    beats[3]["cards"] = [{"type": "step", "text": "물 1.5L 끓이기"}, {"type": "num", "value": "1.5", "unit": "L"}]
    beats[4]["cards"] = [{"type": "num", "value": "45", "unit": "분"}]                 # 45 không có ở đâu
    beats[5]["cards"] = [{"type": "meter", "left": "탁함", "right": "맑음", "value": 80},
                         {"type": "badge", "text": "+1"}]                              # cùng ô "side" -> đè nhau
    beats[6]["cards"] = [{"type": "stat", "value": "3"}]                               # thẻ econ, không dùng cho cook
    _w(data, "c", "beats.json", {"beats": beats, "assets": [{"id": "bg_pot", "kind": "background", "source": "stock", "query": "pot"}]})
    iss = checks.run("c", "beats", draft=True)
    errs = {i[1]: i[2] for i in iss if i[0] == "error"}
    assert "l04" not in errs
    assert "45" in errs["l05"]
    assert "đè" in errs["l06"]
    assert "stat" in errs["l07"]
    assert any(i[1] == "l05" and "cùng một cảnh" in i[2] for i in iss)                  # hơn 4 câu một nền


def test_package_gate_and_build(data, monkeypatch):
    from studio import music, stock
    monkeypatch.setattr(stock, "licenses", lambda slug: {})
    monkeypatch.setattr(music, "credits", lambda slug: [])
    _w(data, "c", "brief.json", {"lang": "ko", "niche": "cook"})
    _w(data, "c", "recipe.json", RECIPE)
    _w(data, "c", "script.json", _script())
    pkg = {"title": "소고기무국 제발 고기부터 볶지 마세요! '이렇게'만 끓이면 10분 만에 맑아집니다",
           "thumbnail": {"lines": ["소고기무국", "볶지 말고", "['이렇게'] 끓이면", "맑고 시원!!"], "images": ["thumb_soup"]},
           "intro": "국 끓일 때마다 거품 걷느라 힘드셨죠?", "hashtags": ["#a", "#b", "#c", "#d", "#e"],
           "tags": list(cook.CORE_TAGS) + ["소고기무국", "무국", "국끓이기", "양지", "맑은국", "겨울국"]}
    _w(data, "c", "package.json", pkg)
    errs = [i for i in checks.run("c", "package", draft=True) if i[0] == "error"]
    assert [i[1] for i in errs] == ["title"]            # hứa 10분 nhưng các bước 35 phút
    pkg["title"] = pkg["title"].replace("10분 만에", "35분이면")
    _w(data, "c", "package.json", pkg)
    assert not [i for i in checks.run("c", "package", draft=True) if i[0] == "error"]
    _w(data, "c", "audio/timeline.json", {"lines": [{"line": f"l{i:02d}", "start": i * 3.0} for i in range(1, 11)], "duration": 33})
    meta = package.build("c")
    assert "🥘 재료 (4인분)" in meta["description"] and "🔹 무 600g (중간 크기 무 3분의 1 토막)" in meta["description"]
    assert "3. 무와 물 1L를 넣고 끓인다 (중불, 15분) → 무가 반쯤 비쳐 보이면" in meta["pinned_comment"]
    assert "B. 안 볶아요" in meta["pinned_comment"]
    assert (project.upload_dir("c") / "c_kich_ban_goc.md").is_file()


def test_cook_channel_and_voice(data, monkeypatch):
    from studio import langs
    _w(data, "e", "brief.json", {"lang": "ko"})
    _w(data, "c", "brief.json", {"lang": "ko", "niche": "cook"})
    monkeypatch.setenv("STUDIO_CHANNEL_NAME_KO", "경제채널")
    monkeypatch.setenv("STUDIO_VOICE_ID_KO", "v-econ")
    monkeypatch.delenv("STUDIO_CHANNEL_NAME_COOK_KO", raising=False)
    monkeypatch.delenv("STUDIO_VOICE_ID_COOK_KO", raising=False)
    assert langs.of("e").channel == "경제채널"
    assert langs.of("c").channel == langs.COOK_CHANNEL["ko"]      # không mượn tên kênh kinh tế
    assert langs.of("c").voice_id == "v-econ"                      # chưa đặt giọng riêng: dùng giọng ko
    monkeypatch.setenv("STUDIO_CHANNEL_NAME_COOK_KO", "부엌채널")
    monkeypatch.setenv("STUDIO_VOICE_ID_COOK_KO", "v-cook")
    assert (langs.of("c").channel, langs.of("c").voice_id) == ("부엌채널", "v-cook")
