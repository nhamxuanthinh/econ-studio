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


def _src(d, slug, url, text):
    import hashlib
    k = hashlib.sha1(url.encode()).hexdigest()[:16]
    _write(d, slug, "sources/index.json", {url: {"ok": True, "file": f"{k}.txt"}})
    (d / slug / "sources" / f"{k}.txt").write_text(text, encoding="utf-8")


def test_fact_needs_verbatim_quote_with_value(data):
    from studio import sources
    _src(data, "v", "http://a", "기사 본문. 신선우유 1L 가격은 3,040원으로 집계됐다. 끝.")
    ok = {"id": "f1", "claim": "우유 3,040원", "value": "3040",
          "source": {"url": "http://a", "quote": "신선우유 1L 가격은 3,040원으로 집계됐다"}}
    assert sources.verify_fact("v", ok, {}, ok["claim"]) == []
    fake = dict(ok, source=dict(ok["source"], quote="신선우유 1L 가격은 3,400원으로 집계됐다"))
    assert sources.verify_fact("v", fake, {}, fake["claim"])          # quote không có trong trang
    wrong = dict(ok, value="3400", claim="우유 3,400원")
    assert sources.verify_fact("v", wrong, {}, wrong["claim"])        # số không có trong quote


def test_derived_fact_is_recomputed(data):
    from studio import sources
    base = {"id": "f04", "value": "124.41", "source": {"quote": "지수 124.41"}}
    good = {"id": "f45", "value": "24.41", "derived": {"from": ["f04"], "calc": "124.41-100"}}
    bad = {"id": "f46", "value": "30", "derived": {"from": ["f04"], "calc": "124.41-100"}}
    assert sources.verify_fact("v", good, {"f04": base}, "") == []
    assert sources.verify_fact("v", bad, {"f04": base}, "")


def test_spoken_numbers_must_match_cited_facts():
    from studio import sources
    f = [{"claim": "신선우유 약 3,000원, 멸균 1,890원", "value": "1890"}]
    claim = lambda x: x["claim"]
    assert sources.line_numbers_ok("1리터가 3천 원 안팎, 멸균은 1,900원쯤", f, claim) == []
    assert sources.line_numbers_ok("멸균은 1,900원입니다", f, claim) == [1900]   # làm tròn không báo
    assert sources.line_numbers_ok("멸균은 2,100원쯤", f, claim) == [2100]


def test_slug_sequential():
    from studio.project import slugify
    assert slugify(set(), "ko") == "01-ko"
    assert slugify({"01-ko", "02-ko"}, "ja") == "03-ja"


def test_runs_frame_exact():
    from studio import render
    specs = [{"bg": "a", "dur": 1.01}, {"bg": "a", "dur": 2.02}, {"bg": "b", "dur": 0.5}, {"bg": "a", "dur": 1.0}]
    runs = render._runs(specs)
    assert [r["bg"] for r in runs] == ["a", "b", "a"]
    assert sum(r["nf"] for r in runs) == round(sum(s["dur"] for s in specs) * render.FPS)


def test_stock_license_gate(data, monkeypatch):
    from PIL import Image
    from studio import stock
    monkeypatch.setattr(stock, "duration", lambda p: 5.9)
    beats = {"beats": [{"line": "s01-01", "bg": "bg_farm", "cards": [{"type": "sticker", "asset": "cow"}]}]}
    adir = data / "v" / "assets"
    adir.mkdir(parents=True)
    Image.new("RGB", (8, 8)).save(adir / "cow.jpg")
    (adir / "bg_farm.mp4").write_bytes(b"x")
    msgs = [i[1] for i in checks.licenses_issues("v", beats)]
    assert msgs == ["bg_farm", "cow"]
    lic = {k: {"provider": "pexels", "page_url": "u", "author": "a", "license": "Pexels License", "file": f}
           for k, f in (("bg_farm", "bg_farm.mp4"), ("cow", "cow.jpg"))}
    stock._save_licenses("v", lic)
    assert checks.licenses_issues("v", beats) == []
    beats["beats"][0]["cards"].append({"type": "sticker", "asset": "bg_farm"})
    assert any("video chỉ dùng làm nền" in i[2] for i in checks.licenses_issues("v", beats))
    monkeypatch.setattr(stock, "duration", lambda p: 12.0)
    assert any("< 6 s" in i[2] for i in checks.licenses_issues("v", beats))
    monkeypatch.setattr(stock, "duration", lambda p: 5.9)
    beats["beats"][0]["cards"].pop()
    lic["bg_farm"].update(provider="youtube", license="Standard YouTube License")
    stock._save_licenses("v", lic)
    assert any("Creative Commons" in i[2] for i in checks.licenses_issues("v", beats))
    lic["bg_farm"].update(license="CC BY 3.0", attribution='"t" by c, CC BY 3.0 (u)')
    stock._save_licenses("v", lic)
    assert checks.licenses_issues("v", beats) == []


