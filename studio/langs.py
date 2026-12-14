"""Hồ sơ ngôn ngữ / thị trường. Khuôn kênh (cấu trúc, nhịp, thẻ hình) dùng chung; chỉ những gì
phụ thuộc ngôn ngữ nằm ở đây: giọng đọc, tốc độ, câu then chốt cho kiểm tra, chữ trong mô tả.
Thêm thị trường mới = thêm một Lang + references/lang-<code>.md + bộ font trong cards.css."""
from __future__ import annotations

import os
from dataclasses import dataclass, field, replace

from . import project


@dataclass(frozen=True)
class Lang:
    code: str
    voice_language: str            # tham số language của ai33 /v3/voices
    default_channel: str
    cpm: float                     # ký tự/phút (không tính khoảng trắng) để ước lượng độ dài
    line_warn: int                 # độ dài câu nên <=
    line_err: int                  # độ dài câu tối đa
    fictional_word: str            # lời đọc phải nói ra khi có nhân vật hư cấu
    half_word: str                 # nhịp "đúng nhưng chỉ một nửa" của hook dạng single
    rank_re: str                   # "N위" / "N位": số thứ hạng không cần fact
    rank1: str
    title_endings: tuple[str, ...]
    title_max: int = 40             # tiêu đề ăn khách của kênh mẫu <= 40 ký tự
    quotes: str = "\"“「『"
    ui: dict = field(default_factory=dict)
    niche: str = "econ"             # ngách cook: được đặt giọng/tên kênh riêng (STUDIO_*_COOK_<LANG>)

    def _env(self, name: str) -> str:
        """Biến môi trường riêng cho ngách (STUDIO_VOICE_ID_COOK_KO) nếu có, không thì biến của ngôn ngữ."""
        if self.niche != "econ":
            v = os.environ.get(f"{name}_{self.niche.upper()}_{self.code.upper()}", "")
            if v:
                return v
        return os.environ.get(f"{name}_{self.code.upper()}", "")

    @property
    def voice_id(self) -> str:
        v = self._env("STUDIO_VOICE_ID")
        if not v and self.code == "ko":
            v = os.environ.get("STUDIO_VOICE_ID", "")      # tên cũ
        return v

    @property
    def channel(self) -> str:
        c = self._env("STUDIO_CHANNEL_NAME")
        if self.niche != "econ" and not os.environ.get(f"STUDIO_CHANNEL_NAME_{self.niche.upper()}_{self.code.upper()}"):
            return COOK_CHANNEL.get(self.code, self.default_channel)     # kênh nấu ăn không mượn tên kênh kinh tế
        if not c and self.code == "ko":
            c = os.environ.get("STUDIO_CHANNEL_NAME", "")
        return c or self.default_channel


LANGS: dict[str, Lang] = {
    "ko": Lang(
        code="ko", voice_language="Korean", default_channel="알쏭달쏭 경제", cpm=325,
        line_warn=48, line_err=60, fictional_word="가상", half_word="절반",
        rank_re=r"\d+\s*위", rank1="1위", title_endings=("진짜 이유", "TOP"),
        ui={"key": "📌 핵심 숫자",
            "term": "💡 {term} 이 영상에서 이해를 돕기 위해 붙인 표현입니다.",
            "toc": "✅ 목차", "refs": "▶참고자료", "disc": "▶면책",
            "fic": "· {names} 여러 사례를 바탕으로 만든 가상의 인물입니다.",
            "img": "· 영상 속 그림은 이해를 돕기 위한 연출 이미지입니다.",
            "stock": "· 일부 배경 영상·사진: {providers} (무료 라이선스)",
            "nums": "· 수치는 공개된 기사와 통계를 바탕으로 했으며, 발표 시점에 따라 달라질 수 있습니다.",
            "pin": "댓글로 A 또는 B를 남겨 주세요!"}),
    "ja": Lang(
        code="ja", voice_language="Japanese", default_channel="ふしぎ経済ノート", cpm=330,
        line_warn=36, line_err=46, fictional_word="架空", half_word="半分",
        rank_re=r"\d+\s*位", rank1="1位", title_endings=("本当の理由", "TOP", "ワースト"), title_max=34,
        ui={"key": "📌 主な数字",
            "term": "💡 {term}は、この動画で分かりやすくするために付けた呼び方です。",
            "toc": "✅ 目次", "refs": "▶参考資料", "disc": "▶免責事項",
            "fic": "・{names}は、複数の事例をもとにした架空の人物です。",
            "img": "・映像内のイラストは、理解を助けるための演出です。",
            "stock": "・一部の背景映像・写真：{providers}（フリーライセンス）",
            "nums": "・数値は公開された記事・統計にもとづいており、発表時期によって異なる場合があります。",
            "pin": "コメントでAかBを教えてください！"}),
}


COOK_CHANNEL = {"ko": "살림 한 수"}      # tên mặc định kênh nấu ăn; đặt STUDIO_CHANNEL_NAME_COOK_KO trong .env


def get(code: str) -> Lang:
    if code not in LANGS:
        raise ValueError(f"ngôn ngữ '{code}' chưa hỗ trợ (có: {', '.join(LANGS)})")
    return LANGS[code]


def of(slug: str) -> Lang:
    """Ngôn ngữ của một video, lấy từ brief.json (video cũ không có trường lang = ko)."""
    brief = project.load(slug, "brief.json", {})
    lang = get(brief.get("lang", "ko"))
    return replace(lang, niche=brief["niche"]) if brief.get("niche", "econ") != "econ" else lang
