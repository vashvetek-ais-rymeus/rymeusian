// 構文パターンの掛け合わせ検証。表のデータは syntax_patterns.py が生成する syntax-patterns-data.typ
#import "syntax-patterns-data.typ": sections, excluded

#set document(title: "リュメウス語 構文パターン検証")
#set text(font: ("Noto Sans CJK JP", "Noto Sans"), lang: "ja", size: 9.5pt)
#set page(width: 21cm, height: 29.7cm, margin: (x: 1.4cm, y: 1.6cm),
  footer: context align(center, text(size: 8pt, fill: luma(110), counter(page).display())))
#set par(justify: true, leading: 0.8em)
#show table: set par(justify: false)
#set heading(numbering: none)
#show heading.where(level: 1): set text(size: 16pt)
#show heading.where(level: 2): it => { v(0.6em); text(size: 12pt, it); v(0.2em) }

#let status-color(s) = if s == "破綻" { rgb("#f3d3d3") } else if s == "要確認" { rgb("#f6ebc8") } else { white }
#let status-chip(s) = box(fill: if s == "OK" { luma(225) } else { status-color(s) }, radius: 50%,
  inset: (x: 0.55em, y: 0.2em), text(size: 8pt, s))

= リュメウス語 構文パターン検証

#text(size: 8.5pt, fill: luma(90))[2026/11/23 議事録の todo「あり得る構文パターンを全部掛け合わせる（破綻がないか検証するため）」への対応。規則は Google ドキュメント「リュメウス語文法書（仮）」の 2026/12/26 更新版による（前回は 12/05 版）。]

== 検証のやり方

文法書の規則から構文の要素（語順、意味の型、省略、述語の組み立て、態、補語の格、対名詞修飾句、重文、複文）を取り出し、組み合わせを機械的に作った（全 #sections.map(s => s.rows.len()).sum() 通り）。それぞれの文について、語の形だけから構成単位の役割（主格補語・述語・対格補語など）を一通りに読み取れるかを判定した。従属節や等位接続詞を含む文は、区切り方をすべて試し、規則どおりに読める区切り方がいくつあるかを数えた。判定に使った規則は次のとおり。

- 前置詞（a- で始まる）が付いた名詞はその格の補語、前置詞のない名詞は主格補語。コピュラ zet は対格を要求する。
- 修飾語は修飾される語の後ろに付く。対名詞修飾句（形容詞タイプ -in、名詞タイプ ais 句・-is、節タイプ zea・zua）は必ず被修飾名詞の直後に、対形容詞修飾句は必ず被修飾形容詞の直後に置く。否定 mien は否定したい語の直後に置く（動詞の後は mic、名詞の後は min）。
- 述語は動詞部分（動詞、または接続詞 i で結ばれた動詞）と修飾部分（飾動形 -ic の形容詞）からなる。修飾部分は補語を挟んで離れてもよいが、動詞部分より後ろに置く。
- 語順はある程度自由で、既知の構成単位は省略してよい。foa は文中のどこに置いてもよい。
- 重文は等位接続詞（ir ʃar ber dir zer）で節を結ぶ。ir は名詞どうしも結ぶ。複文は、名詞を修飾する zea（節の中に名詞の抜けが1つ）・zua（抜けなし）と、補語になる付加節補語 aofa・aoʃa・dua・fiktea・ʃaktea・apea、引用節補語 zoa（どちらも抜けなし）で節を組み込む。

規則上作れない文（許可されていない文法）は、組み合わせに入れていない。外したものは次の #excluded.len() 種類で、どの例も上の規則では読めないことを確かめてある。

#table(
  columns: (auto, auto, 1fr),
  stroke: 0.4pt + luma(200),
  inset: (x: 0.45em, y: 0.35em),
  fill: (x, y) => if y == 0 { luma(235) },
  table.header([*外した文の型*], [*例*], [*理由*]),
  ..excluded.map(e => (text(size: 8.5pt, e.kind), e.example, text(size: 8.5pt, e.reason))).flatten(),
)

文法書で見出しやメモだけになっている形（名詞の「直置き」、ap+名詞-is、対形容詞修飾句の節タイプ、zaofa）は、規則がまだないので対象にしていない。apea は文法書の一覧で「apea?」と書かれているが、ほかの付加従位接続詞と同じ形で組んだ。

判定は3段階。#status-chip("OK") 役割が一通りに決まる。#status-chip("要確認") 形では読めるが、規則が決まっていない、または文脈が要る。#status-chip("破綻") 形だけでは役割が決まらない、または規則どおりに読めない。

== わかったこと

#let count(st) = sections.map(s => s.rows.filter(r => r.status == st).len()).sum()
全 #sections.map(s => s.rows.len()).sum() 通りのうち、OK #count("OK")、要確認 #count("要確認")、破綻 #count("破綻")。