def test_number_line_needs_drawn_picture(data):
    _write(data, "n", "script.json", {"sections": [{"id": "s01", "kind": "hook", "lines": [
        {"id": "s01-01", "text": "우유 1리터 3,000원"}, {"id": "s01-02", "text": "목장 풍경"}]}]})
    _write(data, "n", "facts.json", {"facts": []})
    _write(data, "n", "beats.json", {"assets": [{"id": "cow", "kind": "sticker", "source": "stock", "query": "cow"}],
        "beats": [{"line": "s01-01", "cards": [{"type": "sticker", "asset": "cow"}]},
                  {"line": "s01-02", "cards": [{"type": "sticker", "asset": "cow", "tag": "소"}]}]})
    errs = [i for i in checks.beats("n", need_assets=False) if "plain" in i[2]]
    assert [e[1] for e in errs] == ["s01-01"]
    _write(data, "n", "beats.json", {"assets": [{"id": "cow", "kind": "sticker", "source": "stock", "query": "cow", "plain": True}],
        "beats": [{"line": "s01-01", "cards": [{"type": "sticker", "asset": "cow"}]}]})
    assert not [i for i in checks.beats("n", need_assets=False) if "plain" in i[2]]


def test_korean_compound_units():
    from studio.sources import values
    assert values("11억 3천만 달러") == [{1.13e9}]
    assert values("3천만 원") == [{3e7}]
    assert values("1만 2천 명") == [{12000.0}]
    assert values("1조 6600억원") == [{1.66e12}]


def test_stock_library_roundtrip(data, monkeypatch, tmp_path):
    from PIL import Image
    from studio import stock
    monkeypatch.setattr(stock, "LIB", tmp_path / "lib")
    _write(data, "a", "beats.json", {"assets": [{"id": "cow", "kind": "sticker", "query": "holstein cow", "brief": "bò sữa"}],
                                    "beats": []})
    adir = data / "a" / "assets"
    adir.mkdir(parents=True)
    Image.new("RGB", (8, 8)).save(adir / "cow.png")
    rec = {"provider": "pixabay", "source_id": "1", "page_url": "u", "author": "x", "license": "Pixabay Content License",
           "file": "cow.png", "kind": "photo"}
    stock.lib_save("a", "cow", adir / "cow.png", rec, "pixabay_1_cut")
    hits = stock.lib_search("holstein")
    assert [h["lib_id"] for h in hits] == ["pixabay_1_cut"] and hits[0]["asset_kind"] == "sticker"
    out = stock.lib_use("b", "dairy_cow", "pixabay_1_cut")
    assert out.name == "dairy_cow.png" and stock.licenses("b")["dairy_cow"]["library"] == "pixabay_1_cut"
    assert stock.lib_search("cow")[0]["used_in"] == ["a/cow", "b/dairy_cow"]
    assert (tmp_path / "lib" / "sticker__holstein-cow__pixabay_1_cut.png").is_file()
    stock.lib_save("a", "cow", adir / "cow.png", {**rec, "provider": "openverse"}, "openverse-9")  # cùng nội dung
    assert len(stock.lib_search("cow")) == 1


