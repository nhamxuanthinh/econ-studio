# Language: Japanese (`lang: ja`)

An adaptation: the template is proven in Korea, not yet in Japan. Keep the structure exactly; make
the wording sound like a Japanese senior-oriented explainer (the 60代・70代 「老後」「年金」「物価」
audience), never like a translation from Korean.

## Audience and register

- Japanese aged 60+. です・ます調 throughout, a few short plain-form lines for rhythm
  (「ところが、です。」). Address viewers as 皆さん / 皆さんのお宅; say 私たち.
- Line: 12-30 characters, 36 recommended max, 46 hard max. Speed 330 characters/min.
- Kanji load: prefer common kanji; write hard words in kana (「賄う」→「まかなう」). Kanji/kana as a
  senior would read in a newspaper.
- Everyday quantities: 4人に3人, 10回に8回, 東京ドーム○杯分, 25トンのダンプカー, マンション30階建て,
  お茶碗○杯. Japanese seniors relate to 昭和の頃 / バブルの頃 for nostalgia.
- Say who is not at fault: 誰かが悪いわけではないのに.
- Hedges: 業界推計, 推定, 〜とされています.

## Key lines

| key | wording (vary it, keep the beat) |
|---|---|
| HALF-RIGHT | その通りです。でも、それは半分だけ正解です。 (keep 半分) |
| PROMISE | 残りの半分が何なのか、今日は順番に見ていきます。 |
| THREE-ODD-THINGS | まず、おかしなことを三つ見てみましょう。 |
| FICTIONAL | いくつかの実例をもとにした、架空の人物です。 (must contain 架空) |
| TERM-COIN | 今日はこれを「X」と呼ぶことにします。 (term in 「」, 3-6 morae, e.g. 「逆さ帳簿」) |
| FIRST/SECOND/THIRD | 一つ目は、/ 二つ目は、/ 三つ目は、 |
| BRIDGE / NEXT | ところが… / 次は… |
| TWIST | ところが、ここで話がひっくり返ります。 |
| FAIR | 公平のために言っておくと / 片方の話だけではいけませんので |
| top7 criterion | 傷の浅い順に (rank words: 第7位 … 第1位; checks look for 1位) |

Phrase bank: 信じがたいかもしれませんが · ここで一つ押さえておきたいことがあります ·
残りの半分はここに隠れています · 首をかしげる方も多いでしょう · これがなぜ私たちの話かというと ·
覚えている方も多いはずです. Limit 「AではなくB」 to 5.

Hook example: 「3年前は行列して買っていた米が、今年は…」 → 「あの時買った分、まだ残ってるのよ」.

## Numbers in `tts`

Write every number and its counter in hiragana as read, so the engine cannot misread counters:
`"10度" → "じゅうど"`, `"7,114円" → "ななせんひゃくじゅうよえん"`, `"2.5倍" → "にてんごばい"`,
`"1963年" → "せんきゅうひゃくろくじゅうさんねん"`, `"3分" → "さんぷん"`, `"1日" → "ついたち" / "いちにち"`
(pick by meaning), `"4人" → "よにん"`. Keep the rest of the sentence as written.

## Research sources

総務省統計局・e-Stat, 農林水産省, 財務省貿易統計, 日本銀行, 内閣府, 厚生労働省, 消費者庁,
国会会議録, JA・業界団体 reports, 日本経済新聞, NHK, 日本農業新聞 and major dailies. Viewer beliefs:
top comments of popular Japanese YouTube videos and Yahoo!ニュース comments.

## Packaging patterns

- Title: `「[first-person quote / lament]」[what used to be good][paradox with a number]本当の理由`;
  top7: `「[quote]」[group]転落ワースト7` / `…TOP7、1位は…`. Example:
  `「飲む量は減ったのに高くなった」牛乳だけ値上がりが止まらない本当の理由`. Time contrast
  (行列していた → 売れ残る). Japanese titles count full-width characters: aim <= 50.
- Thumbnail `line1` (white quote in 「」, <= 12 chars) 「裏を見て驚いた」; `line2` (cyan, <= 10
  chars) 「国産○○の転落」 / 「○○転落TOP7」; `tag` (lime, ends ?! or …?) 「うちの味噌も?!」.
- Tags: the object, paradox keywords, policy words, `60代`, `老後生活`, `経済の話`, `物価高`, the
  channel name. Hashtags: first is the object (#牛乳).