*破綻*（13件はすべて表 I で、原因はどれも、従属節の終わりが形で示されないこと）
+ *従属節の後ろに補語が続くとき（9件）。* 9つの従位接続詞のどれでも、後ろの補語が従属節に入るのか主節に入るのかで2通り以上に読める。例：「vak paset an nek aofa nok paset an rof ap nasp.」の ap nasp は、どちらの節にも付けられる。文法書のメモ「節補語のあとに他補語が来る時どうする」に当たる。
+ *引用節補語 zoa（3件）。* 節が文末にあっても文頭にあっても2通りに読める。文法書の例「vak fat zoa ʃet i paset an nek.」も、an nek を「食べたい」の対格とも「言った」の対格とも読める。引用節補語と対格補語を1つの節に同時に置けないと決めれば、この3件は一通りに決まる。
+ *離れた修飾部分（1件）。* 「vak paset an nek aofa nok paset mic.」の mic は、主節の述語にも従属節の述語にも付けられる。

終句終節符「,」で従属節を閉じた12通りは、すべて OK だった。「,」を必須にするかどうかの規定が要る。

*要確認*
+ *動詞の意味に頼って決まるもの（表 I の2件）。* 文法書の例「vak set aof nesp aofa vak paset an nek.」は、形だけなら an nek を set の対格とも読める。set は自動詞で対格補語を取らないので、意味から一通りに決まる。
+ *1つの名詞に対名詞修飾句を2つ付けるとき（表 G の4件）。* 「rof grain ais nok」のように重ねると、2つ目は「必ず被修飾名詞の直後」という規則を満たさない。重ねてよいか、よいなら順序をどうするかの規則がない。
+ *飾動形の形容詞が続くときの修飾先（表 C・E の7件）。* 「paset graic mic」「paset graic nokaic」「gezset an vak kaven graic」で、後ろの形容詞が直前の形容詞を修飾するのか、動詞部分を修飾するのかが形で決まらない（「大いには食べない」か「大いに食べない」か、など）。
+ *ir の読み分け（表 H の3件）。* 「vak paset an rof ir nek.」は名詞どうしの並列（魚とそれを食べる）とも、述語を省略した重文とも読める。「vak paset an rof ir an nek.」のように前置詞の付いた補語どうしを ir で結べるかも規則にない。
+ *述語の省略（表 B の4件、表 I の1件）。* 「an nek.」のように述語のない文や、「vak paset an nek ʃaktea an nak.」のように従属節の述語を省略した文は、文脈で補えば読める（文法書どおり）。

*前回（12/05 版）からの変更*
+ 規則上作れない文を組み合わせから外した（上の一覧）。同じ 12/05 版の規則で外すと、126通り・OK 108・要確認 14・破綻 4 だった。
+ 引用の従位接続詞を zua から zoa に改め、zua は名詞を修飾する完全名詞節として組み直した。
+ 付加節補語の接続詞5語（aoʃa・dua・fiktea・ʃaktea・apea）を加え、9つの従位接続詞すべてで節の位置を掛け合わせた（表 I）。破綻の件数が増えたのは、同じ原因を接続詞ごとに数えているため。
+ 対名詞修飾句の形容詞タイプ -in と小属格 -is を加えた（表 G）。

*文法書の表記の食い違い（12/26 版で残っているもの）*
+ 「～まだ、前に」の接続詞：一覧は ʃaktea、例文は faktea。
+ 受動使役の接頭辞：本文は erge-、例は ger-（gerpasauket）。
+ 第5章の例 ergeapset ← paset で、paset に erge- を付けた形（ergepaset）になっていない。
+ nok（その人）に訳「それ」が付いている例が2つある（因格補語の例 nok erpaset ak vak、具格補語の例 paset an nok ant poʃ）。

*問題がなかったもの*：他動詞文の意味の型6通り×語順6通り（表 A）、態4種のすべての並べ方（表 D）、斜格補語6種をどの位置に置いた場合と補語の並びの入れ替え（表 F）、対名詞修飾句を1つだけ付けた文（表 G）、等位接続詞5種で完全な節を結んだ重文（表 H）は、すべて役割が一通りに決まった。

#for sec in sections {
  heading(level: 2, "表 " + sec.key + "　" + sec.title)
  text(size: 8.5pt, fill: luma(70), sec.note)
  v(0.3em)
  table(
    columns: (auto, 12em, 1fr, auto),
    stroke: 0.4pt + luma(200),
    inset: (x: 0.45em, y: 0.35em),
    fill: (x, y) => if y == 0 { luma(235) },
    table.header([*組み合わせ*], [*文*], [*読み取った役割 ／ 問題点*], [*判定*]),
    ..sec.rows.map(r => (
      table.cell(fill: status-color(r.status), text(size: 8.5pt, r.label)),
      table.cell(fill: status-color(r.status), r.sentence),
      table.cell(fill: status-color(r.status), {
        text(size: 8.5pt, r.roles.split("\n").join(linebreak()))
        if r.problems != "" { linebreak(); text(size: 8.5pt, weight: "bold", r.problems) }
      }),
      table.cell(fill: status-color(r.status), align(center, status-chip(r.status))),
    )).flatten(),
  )
}