def test_no_secrets_tracked():
    import importlib.util
    from pathlib import Path
    p = Path(__file__).resolve().parents[1] / "tools" / "check_secrets.py"
    spec = importlib.util.spec_from_file_location("check_secrets", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    assert m.problems() == []


def test_tts_parallel_retry_and_dry_to_real(data, monkeypatch):
    import subprocess
    from studio import langs, tts
    monkeypatch.setattr(langs.Lang, "voice_id", property(lambda self: "elevenlabs_test"))
    _write(data, "t", "brief.json", {"lang": "ko"})
    _write(data, "t", "script.json", {"sections": [
        {"id": f"s0{i}", "lines": [{"id": f"s0{i}-01", "text": "가나다라마바사" * i}, {"id": f"s0{i}-02", "text": "아자차"}]}
        for i in range(1, 4)]})
    assert tts.synthesize("t", dry=True)["dry"] is True
    mp3 = data / "tone.mp3"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "sine=d=1.5", str(mp3)], check=True)
    created, polls = [], {}
    monkeypatch.setattr(tts, "_create", lambda text, v, c: created.append(text) or f"task{len(created)}")

    def poll(tid):
        polls[tid] = polls.get(tid, 0) + 1
        if tid == "task2":                       # đoạn thứ 2 lỗi lần đầu -> phải gửi lại
            raise tts.TaskFailed("boom")
        return {"status": "done", "metadata": {"audio_url": "http://cdn/x.mp3"}, "credit_cost": 10}
    monkeypatch.setattr(tts, "_poll", poll)
    monkeypatch.setattr(tts, "_download", lambda url: mp3.read_bytes())
    info = tts.synthesize("t", dry=False)
    assert info["dry"] is False and len(created) == 4          # 3 đoạn + 1 gửi lại
    assert abs(info["duration"] - (3 * 1.5 + 3 * tts.S.section_gap)) < 0.3
    assert info["credits"] == 30
    created.clear()
    tts.synthesize("t", dry=False)                             # chạy lại: không gửi task mới
    assert created == []


