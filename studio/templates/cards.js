// Dựng một khung từ dữ liệu beat. Python gọi: await window.renderBeat(beat) rồi chụp màn hình.
// beat = { bg: url, topic, source, sub, logo, cards: [card, ...] }  (tối đa 2 thẻ cạnh nhau)
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const mark = m => m === "✓" || m === "o" || m === "ok" ? '<span class="ok">✓</span>' : m === "✕" || m === "x" || m === "no" ? '<span class="no">✕</span>' : esc(m);
const label = t => t ? `<div class="label">${esc(t)}</div>` : "";
const TERM_LABEL = { ko: "오늘의 말", ja: "今日のことば" };
const tilt = i => (i % 2 ? "tilt-r" : "tilt-l");

function arc(pct, r, cx, cy, start, sweep) {
  const a0 = start * Math.PI / 180, a1 = (start + sweep * pct / 100) * Math.PI / 180;
  const x0 = cx + r * Math.cos(a0), y0 = cy + r * Math.sin(a0), x1 = cx + r * Math.cos(a1), y1 = cy + r * Math.sin(a1);
  return `M ${x0} ${y0} A ${r} ${r} 0 ${sweep * pct / 100 > 180 ? 1 : 0} 1 ${x1} ${y1}`;
}

const CARDS = {
  stat: (c, i) => `<div class="card stat tape ${tilt(i)}">${label(c.label)}
      <div class="value fit">${esc(c.value)}<small>${esc(c.unit)}</small></div>
      ${c.sub ? `<div class="sub">${esc(c.sub)}</div>` : ""}</div>`,

  vs: (c, i) => `<div>${c.title ? `<div class="vs-title">${label(c.title)}</div>` : ""}
      <div class="card vs ${tilt(i)} ${c.left?.src || c.right?.src ? "with-pic" : ""}">
      ${["left", "right"].map(k => { const s = c[k] || {}; return `<div class="side ${k}">${s.src ? `<img class="pic" src="${s.src}">` : ""}
        <div class="k">${esc(s.label)}</div><div class="v fit">${esc(s.value)}</div>${s.mark ? `<div class="m">${mark(s.mark)}</div>` : ""}</div>`; }).join('<div class="mid">VS</div>')}
      </div></div>`,

  donut: (c, i) => { const p = Math.max(0, Math.min(100, +c.value || 0));
    return `<div class="card ring ${tilt(i)}"><svg viewBox="0 0 340 340">
      <circle cx="170" cy="170" r="130" fill="none" stroke="#ddd0b8" stroke-width="56"/>
      ${p >= 99.9 ? '<circle cx="170" cy="170" r="130" fill="none" stroke="#ff7a1a" stroke-width="56"/>' :
        `<path d="${arc(p, 130, 170, 170, -90, 360)}" fill="none" stroke="#ff7a1a" stroke-width="56"/>`}
      </svg><div>${label(c.label)}<div class="big">${esc(c.display ?? p + "%")}</div><div class="txt">${esc(c.sub)}</div></div></div>`; },

  gauge: (c, i) => { const p = Math.max(0, Math.min(100, +c.value || 0));
    return `<div class="card gauge ${tilt(i)}">${label(c.label)}<svg viewBox="0 0 520 300">
      <path d="${arc(100, 210, 260, 270, 180, 180)}" fill="none" stroke="#ddd0b8" stroke-width="50"/>
      <path d="${arc(p, 210, 260, 270, 180, 180)}" fill="none" stroke="#ff7a1a" stroke-width="50"/>
      <line x1="260" y1="270" x2="${260 + 170 * Math.cos(Math.PI * (1 + p / 100))}" y2="${270 + 170 * Math.sin(Math.PI * (1 + p / 100))}" stroke="#2b2622" stroke-width="12" stroke-linecap="round"/>
      <circle cx="260" cy="270" r="18" fill="#2b2622"/></svg>
      <div class="ends"><span>${esc(c.left)}</span><span>${esc(c.right)}</span></div></div>`; },

  // display đã có sẵn đơn vị: không thêm unit lần nữa; số dài thì thu cỡ chữ, không bao giờ xuống dòng giữa số
  bars: (c, i) => { const numTag = t => { t = String(t); const n = [...t].length;
      return `<div class="num" style="font-size:${n > 5 ? Math.max(26, Math.round(46 * 5 / n)) : 46}px">${esc(t)}</div>`; };
    const items = c.items || [], max = Math.max(...items.map(x => +x.value || 0), 1);
    return `<div class="card bars ${tilt(i)}">${label(c.title)}<div class="plot">${items.map(x => `<div class="col">
      ${numTag(x.display ?? `${x.value}${c.unit || ""}`)}
      <div class="bar ${x.highlight ? "hi" : ""}" style="height:${Math.max(4, 330 * (+x.value || 0) / max)}px"></div></div>`).join("")}</div>
      <div class="labs">${items.map(x => `<div>${esc(x.label)}</div>`).join("")}</div></div>`; },

  timeline: (c, i) => `<div class="card timeline ${tilt(i)}">${label(c.title)}${(c.items || []).map(x =>
      `<div class="row"><div class="when">${esc(x.when)}</div><div class="what">${esc(x.text)}</div></div>`).join("")}</div>`,

  checklist: (c, i) => `<div class="card checklist tape ${tilt(i)}">${label(c.title)}${(c.items || []).map(x =>
      `<div class="item"><span class="mk">${mark(x.mark || "✓")}</span><span>${esc(x.text)}</span></div>`).join("")}</div>`,

  polaroid: (c, i) => `<div class="polaroid ${tilt(i + 1)}"><img src="${c.src}">
      <div class="cap">${esc(c.caption)}</div>${c.tag ? `<div class="corner tag">${esc(c.tag)}</div>` : ""}</div>`,

  sticker: (c) => `<div class="sticker ${c.small ? "small" : ""}"><img src="${c.src}">${c.tag ? `<div class="tag">${esc(c.tag)}</div>` : ""}</div>`,

  character: (c) => `<div class="sticker character"><img src="${c.src}"><div class="tags">
      ${c.name ? `<div class="tag">${esc(c.name)}</div>` : ""}${c.tag ? `<div class="tag dark">${esc(c.tag)}</div>` : ""}</div></div>`,

  note: (c) => `<div class="note">${esc(c.text)}</div>`,

  headline: (c) => `<div class="headline"><div class="outlet">${esc(c.outlet)}</div><div class="t">${esc(c.title)}</div>
      <div class="d">${esc(c.date)}</div></div>`,

  big: (c) => `<div class="big ${esc(c.color || "")}"><div class="t">${esc(c.text)}</div>${c.sub ? `<div class="s">${esc(c.sub)}</div>` : ""}</div>`,

  term: (c, i) => `<div class="card term ${tilt(i)}"><div class="label">${esc(c.label || TERM_LABEL[document.documentElement.lang] || TERM_LABEL.ko)}</div>
      <div class="t">${esc(c.term)}</div><div class="g">${esc(c.gloss)}</div></div>`,

  question: (c, i) => `<div class="card question tape ${tilt(i)}"><div class="q">${esc(c.q)}</div><div class="opts">
      <div class="opt"><b>A</b><span>${esc(c.a)}</span></div><div class="opt"><b>B</b><span>${esc(c.b)}</span></div></div></div>`,

  scene: (c) => `<div class="scene"><img src="${c.src}"></div>`,

  // màn chữ nhấn ý (học từ kênh 숨은 설계): phủ tối cả khung, chữ trắng, phần trong [ ] tô vàng
  focus: (c) => `<div class="focus"><div class="t">${esc(c.text).replace(/\[([^\]]+)\]/g, "<em>$1</em>")}</div>
      <div class="rule"></div>${c.sub ? `<div class="s">${esc(c.sub)}</div>` : ""}</div>`,

  // video rõ nét trong khung (ffmpeg ghép video vào đúng ô rect); ở đây chỉ vẽ viền, bóng và chú thích bên trái
  clip: (c) => { const [x, y, w, h] = c.rect || [720, 170, 1040, 585];
    return `<div class="clipframe" style="left:${x - 18}px;top:${y - 18}px;width:${w + 36}px;height:${h + 36}px">
      ${c.tag ? `<div class="corner tag">${esc(c.tag)}</div>` : ""}</div>
      <div class="clipcap" style="top:${y}px;height:${h}px;width:${x - 150}px">${label(c.label)}
      <div class="t">${esc(c.caption)}</div></div>`; },

  // ---- ngách nấu ăn (kênh mẫu 오천년의 지혜): nền là cảnh nấu rõ nét, thẻ nhỏ ở góc, không che tay/nồi ----
  // nhãn bước góc trên phải: vàng, viền xanh đậm
  step: (c) => `<div class="ck-step">${esc(c.text)}</div>`,
  // ✕ đỏ (cách sai) / ○ xanh (cách đúng) cỡ lớn giữa-phải
  mark: (c) => `<div class="ck-mark"><svg viewBox="0 0 300 300">${c.mark === "o"
      ? '<circle cx="150" cy="150" r="112" fill="none" stroke="#fff" stroke-width="62"/><circle cx="150" cy="150" r="112" fill="none" stroke="#19b34a" stroke-width="42"/>'
      : '<path d="M48 48 L252 252 M252 48 L48 252" stroke="#fff" stroke-width="70" stroke-linecap="round"/><path d="M48 48 L252 252 M252 48 L48 252" stroke="#e8231c" stroke-width="48" stroke-linecap="round"/>'}</svg></div>`,
  // giấy ghi chú trắng, mỗi dòng ✕ (gạch ngang) hoặc ○
  xo: (c) => `<div class="ck-xo">${(c.items || []).map(x => `<div class="row ${x.mark === "o" ? "o" : "x"}">
      <span class="mk">${x.mark === "o" ? "○" : "✕"}</span><span class="tx">${esc(x.text)}</span></div>`).join("")}</div>`,
  // thanh đo hai đầu (탁함 ↔ 맑음), mũi tên ở value 0-100
  meter: (c) => { const p = Math.max(0, Math.min(100, +c.value || 0));
    return `<div class="ck-meter"><div class="ends"><span>${esc(c.left)}</span><span>${esc(c.right)}</span></div>
      <div class="track"><div class="arrow" style="left:${p}%">▼</div></div></div>`; },
  // huy hiệu "+1" (thêm nguyên liệu) / "!" (lưu ý)
  badge: (c) => `<div class="ck-badge ${c.text === "!" ? "warn" : ""}">${esc(c.text)}</div>`,
  // số to vàng: thời gian / lượng ("딱" nhỏ phía trên)
  num: (c) => `<div class="ck-num">${c.sub ? `<div class="s">${esc(c.sub)}</div>` : ""}<div class="v">${esc(c.value)}<small>${esc(c.unit)}</small></div></div>`,
};

