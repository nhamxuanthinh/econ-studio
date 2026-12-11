"""Chạy trọn tts.synthesize với ai33 giả lập trả audio giọng thật (bộ thử của eval_align) và so mốc
từng câu trên toàn video (qua nhiều đoạn, khoảng nghỉ giữa đoạn, chuẩn hoá âm lượng) với mốc chuẩn.

  python tools/eval_tts_pipeline.py <thư mục bộ thử> [--cues]
  --cues: ai33 giả lập trả kèm transcript SRT (cue cắt giữa câu, mốc lệch ±0.15 s, chữ bỏ dấu câu)
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import eval_align as E  # noqa: E402
from studio import config, langs, project, tts  # noqa: E402


def main(d: Path, with_cues: bool = False) -> dict:
    secs = json.loads((d / "sections.json").read_text(encoding="utf-8"))["ja"]
    tmp = Path(tempfile.mkdtemp())
    config.S.__class__.data_dir = property(lambda self: tmp)
    langs.Lang.voice_id = property(lambda self: "elevenlabs_eval")
    (tmp / "studio" / "e").mkdir(parents=True)
    project.save("e", "brief.json", {"lang": "ja"})
    project.save("e", "script.json", {"sections": [
        {"id": f"s{i + 1:02d}", "lines": [{"id": f"s{i + 1:02d}-{k + 1:02d}", "text": t} for k, t in enumerate(sec)]}
        for i, sec in enumerate(secs)]})
    audio, truth = {}, {}
    for i, sec in enumerate(secs):
        files = sorted((d / "lines").glob(f"ja_{i + 1}_Haruka_0_*.wav"), key=lambda p: int(p.stem.rsplit("_", 1)[1]))
        out = d / f"pipe_{i}.wav"
        starts = E.build(files, out, 0.003, i, E.HARD if i % 2 else E.PAUSES)
        audio["\n".join(sec)] = out.read_bytes()
        truth[i] = starts
    ids = {}
    tts._create = lambda text, v, c: ids.setdefault(f"t{len(ids)}", text) and f"t{len(ids) - 1}"
    srts = {}
    if with_cues:
        import random
        rnd = random.Random(3)
        for i, sec in enumerate(secs):
            st = truth[i] + [None]
            rows, n = [], 0
            for k, t in enumerate(sec):
                a = st[k] + rnd.uniform(-0.15, 0.15)
                b = (st[k + 1] if st[k + 1] is not None else st[k] + 3) - 0.2
                h = len(t) // 2                      # cue cắt giữa câu, như transcript thật
                for (x, y, txt) in ((a, (a + b) / 2, t[:h]), ((a + b) / 2, b, t[h:])):
                    n += 1
                    f = lambda v: f"00:{int(max(v, 0) // 60):02d}:{max(v, 0) % 60:06.3f}".replace(".", ",")
                    rows.append(f"{n}\n{f(x)} --> {f(y)}\n{txt.strip('。、！？')}\n")
            srts["\n".join(sec)] = "\n".join(rows)
    tts._poll = lambda tid: {"status": "done", "credit_cost": 1,
                             "metadata": {"audio_url": tid, **({"srt": srts[ids[tid]]} if with_cues else {})}}
    tts._download = lambda url: audio[ids[url]]
    info = tts.synthesize("e", dry=False)
    # mốc chuẩn trên toàn video = đầu đoạn + mốc trong đoạn
    errs, sec_start = [], 0.0
    for i, sec in enumerate(secs):
        lines = [x for x in info["lines"] if x["section"] == f"s{i + 1:02d}"]
        sec_start = lines[0]["start"]
        errs += [abs(x["start"] - (sec_start + t)) for x, t in zip(lines[1:], truth[i][1:])]
    return {"lines": len(info["lines"]), "audio_min": round(info["duration"] / 60, 2), "align": {k: v for k, v in info["align"].items() if k != "sections"},
            "max_err": round(max(errs), 3), "mean_err": round(sum(errs) / len(errs), 3)}


if __name__ == "__main__":
    print(json.dumps(main(Path(sys.argv[1]), "--cues" in sys.argv), ensure_ascii=False, indent=1))