def test_align_snaps_lines_to_pauses(tmp_path):
    """Giọng đọc nhanh chậm không đều + ngắt ở dấu phẩy dài hơn ngắt cuối câu: mốc câu vẫn đúng."""
    import wave
    import numpy as np
    from studio import align

    sr = 16000
    texts = ["첫째, 바다 건너에서 정해지는 값입니다.", "김을 먹는 나라는 많습니다.", "기르는 나라는 몇 안 됩니다.",
             "우리나라 김은, 세계 시장의 칠십 퍼센트 이상을 차지해요.", "나머지 큰 축이 일본과 중국이죠.",
             "그런데 일본 바다가 데워졌습니다.", "자랄 시간이 짧아진 거죠.", "그러자, 일본 김 도매값이 치솟았습니다."]
    jitter = [1.2, 0.8, 1.15, 0.85, 1.25, 0.9, 0.75, 1.1]              # tốc độ đọc từng câu
    pauses = [0.35, 0.2, 0.5, 0.18, 0.4, 0.22, 0.3]                     # ngắt cuối câu (có cái rất ngắn)
    rng = np.random.default_rng(1)
    parts, truth, t = [np.zeros(int(0.15 * sr))], [], 0.15

    def speech(sec):
        n = int(sec * sr)
        return (0.3 * np.sin(2 * np.pi * 180 * np.arange(n) / sr) * (0.6 + 0.4 * rng.random(n))).astype(np.float32)

    for i, (txt, j) in enumerate(zip(texts, jitter)):
        truth.append(t)
        sec = align.weight(txt) * 0.07 * j
        if "," in txt:                                                   # ngắt ở dấu phẩy: 0.45 s
            k = txt.index(",") / len(txt)
            for piece in (speech(sec * k), np.zeros(int(0.45 * sr)), speech(sec * (1 - k))):
                parts.append(piece); t += len(piece) / sr
        else:
            parts.append(speech(sec)); t += sec
        if i < len(pauses):
            parts.append(np.zeros(int(pauses[i] * sr))); t += pauses[i]
    parts.append(np.zeros(int(0.4 * sr)))
    a = np.concatenate(parts) + rng.normal(0, 0.002, sum(len(p) for p in parts))
    f = tmp_path / "s.wav"
    with wave.open(str(f), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((np.clip(a, -1, 1) * 32767).astype(np.int16).tobytes())
    dur = len(a) / sr
    starts, info = align.boundaries(dur, texts, align.silences(f))
    errs = [abs(p - q) for p, q in zip(starts[1:], truth[1:])]
    assert max(errs) < 0.15, (errs, info)
    old = [dur * sum(map(align.weight, texts[:i])) / sum(map(align.weight, texts)) for i in range(1, len(texts))]
    assert max(abs(p - q) for p, q in zip(old, truth[1:])) > 0.3      # cách chia theo chữ cũ thì lệch


def _video(path, logo_alpha, shots, seconds=8, fps=10):
    """Video 320x180 tổng hợp: mỗi shot một cảnh ngẫu nhiên đang trôi; logo trắng mờ ở góc trên phải."""
    import subprocess
    import numpy as np

    rng = np.random.default_rng(1)
    w, h, n = 320, 180, seconds * fps
    scenes = [np.kron(rng.uniform(30, 220, (h // 6 + 2, w // 6 + 2, 3)), np.ones((6, 6, 1))) for _ in range(shots)]
    mark = np.zeros((h, w), bool)
    mark[12:34, 250:302] = True
    mark[18:28, 258:294] = False               # khung chữ nhật rỗng + một vạch giữa, như chữ in
    mark[22:24, 262:290] = True
    frames = []
    for i in range(n):
        sc = scenes[i * shots // n]
        dx = i % 6
        f = sc[dx // 6: dx // 6 + h, dx: dx + w].copy()
        f[mark] = f[mark] * (1 - logo_alpha) + 255 * logo_alpha
        frames.append(f.astype(np.uint8))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
                    "-r", str(fps), "-i", "-", "-pix_fmt", "yuv420p", str(path)],
                   input=np.stack(frames).tobytes(), check=True)
    return path


def test_logo_scan_finds_faint_channel_logo(tmp_path):
    from studio import logo

    r = logo.scan(_video(tmp_path / "a.mp4", 0.25, shots=12), image=tmp_path / "a.jpg")
    assert r["status"] == "logo", r
    assert any(b[0] > 0.7 and b[1] < 0.25 for b in r["boxes"]), r["boxes"]     # góc trên phải
    x, y, w, h = r["crop"]
    assert w == h and w >= 0.6 and not logo.inside(r["boxes"], r["crop"])
    assert logo.inside(r["boxes"], None) and (tmp_path / "a.jpg").is_file()

    assert logo.scan(_video(tmp_path / "b.mp4", 0.0, shots=12))["status"] == "clean"
    # một shot gần như đứng yên: không tách được logo, phải nhìn bằng mắt
    assert logo.scan(_video(tmp_path / "c.mp4", 0.25, shots=1))["status"] == "undetermined"


def test_logo_gate_blocks_youtube_with_logo(monkeypatch):
    from studio import stock

    monkeypatch.setattr(stock, "yt_logo", lambda vid: {"status": "logo", "boxes": [[0.8, 0.0, 1.0, 0.15]],
                                                       "image": "x.jpg"})
    with pytest.raises(stock.LogoFound, match="--crop"):
        stock.logo_gate("v", None, False)
    assert stock.logo_gate("v", (0.0, 0.2, 0.8, 0.8), False)["status"] == "logo"     # đã crop bỏ logo
    monkeypatch.setattr(stock, "yt_logo", lambda vid: {"status": "undetermined", "boxes": [], "image": "x.jpg"})
    with pytest.raises(stock.LogoFound, match="--logo-checked"):
        stock.logo_gate("v", None, False)
    assert stock.logo_gate("v", None, True)["checked_by_eye"]


def test_script_starts_from_transcript_and_skipped_line():
    """Khớp từng ký tự transcript ai33 (chữ nghe có sai, dấu câu khác) với kịch bản; phát hiện câu bỏ đọc."""
    from studio import align

    texts = ["우유 가격이 또 올랐습니다.", "그런데 이상한 점이 있어요.", "원유는 남아돌고 있거든요.", "왜 그럴까요?"]
    # câu 3 bị bỏ đọc; câu 2 nghe nhầm một chữ; cue không trùng ranh giới câu
    cues = [[0.0, 1.6, "우유 가격이 또"], [1.6, 2.4, "올랐습니다"], [2.9, 4.6, "그런데 이상한 저미 있어요"],
            [5.1, 5.9, "왜 그럴까요"]]
    starts, unspoken = align.script_starts(cues, texts)
    assert unspoken == [2]
    assert abs(starts[1] - 2.9) < 0.05 and abs(starts[3] - 5.1) < 0.05 and starts[2] is None
    assert align.script_starts([[0, 3, "전혀 다른 문장입니다 여기"]], texts) == (None, [])


def test_runs_and_groups_cover_timeline():
    from studio import render
    import random
    random.seed(1)
    specs = [{"bg": random.choice("abc"), "clip": random.choice(["", "", "x"]), "dur": random.uniform(0.4, 7)}
             for _ in range(200)]
    runs = render._runs(specs)
    assert all((a["bg"], a["clip"]) != (b["bg"], b["clip"]) for a, b in zip(runs, runs[1:]))   # gộp hết câu liền nhau cùng nền
    assert sum(r["nf"] for r in runs) == round(sum(s["dur"] for s in specs) * render.FPS)       # không trôi khung
    assert sum(sum(r["lf"]) for r in runs) == sum(r["nf"] for r in runs)
    assert [i for r in runs for i in r["lines"]] == list(range(len(specs)))


def _scene_inputs(tmp_path, monkeypatch, bg_kind):
    """Dựng một cảnh thật bằng ffmpeg (x264) và trả số khung đầu ra + khung bắt đầu của từng câu."""
    import subprocess as sp
    from PIL import Image
    from studio import render, project
    monkeypatch.setenv("STUDIO_VENC", "x264")
    render._nvenc_ok.cache_clear()
    pdir = tmp_path / "v"
    (pdir / "assets").mkdir(parents=True)
    monkeypatch.setattr(project, "pdir", lambda slug: pdir)
    Image.new("RGB", (640, 360), "blue").save(pdir / "assets" / "clip_x.png")
    pngs, lf = [], [13, 26, 1, 4, 20]           # câu bắt đầu ở khung 39 (1,3 s): nhịp 25 fps làm lệch; câu 1 khung phải hiện
    for i, _ in enumerate(lf):
        im = Image.new("RGBA", (1920, 1080), (0, 0, 0, 0))
        im.paste((255, 255, 255, 255), (0, 1000, 1920, 1080)) if i % 2 == 0 else None
        f = tmp_path / f"ov{i}.png"
        im.save(f)
        pngs.append(str(f))
    plate = ""
    if bg_kind == "plate":
        plate = str(tmp_path / "plate.png")
        Image.new("RGB", (1920, 1080), "green").save(plate)
    render._make_still("v", "clip_x", None)      # frames() tạo sẵn ảnh tĩnh cho thẻ clip
    files, enc, _ = render._bg_segment("v", "", plate, sum(lf), 0, "clip_x", list(zip(pngs, lf)))
    out = files[0]
    # tách phần đầu cho chuyển cảnh: hai file, đủ khung, nối lại giống hệt bản liền
    parts, _, last = render._bg_segment("v", "", plate, sum(lf), 0, "clip_x", list(zip(pngs, lf)), head=12, last=True)
    assert last is not None and last.is_file()
    cnt = [int(sp.run(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries",
                       "stream=nb_read_frames", "-of", "csv=p=0", str(f)], capture_output=True, text=True).stdout)
           for f in parts]
    assert cnt == [12, sum(lf) - 12]
    raw = sp.run(["ffmpeg", "-loglevel", "error", "-i", str(out), "-vf", "crop=1920:40:0:1020,scale=8:1,format=gray",
                  "-f", "rawvideo", "-"], capture_output=True).stdout
    x, y, w, h = render.CLIP_RECT                # khung clip phải là ảnh clip (xanh dương), không phải luồng khác
    px = sp.run(["ffmpeg", "-loglevel", "error", "-i", str(out), "-frames:v", "1", "-vf",
                 f"crop=2:2:{x + w // 2}:{y + h // 2},format=rgb24", "-f", "rawvideo", "-"], capture_output=True).stdout
    assert px[2] > 150 and px[0] < 80, f"khung clip sai màu: {list(px[:3])}"
    return lf, list(raw[3::8])


def test_scene_overlay_frame_exact_no_bg_with_clip(tmp_path, monkeypatch):
    lf, band = _scene_inputs(tmp_path, monkeypatch, "none")
    assert len(band) == sum(lf)
    want = [255 if i % 2 == 0 else 0 for i, n in enumerate(lf) for _ in range(n)]
    assert [1 if v > 128 else 0 for v in band] == [1 if v else 0 for v in want]


def test_scene_overlay_frame_exact_plate(tmp_path, monkeypatch):
    lf, band = _scene_inputs(tmp_path, monkeypatch, "plate")
    want = [1 if i % 2 == 0 else 0 for i, n in enumerate(lf) for _ in range(n)]
    assert [1 if v > 128 else 0 for v in band] == want


def test_transition_plan_rules(tmp_path, monkeypatch):
    from studio import render, project
    pdir = tmp_path / "v"
    (pdir / "assets").mkdir(parents=True)
    (pdir / "licenses").mkdir()
    monkeypatch.setattr(project, "pdir", lambda slug: pdir)
    for a in ("real1", "real2", "real3"):
        (pdir / "assets" / f"{a}.jpg").write_bytes(b"x")
        (pdir / "licenses" / f"{a}.json").write_text("{}")
    (pdir / "assets" / "drawn.svg").write_text("<svg/>")
    secs = [("s1", "hook", "A", ["l1", "l2", "l3"]), ("s2", "character", "B", ["l4", "l5"]), ("s3", "point", "B", ["l6"]),
            ("s4", "twist", "B", ["l7"])]
    project.save("v", "script.json", {"sections": [{"id": i, "kind": k, "chapter": c, "lines": [{"id": x} for x in ls]}
                                                   for i, k, c, ls in secs]})
    rows = [("l1", "real1", ""), ("l2", "real2", ""), ("l3", "drawn", ""), ("l4", "real1", ""), ("l5", "real1", "clipx"),
            ("l6", "real3", ""), ("l7", "real2", "")]
    specs = [{"line": l, "bg": bg, "clip": c, "dur": 3.0, "beat": {}} for l, bg, c in rows]
    specs[5]["transition"] = "none"            # đạo diễn tắt chuyển cảnh ở đây
    runs = [r for r in render._runs(specs) if r["nf"] > 0]
    plan = render.transition_plan("v", specs, runs)
    why = {specs[runs[i]["lines"][0]]["line"]: w for i, (_, _, w) in plan.items()}
    assert "l2" not in why                              # thật -> thật cùng đoạn: cắt thẳng
    assert why["l3"] == "style"                         # thật -> vẽ
    assert why["l4"] == "story"                         # vào chương nhân vật: kể chuyện, không phải fadeblack
    assert why["l5"] == "evidence"                      # thẻ clip hiện ra
    assert "l6" not in why                              # ghi đè none
    assert why["l7"] == "twist"


def _tone(path, expr, sec=40):
    import subprocess as sp
    sp.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"aevalsrc='{expr}':s=22050:d={sec}", str(path)], check=True)


def test_music_calm_ranking_and_mix(tmp_path, monkeypatch):
    import subprocess as sp
    import numpy as np
    from studio import music, project
    lib = tmp_path / "music"
    lib.mkdir()
    # êm: hợp âm trầm đều; ồn: tiếng gõ dồn dập, sáng
    _tone(lib / "calm.wav", "0.2*sin(2*PI*220*t)+0.15*sin(2*PI*277*t)+0.1*sin(2*PI*330*t)")
    _tone(lib / "busy.wav", "0.6*sin(2*PI*3000*t)*lt(mod(t,0.125),0.02)+0.3*sin(2*PI*1800*t)*lt(mod(t,0.25),0.03)")
    (lib / "calm.txt").write_text("Music: Calm Pad (test)\n", encoding="utf-8")
    monkeypatch.setattr(music, "MUSIC_DIR", lib)
    ranked = music.tracks()
    assert [t["name"] for t in ranked] == ["calm.wav", "busy.wav"]
    assert ranked[0]["credit"] == "Music: Calm Pad (test)"
    pdir = tmp_path / "v"
    pdir.mkdir()
    monkeypatch.setattr(project, "pdir", lambda slug: pdir)
    seq = music.plan("v", 70)                          # 70 s > một bài 40 s: nối bài, đủ dài
    assert sum(t["dur"] for t in seq) - music.XFADE * (len(seq) - 1) >= 70
    project.save("v", "package.json", {"music": "none"})
    assert music.plan("v", 70) == []
    project.save("v", "package.json", {})
    voice = tmp_path / "voice.wav"
    _tone(voice, "0.3*sin(2*PI*180*t)*lt(mod(t,4),2.5)", 20)   # nói 2.5 s, nghỉ 1.5 s
    inputs, fc, _ = music.mix_args("v", voice, 20, 2)    # như lệnh ghép thật: 0 = hình, 1 = giọng, 2.. = nhạc
    out = tmp_path / "mix.wav"
    sp.run(["ffmpeg", "-y", "-v", "error", "-i", str(voice), "-i", str(voice), *inputs, "-filter_complex",
            fc, "-map", "[a]", "-ar", "11025", "-ac", "1", str(out)], check=True)
    mixed = music._pcm(out)
    sr = music.SR
    tt = np.arange(len(mixed)) / sr
    gap = (tt % 4 > 2.8) & (tt % 4 < 3.9) & (tt > 4) & (tt < 16)     # lúc nghỉ: chỉ có nhạc
    talk = (tt % 4 > 0.3) & (tt % 4 < 2.2) & (tt > 4) & (tt < 16)    # lúc nói
    rms = lambda x: np.sqrt((x ** 2).mean())
    v = music._pcm(voice)
    vt = np.arange(len(v)) / sr
    voice_rms = rms(v[(vt % 4 > 0.3) & (vt % 4 < 2.2)])
    music_db = 20 * np.log10(rms(mixed[gap]) / voice_rms)
    assert -32 < music_db < -16                          # nhạc nghe thấy nhưng nằm sâu dưới giọng
    talk_db = 20 * np.log10(rms(mixed[talk]) / voice_rms)
    assert abs(talk_db) < 1.5                            # lúc nói: vẫn là giọng, nhạc không lấn


def test_music_bad_file_is_skipped(tmp_path, monkeypatch):
    from studio import music
    lib = tmp_path / "music"
    lib.mkdir()
    (lib / "broken.mp3").write_bytes(b"not audio at all")
    _tone(lib / "tiny.wav", "0.2*sin(2*PI*220*t)", 0.6)
    _tone(lib / "ok.wav", "0.2*sin(2*PI*220*t)", 40)
    monkeypatch.setattr(music, "MUSIC_DIR", lib)
    names = [t["name"] for t in music.tracks() if t["dur"] >= 30]
    assert names == ["ok.wav"]


def test_transition_override_bad_seconds_does_not_crash(tmp_path, monkeypatch):
    from studio import render, project
    pdir = tmp_path / "v"
    (pdir / "assets").mkdir(parents=True)
    monkeypatch.setattr(project, "pdir", lambda slug: pdir)
    project.save("v", "script.json", {"sections": [{"id": "s1", "kind": "point", "chapter": "A",
                                                    "lines": [{"id": "l1"}, {"id": "l2"}, {"id": "l3"}]}]})
    specs = [{"line": l, "bg": b, "clip": "", "dur": 3.0, "beat": {}} for l, b in (("l1", "a"), ("l2", "b"), ("l3", "c"))]
    specs[1]["transition"] = "fadeblack:0.5s"
    specs[2]["transition"] = "dissolve:abc"
    runs = [r for r in render._runs(specs) if r["nf"] > 0]
    plan = render.transition_plan("v", specs, runs)
    assert plan[1][:2] == ("fadeblack", 15) and plan[2][0] == "dissolve"


def test_sfx_plan_rules_and_mix(tmp_path, monkeypatch):
    """Luật SFX dùng chung mọi ngôn ngữ: đọc loại thẻ / loại đoạn / ký hiệu, không đọc chữ."""
    import numpy as np
    from studio import project, sfx
    pdir = tmp_path / "v"
    pdir.mkdir()
    monkeypatch.setattr(project, "pdir", lambda slug: pdir)
    project.save("v", "script.json", {"sections": [
        {"id": "s01", "kind": "hook", "lines": [{"id": f"s01-0{i}"} for i in range(1, 5)]},
        {"id": "s02", "kind": "twist", "lines": [{"id": "s02-01"}, {"id": "s02-02"}]},
        {"id": "s03", "kind": "cta", "lines": [{"id": "s03-01"}, {"id": "s03-02"}]}]})
    cards = {"s01-02": [{"type": "big", "text": "なぜ？"}],                 # tiếng Nhật: dấu hỏi toàn khổ
             "s01-03": [{"type": "stat", "value": "3", "sub": "↑"}],          # quá gần âm trước: bỏ
             "s01-04": [{"type": "focus", "text": "x"}],                     # ưu tiên 1: luôn đặt
             "s02-02": [{"type": "term", "term": "t"}]}
    specs = [{"line": l, "start": t, "dur": 3, "clip": "", "beat": {"cards": cards.get(l, [])}}
             for l, t in [("s01-01", 0), ("s01-02", 10), ("s01-03", 12), ("s01-04", 14), ("s02-01", 15),
                          ("s02-02", 30), ("s03-01", 33), ("s03-02", 34)]]
    project.save("v", "beats.json", {"beats": [{"line": "s03-01", "sfx": "none"}]})
    got = [(e["line"], e["sound"]) for e in sfx.plan("v", specs)]
    assert got == [("s01-01", "sparkle"), ("s01-02", "hmm"), ("s01-04", "reveal"), ("s02-01", "whoosh"),
                   ("s02-02", "ding_up"), ("s03-02", "shimmer_up")]
    project.save("v", "package.json", {"sfx": "none"})
    assert sfx.plan("v", specs) == []
    project.save("v", "package.json", {})
    voice = tmp_path / "narration.wav"
    _tone(voice, "0.3*sin(2*PI*180*t)", 38)
    out = sfx.mix("v", specs, voice)
    y, v = sfx._pcm(out), sfx._pcm(voice)
    assert len(y) >= len(v) and np.abs(y).max() <= 1.0
    k = int(14 * sfx.SR)                                  # chỗ có reveal: khác giọng gốc, nhưng nhỏ hơn giọng
    diff = y[k:k + sfx.SR // 2] - v[k:k + sfx.SR // 2]
    assert 0 < np.sqrt((diff ** 2).mean()) < np.sqrt((v ** 2).mean()) / 2
    assert project.load("v", "frames/sfx.json")[0]["sound"] == "sparkle"


def test_transition_override_reaches_plan_from_beats(tmp_path, monkeypatch):
    """beats.json "transition" phải đi qua frame_specs tới transition_plan (trước đây bị rơi mất ở frame_specs),
    và không nằm trong "beat" (khoá cache lớp thẻ: thêm vào đó thì mọi khung cũ bị vẽ lại)."""
    from studio import render, project
    pdir = tmp_path / "v"
    (pdir / "assets").mkdir(parents=True)
    monkeypatch.setattr(project, "pdir", lambda slug: pdir)
    for a in ("a", "b", "c"):
        (pdir / "assets" / f"{a}.jpg").write_bytes(b"x")
    project.save("v", "script.json", {"sections": [{"id": "s1", "kind": "point", "chapter": "A",
                                                    "lines": [{"id": l, "text": "t"} for l in ("l1", "l2", "l3")]}]})
    project.save("v", "beats.json", {"beats": [{"line": "l1", "bg": "a"},
                                               {"line": "l2", "bg": "b", "transition": "fadeblack:0.5"},
                                               {"line": "l3", "bg": "c"}]})
    project.save("v", "audio/timeline.json", {"duration": 9.0, "lines": [{"line": "l1", "start": 0.0},
                                                                         {"line": "l2", "start": 3.0},
                                                                         {"line": "l3", "start": 6.0}]})
    specs = render.frame_specs("v")
    assert specs[1]["transition"] == "fadeblack:0.5" and "transition" not in specs[1]["beat"]
    runs = [r for r in render._runs(specs) if r["nf"] > 0]
    plan = render.transition_plan("v", specs, runs)
    assert plan[1] == ("fadeblack", 15, "beats") and 2 not in plan     # l3: cùng đoạn, vẽ -> vẽ: cắt thẳng