window.CARD_TYPES = Object.keys(CARDS);

// Lớp nền (plate) và lớp thẻ (overlay) vẽ riêng; ffmpeg ghép nền video/ảnh với overlay trong suốt.
window.renderPlate = async function (url, niche) {
  document.body.className = "plate" + (niche === "cook" ? " cook" : "");
  const im = document.getElementById("bgimg");
  im.src = url;
  await im.decode();
  return true;
};

window.renderBeat = async function (b) {
  const overlay = !b.bg;                          // không có nền -> chụp trong suốt
  document.body.className = (overlay ? "overlay" : "") + (b.niche === "cook" ? " cook" : "");
  document.documentElement.style.background = overlay ? "transparent" : "";
  document.getElementById("bgimg").src = b.bg || "";
  document.documentElement.lang = b.lang || "ko";
  document.getElementById("topicname").textContent = b.topic || "";
  document.getElementById("srcline").textContent = b.source || "";
  document.getElementById("logotext").textContent = b.logo || "";
  document.getElementById("subtext").textContent = b.sub || "";
  const layer = document.getElementById("layer");
  layer.innerHTML = (b.cards || []).map((c, i) => {
    const f = CARDS[c.type];
    if (!f) throw new Error("card type lạ: " + c.type);
    return f(c, i);
  }).join("");
  await document.fonts.ready;
  // co chữ cho tới khi không tràn ngang (thẻ vs/stat với số dài như "1만 3천~1만 4천원")
  for (const el of document.querySelectorAll(".fit")) {
    const pc = getComputedStyle(el.parentElement);
    const avail = el.parentElement.clientWidth - parseFloat(pc.paddingLeft) - parseFloat(pc.paddingRight);
    const max = Math.min(parseFloat(getComputedStyle(el).maxWidth) || Infinity, avail - (el.closest(".vs") ? 70 : 0));  // chừa chỗ vòng VS
    let fs = parseFloat(getComputedStyle(el).fontSize);
    const textW = () => { const r = document.createRange(); r.selectNodeContents(el); return r.getBoundingClientRect().width; };
    while (textW() > max && fs > 36) { fs -= 4; el.style.fontSize = fs + "px"; }
  }
  const imgs = [...document.images].filter(im => im.getAttribute("src"));
  await Promise.all(imgs.map(im => im.decode().catch(() => { throw new Error("không tải được ảnh: " + im.src); })));
  return true;
};
