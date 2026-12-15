# -*- coding: utf-8 -*-
"""
Alto Logic — page generator (AltoMind).

Generates the 19 chapter pages and the curriculum index.

No Stanford text is stored in this repository. Each chapter page offers two
panes: a Korean pane written by the team, and an "원문" pane that frames the
live page on intrologic.stanford.edu (falling back to a plain link when the
frame cannot load).

The Korean pane is NEVER touched: everything between
    <!-- KO:START -->  and  <!-- KO:END -->
in an existing chapters/*.html file is copied through verbatim, so running this
script can never destroy translation work in progress.

    python tools/build.py
"""

import html
import os
import re
import sys

# The Windows console defaults to cp949/cp1252; make the progress log safe.
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "chapters")

COURSE = "Alto Logic"
SOURCE_BASE = "http://intrologic.stanford.edu"

# --------------------------------------------------------------------------
# Chapter metadata. `sections` supplies the Korean scaffold and mirrors the
# live headings of the corresponding Stanford chapter.
# Note: a few upstream headings (4.5 Practical Matters, 10.7 Examples,
# 14 Historical Notes, 17.5 Different Approaches) are commented out in
# Stanford's own HTML, so they are intentionally absent here.
# --------------------------------------------------------------------------
RECAP = ("Recap", "요약")
EXER = ("Exercises", "연습문제")

CHAPTERS = [
    dict(src="preface.html", slug="preface", num=None, label="서문",
         en="Preface", ko="서문",
         blurb="이 과정이 다루는 내용과 학습 방법에 대한 안내입니다.",
         sections=[]),

    dict(src="chapter_01.html", slug="chapter-01", num=1, label="1장",
         en="Introduction", ko="서론",
         blurb="논리적 문장, 논리적 함의, 논리적 증명 — 이 과정 전체의 조감도입니다.",
         sections=[("Introduction", "서론"), ("Logical Sentences", "논리적 문장"),
                   ("Logical Entailment", "논리적 함의"), ("Logical Proofs", "논리적 증명"),
                   ("Symbolic Logic", "기호 논리"), ("Automation", "자동화"),
                   ("Reading Guide", "읽기 안내"), RECAP, EXER]),

    dict(src="chapter_02.html", slug="chapter-02", num=2, label="2장",
         en="Propositional Logic", ko="명제 논리",
         blurb="명제 논리의 구문론과 의미론, 그리고 진리 배정에 따른 평가.",
         sections=[("Introduction", "서론"), ("Syntax", "구문론"), ("Semantics", "의미론"),
                   ("Evaluation", "평가"), ("Satisfaction", "충족"),
                   ("Example - Natural Language", "예시 — 자연어"),
                   ("Example - Digital Circuits", "예시 — 디지털 회로"), RECAP, EXER]),

    dict(src="chapter_03.html", slug="chapter-03", num=3, label="3장",
         en="Propositional Analysis", ko="명제 분석",
         blurb="타당성·충족가능성·동치·함의·일관성이 서로 어떻게 연결되는지 살펴봅니다.",
         sections=[("Introduction", "서론"), ("Logical Properties", "논리적 성질"),
                   ("Logical Equivalence", "논리적 동치"), ("Logical Entailment", "논리적 함의"),
                   ("Logical Consistency", "논리적 일관성"),
                   ("Connections Between Properties and Relationships", "성질과 관계의 연결"),
                   ("Equivalence Rewritings", "동치 재작성"), RECAP, EXER]),

    dict(src="chapter_04.html", slug="chapter-04", num=4, label="4장",
         en="Direct Proofs", ko="직접 증명",
         blurb="공리 도식과 추론 규칙으로 증명을 구성하고, 건전성과 완전성을 논의합니다.",
         sections=[("Introduction", "서론"), ("Axiom Schemas", "공리 도식"),
                   ("Rules of Inference", "추론 규칙"), ("Direct Proofs", "직접 증명"),
                   ("Proof Systems", "증명 체계"),
                   ("Soundness And Completeness", "건전성과 완전성"),
                   RECAP, EXER]),

    dict(src="chapter_05.html", slug="chapter-05", num=5, label="5장",
         en="Natural Deduction", ko="자연 연역",
         blurb="가정을 도입하는 조건부 증명과 피치(Fitch) 표기법.",
         sections=[("Introduction", "서론"), ("Conditional Proofs", "조건부 증명"),
                   ("Fitch", "피치"), ("Soundness And Completeness", "건전성과 완전성"),
                   ("Reasoning Tips", "추론 요령"),
                   ("Some Unnecessary But Useful Rules", "필수는 아니지만 유용한 규칙"),
                   RECAP, EXER]),

    dict(src="chapter_06.html", slug="chapter-06", num=6, label="6장",
         en="Resolution Proofs", ko="분해 증명",
         blurb="절 형식으로 변환한 뒤 분해 원리 하나만으로 증명을 완성합니다.",
         sections=[("Introduction", "서론"), ("Clausal Form", "절 형식"),
                   ("Resolution Principle", "분해 원리"), ("Resolution Reasoning", "분해 추론"),
                   RECAP, EXER]),

    dict(src="chapter_07.html", slug="chapter-07", num=7, label="7장",
         en="Relational Logic", ko="관계 논리",
         blurb="변수와 한정 기호를 도입해 표현력을 크게 확장합니다.",
         sections=[("Introduction", "서론"), ("Syntax", "구문론"), ("Semantics", "의미론"),
                   ("Evaluation", "평가"), ("Satisfaction", "충족"),
                   ("Example - Sorority World", "예시 — 소로리티 월드"),
                   ("Example - Blocks World", "예시 — 블록 월드"),
                   ("Example - Modular Arithmetic", "예시 — 모듈러 산술"), RECAP, EXER]),

    dict(src="chapter_08.html", slug="chapter-08", num=8, label="8장",
         en="Relational Analysis", ko="관계 분석",
         blurb="관계 논리의 논리적 성질과 관계, 그리고 명제 논리와의 대응.",
         sections=[("Introduction", "서론"), ("Logical Properties", "논리적 성질"),
                   ("Logical Relationships", "논리적 관계"),
                   ("Relational Logic and Propositional Logic", "관계 논리와 명제 논리"),
                   RECAP, EXER]),

    dict(src="chapter_09.html", slug="chapter-09", num=9, label="9장",
         en="Model Checking", ko="모델 검사",
         blurb="가능한 모델을 직접 열거해 논리적 성질을 판정하는 방법.",
         sections=[("Introduction", "서론"), ("Truth Tables", "진리표"),
                   ("Boolean Models", "불리언 모델"), ("Non-Boolean Models", "비불리언 모델"),
                   EXER]),

    dict(src="chapter_10.html", slug="chapter-10", num=10, label="10장",
         en="Fitch Proofs", ko="피치 증명",
         blurb="한정 기호를 다루는 네 가지 규칙 — 전칭·존재의 도입과 제거.",
         sections=[("Introduction", "서론"), ("Universal Elimination", "전칭 제거"),
                   ("Universal Introduction", "전칭 도입"),
                   ("Existential Introduction", "존재 도입"),
                   ("Existential Elimination", "존재 제거"),
                   ("Domain Closure", "논의 영역 폐쇄"), RECAP, EXER]),

    dict(src="chapter_11.html", slug="chapter-11", num=11, label="11장",
         en="Term Logic", ko="항 논리",
         blurb="함수 기호를 더해 무한한 대상을 유한한 어휘로 기술합니다.",
         sections=[("Introduction", "서론"), ("Syntax and Semantics", "구문론과 의미론"),
                   ("Evaluation and Satisfaction", "평가와 충족"),
                   ("Example - Peano Arithmetic", "예시 — 페아노 산술"),
                   ("Example - Linked Lists", "예시 — 연결 리스트"),
                   ("Example - Pseudo English", "예시 — 유사 영어"),
                   ("Example - Metalevel Logic", "예시 — 메타수준 논리"), RECAP, EXER]),

    dict(src="chapter_12.html", slug="chapter-12", num=12, label="12장",
         en="Fitch Proofs", ko="피치 증명",
         blurb="항 논리의 한계 — 비컴팩트성, 불완전성, 결정 불가능성.",
         sections=[("Introduction", "서론"),
                   ("Example - Interactive Logic grids", "예시 — 대화형 논리 그리드"),
                   ("Non-Compactness and Incompleteness", "비컴팩트성과 불완전성"),
                   ("Undecidability", "결정 불가능성"), EXER]),

    dict(src="chapter_13.html", slug="chapter-13", num=13, label="13장",
         en="Induction", ko="귀납법",
         blurb="선형·트리·구조적·다차원 귀납으로 무한한 영역을 증명합니다.",
         sections=[("Introduction", "서론"), ("Domain Closure", "논의 영역 폐쇄"),
                   ("Linear Induction", "선형 귀납법"), ("Tree Induction", "트리 귀납법"),
                   ("Structural Induction", "구조적 귀납법"),
                   ("Multidimensional Induction", "다차원 귀납법"),
                   ("Embedded Induction", "내포 귀납법"), RECAP, EXER]),

    dict(src="chapter_14.html", slug="chapter-14", num=14, label="14장",
         en="Resolution", ko="분해 원리",
         blurb="단일화를 갖춘 분해와 탐색 공간을 줄이는 여러 전략.",
         sections=[("Introduction", "서론"), ("Clausal Form", "절 형식"),
                   ("Unification", "단일화"), ("Resolution Principle", "분해 원리"),
                   ("Resolution Reasoning", "분해 추론"), ("Unsatisfiability", "충족 불가능성"),
                   ("Logical Entailment", "논리적 함의"), ("Answer Extraction", "답 추출"),
                   ("Strategies", "전략"),
                   ("Pure Literal Elimination", "순수 리터럴 제거"),
                   ("Tautology Elimination", "항진식 제거"),
                   ("Subsumption Elimination", "포섭 제거"),
                   ("Unit Resolution", "단위 분해"), ("Input Resolution", "입력 분해"),
                   ("Linear Resolution", "선형 분해"),
                   ("Set of Support Resolution", "지지 집합 분해"),
                   RECAP, EXER]),

    dict(src="chapter_15.html", slug="chapter-15", num=15, label="15장",
         en="Equality", ko="동일성",
         blurb="동일성 술어를 논리에 더하고, 대입 규칙으로 증명에 활용합니다.",
         sections=[("Introduction", "서론"), ("Properties of Equality", "동일성의 성질"),
                   ("Substitution", "대입"), ("Fitch With Equality", "동일성을 포함한 피치"),
                   ("Example - Group Theory", "예시 — 군론"), RECAP, EXER]),

    dict(src="chapter_16.html", slug="chapter-16", num=16, label="16장",
         en="First-Order Logic", ko="1차 논리",
         blurb="개념화와 해석을 통해 표준적인 1차 논리의 의미론에 도달합니다.",
         sections=[("Introduction", "서론"), ("Conceptualization", "개념화"),
                   ("Semantics", "의미론"), ("Blocks World", "블록 월드"),
                   ("Arithmetic", "산술"), ("Properties", "성질"),
                   ("Logical Entailment", "논리적 함의")]),

    dict(src="chapter_17.html", slug="chapter-17", num=17, label="17장",
         en="Conclusion", ko="결론",
         blurb="배운 내용을 정리하고, 여기서 더 나아갈 방향을 제시합니다.",
         sections=[("Introduction", "서론"), ("Review", "복습"), ("Extensions", "확장")]),

    dict(src="references.html", slug="references", num=None, label="참고 문헌",
         en="References", ko="참고 문헌",
         blurb="더 깊이 공부하고 싶은 사람을 위한 원서 목록입니다.",
         sections=[]),
]

PARTS = [
    ("시작하기", "Getting Started", ["preface", "chapter-01"]),
    ("명제 논리", "Propositional Logic", ["chapter-02", "chapter-03", "chapter-04",
                                          "chapter-05", "chapter-06"]),
    ("관계 논리", "Relational Logic", ["chapter-07", "chapter-08", "chapter-09", "chapter-10"]),
    ("항 논리", "Term Logic", ["chapter-11", "chapter-12", "chapter-13", "chapter-14"]),
    ("심화와 마무리", "Beyond", ["chapter-15", "chapter-16", "chapter-17", "references"]),
]

BY_SLUG = {c["slug"]: c for c in CHAPTERS}


def read(path):
    with open(path, encoding="utf-8", errors="replace") as fh:
        return fh.read()


def write(path, text):
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


# --------------------------------------------------------------------------
# Shared chrome
# --------------------------------------------------------------------------
def head(title, desc, depth):
    up = "../" if depth else ""
    return """<!DOCTYPE html>
<html lang="ko" data-theme="light">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>{title}</title>
<meta name="description" content="{desc}"/>
<link rel="icon" type="image/png" href="{up}assets/img/alto-icon.png"/>
<link rel="apple-touch-icon" href="{up}assets/img/alto-icon-180.png"/>
<link rel="preconnect" href="https://fonts.googleapis.com"/>
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin/>
<link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css"/>
<link rel="stylesheet" href="{up}assets/css/alto.css"/>
<script>
  /* Apply the stored theme before first paint to avoid a flash. */
  (function () {{
    try {{
      var t = localStorage.getItem('alto-theme') || 'system';
      if (t === 'system') t = matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
      document.documentElement.setAttribute('data-theme', t);
      document.documentElement.classList.add('js');
    }} catch (e) {{}}
  }})();
</script>
</head>
<body class="site-course">""".format(title=html.escape(title), desc=html.escape(desc), up=up)


def nav(active, depth):
    """Alto Logic has no top bar — navigation lives in a floating menu button
    pinned to the corner, so the top edge of every page stays clear."""
    up = "../" if depth else ""
    def cur(name):
        return ' aria-current="page"' if name == active else ""
    return """<a class="skip-link" href="#main">본문으로 건너뛰기</a>
<button class="menu-btn" type="button" data-menu-toggle aria-controls="site-menu" aria-expanded="false" aria-label="메뉴 열기">
  <svg class="i-open" viewBox="0 0 24 24"><path d="M4 7h16M4 12h16M4 17h16"/></svg>
  <svg class="i-close" viewBox="0 0 24 24"><path d="M6 6l12 12M18 6L6 18"/></svg>
</button>
<div class="menu-scrim" data-menu-scrim hidden></div>
<nav class="menu-panel" id="site-menu" aria-label="강좌 메뉴" hidden>
  <a class="menu-panel__brand" href="{up}curriculum.html">
    <img src="{up}assets/img/alto-logo.png" alt="Alto"/>
    <span class="is-course">Logic</span>
  </a>
  <a class="menu-panel__link" href="{up}curriculum.html"{c}>커리큘럼</a>
  <a class="menu-panel__link" href="{up}chapters/preface.html"{r}>학습하기</a>
  <a class="menu-panel__link" href="{up}prove.html"{v}>증명 연습</a>
  <a class="menu-panel__link" href="{up}about.html"{a}>강좌 소개</a>
  <a class="menu-panel__link" href="{up}settings.html">프로필 &amp; 설정</a>
  <div class="menu-panel__foot">
    <a class="menu-cross" href="{up}index.html">
      <svg viewBox="0 0 24 24"><path d="M19 12H5M11 18l-6-6 6-6"/></svg>
      AltoMind
    </a>
  </div>
</nav>""".format(up=up, c=cur("curriculum"), r=cur("read"), v=cur("prove"), a=cur("about"))


def footer(depth):
    """Course-scoped footer: everything here stays inside Alto Logic, with a
    single deliberate way back out to the group site."""
    up = "../" if depth else ""
    return """<footer class="footer">
  <div class="shell">
    <div class="footer__grid">
      <div>
        <img class="footer__mark" src="{up}assets/img/alto-logo.png" alt="Alto Logic"/>
        <p>스탠퍼드 <i>Introduction to Logic</i>을 바탕으로 한 한국어 논리학 강좌입니다.</p>
      </div>
      <div>
        <h4>강좌</h4>
        <ul>
          <li><a href="{up}curriculum.html">커리큘럼</a></li>
          <li><a href="{up}chapters/preface.html">서문부터 읽기</a></li>
          <li><a href="{up}about.html">강좌 소개 · 출처</a></li>
        </ul>
      </div>
      <div>
        <h4>원문</h4>
        <ul>
          <li><a href="http://intrologic.stanford.edu/" target="_blank" rel="noopener">Stanford Intro to Logic</a></li>
          <li><a href="http://logic.stanford.edu/logica" target="_blank" rel="noopener">Logica 증명 도구</a></li>
        </ul>
      </div>
    </div>
    <div class="footer__base">
      <span>Alto Logic — <a href="{up}index.html">AltoMind</a>가 만듭니다</span>
      <span>강좌 원문 · Michael Genesereth, Eric Kao — Stanford University</span>
    </div>
  </div>
</footer>""".format(up=up)


def sidebar(active_slug):
    groups = []
    for ko_name, _en_name, slugs in PARTS:
        rows = []
        for s in slugs:
            c = BY_SLUG[s]
            cur = ' aria-current="page"' if s == active_slug else ""
            num = '<span class="toc-ch__n">%s</span>' % (("%02d" % c["num"]) if c["num"] else "—")
            rows.append('        <a class="toc-ch" href="%s.html"%s>%s%s</a>' %
                        (s, cur, num, html.escape(c["ko"])))
        groups.append('      <div class="rail__group">\n'
                      '        <div class="rail__title">%s</div>\n%s\n      </div>'
                      % (html.escape(ko_name), "\n".join(rows)))
    return "\n".join(groups)


# --------------------------------------------------------------------------
# Chapter page
# --------------------------------------------------------------------------
def ko_scaffold(chapter):
    """A ready-to-uncomment Korean skeleton with the section headings in place."""
    if not chapter["sections"]:
        return "  <p>여기에 한국어 본문을 작성하세요.</p>"
    lines, used = [], {}
    for i, (en_t, ko_t) in enumerate(chapter["sections"], start=1):
        base = re.sub(r"[^a-z0-9]+", "-", en_t.lower()).strip("-")
        numbered = chapter["num"] and en_t not in (RECAP[0], EXER[0])
        sec_no = "%d.%d" % (chapter["num"], i) if numbered else ""
        hid = "ko-" + base
        used[hid] = used.get(hid, 0) + 1
        if used[hid] > 1:
            hid = "%s-%d" % (hid, used[hid])
        num_html = '<span class="sec-n">%s</span>' % sec_no if sec_no else ""
        lines.append('  <h2 id="%s" data-toc="%s">%s%s</h2>' %
                     (hid, html.escape(ko_t), num_html, html.escape(ko_t)))
        lines.append("  <p>…</p>")
    return "\n".join(lines)


PLACEHOLDER = """  <div class="pending">
    <div class="pending__icon">
      <svg viewBox="0 0 24 24"><path d="M12 7v5l3 2"/><circle cx="12" cy="12" r="9"/></svg>
    </div>
    <h2>한국어 번역을 준비하고 있습니다</h2>
    <p>이 장의 한국어 본문은 아직 작성 중입니다. 그동안 스탠퍼드 원문을 이 페이지에서 바로 보실 수 있습니다.</p>
    <button class="btn btn--grad" type="button" data-goto-en>
      원문 보기
      <svg viewBox="0 0 24 24"><path d="M5 12h14M13 6l6 6-6 6"/></svg>
    </button>
  </div>"""


def embed_pane(chapter):
    """The 원문 pane: a framed view of the live Stanford page, plus a link
    fallback that alto.js swaps in whenever framing is not possible."""
    url = html.escape(SOURCE_BASE + "/chapters/" + chapter["src"], quote=True)
    return """    <div class="embed" data-embed-src="{url}">
      <div class="embed__bar">
        <span class="embed__dots" aria-hidden="true"><i></i><i></i><i></i></span>
        <span class="embed__host">intrologic.stanford.edu</span>
        <a class="embed__open" href="{url}" target="_blank" rel="noopener">
          새 탭에서 열기
          <svg viewBox="0 0 24 24"><path d="M14 4h6v6M20 4l-8.5 8.5M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/></svg>
        </a>
      </div>
      <div class="embed__stage">
        <p class="embed__status">스탠퍼드 원문을 불러오는 중…</p>
      </div>
    </div>

    <div class="embed-fallback" hidden>
      <div class="pending__icon">
        <svg viewBox="0 0 24 24"><path d="M14 4h6v6M20 4l-8.5 8.5M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/></svg>
      </div>
      <h2>원문은 스탠퍼드 사이트에서 열립니다</h2>
      <p class="embed-fallback__why">이 페이지 안에 원문을 직접 표시할 수 없어 새 탭 링크로 대신합니다.</p>
      <a class="btn btn--grad" href="{url}" target="_blank" rel="noopener">
        원문 열기 — {label} {en}
        <svg viewBox="0 0 24 24"><path d="M14 4h6v6M20 4l-8.5 8.5M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/></svg>
      </a>
    </div>

    <noscript>
      <div class="embed-fallback" style="display:block">
        <h2>원문 보기</h2>
        <p class="embed-fallback__why"><a href="{url}" target="_blank" rel="noopener">{url}</a></p>
      </div>
    </noscript>""".format(url=url, label=html.escape(chapter["label"]),
                          en=html.escape(chapter["en"]))


def chapter_page(chapter, prev_c, next_c, ko_block, translated):
    slug = chapter["slug"]
    # Preface and References use their own name as the label, so don't repeat it.
    named = chapter["label"] != chapter["ko"]
    title = ("%s · %s - %s" % (chapter["label"], chapter["ko"], COURSE) if named
             else "%s - %s" % (chapter["ko"], COURSE))

    if ko_block is None:
        ko_block = ('%s\n\n  <!-- ▼ 번역 시작 안내\n'
                    '       1) 아래 뼈대를 이 주석 밖으로 옮기고 본문을 채우세요.\n'
                    '       2) 다 끝나면 위 <div id="pane-ko"> 의 data-empty 속성을 지우세요.\n'
                    '          그래야 이 장이 "번역 완료"로 표시되고 한국어가 기본으로 열립니다.\n'
                    '       3) 이 KO 영역은 tools/build.py 를 다시 실행해도 절대 덮어쓰지 않습니다.\n\n'
                    '%s\n  -->' % (PLACEHOLDER, ko_scaffold(chapter)))
    ko_attrs = "" if translated else " data-empty"

    nav_prev = ('<a class="navcard navcard--prev" href="%s.html"><span>이전</span>'
                '<strong>%s · %s</strong></a>' % (prev_c["slug"], prev_c["label"],
                                                  html.escape(prev_c["ko"]))
                ) if prev_c else '<div class="navcard navcard--empty"></div>'
    nav_next = ('<a class="navcard navcard--next" href="%s.html"><span>다음</span>'
                '<strong>%s · %s</strong></a>' % (next_c["slug"], next_c["label"],
                                                  html.escape(next_c["ko"]))
                ) if next_c else '<div class="navcard navcard--empty"></div>'

    return """{head}
<div class="progress" aria-hidden="true"></div>
{nav}

<main class="reader" id="main" data-lang="ko">

  <aside class="rail rail--left">
    <button class="rail__toggle" type="button" aria-expanded="false">
      <span>목차 · {label} {ko}</span>
      <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M6 9l6 6 6-6"/></svg>
    </button>
    <div class="rail__body">
{sidebar}
    </div>
  </aside>

  <article class="doc" data-lang="ko">
    <header class="doc__head">
      <div class="doc__kicker">
        <a class="doc__course" href="../curriculum.html">{course}</a>
        {kicker}
      </div>
      <h1>{ko}</h1>
      <div class="doc__en-title">{en}</div>
      <div class="langbar">
        <div class="seg" role="tablist" aria-label="보기 방식">
          <button type="button" role="tab" data-lang="ko" aria-selected="true">한국어</button>
          <button type="button" role="tab" data-lang="en" aria-selected="false">원문 보기</button>
        </div>
      </div>
    </header>

    <!-- ====================================================================
         KOREAN PANE — 이 영역만 편집하세요.
         KO:START ~ KO:END 사이의 내용은 build.py 재실행 시에도 보존됩니다.
         ==================================================================== -->
    <div class="prose lang-pane" id="pane-ko"{ko_attrs}>
<!-- KO:START -->
{ko_block}
<!-- KO:END -->
    </div>

    <!-- ====================================================================
         원문 PANE — 스탠퍼드 사이트를 그대로 불러옵니다. 자동 생성 영역입니다.
         ==================================================================== -->
    <div class="lang-pane" id="pane-en" hidden>
{embed}
    </div>

    <nav class="doc__nav" aria-label="장 이동">
      {nav_prev}
      {nav_next}
    </nav>
  </article>

  <aside class="rail rail--right">
    <div class="rail__title">이 장의 목차</div>
    <nav class="mini-toc" aria-label="섹션 목차"></nav>
  </aside>

</main>

{footer}
<script src="../assets/js/alto.js"></script>
</body>
</html>
""".format(head=head(title, chapter["blurb"], 1),
           nav=nav("read", 1),
           label=html.escape(chapter["label"]),
           kicker=('<span class="eyebrow">%s</span>' % html.escape(chapter["label"])
                   if named else ""),
           ko=html.escape(chapter["ko"]),
           en=html.escape(chapter["en"]),
           course=COURSE,
           sidebar=sidebar(slug),
           ko_attrs=ko_attrs,
           ko_block=ko_block,
           embed=embed_pane(chapter),
           nav_prev=nav_prev,
           nav_next=nav_next,
           footer=footer(1))


# --------------------------------------------------------------------------
# Curriculum page
# --------------------------------------------------------------------------
def curriculum_page(status):
    blocks = []
    for ko_name, en_name, slugs in PARTS:
        rows = []
        for s in slugs:
            c = BY_SLUG[s]
            num = ("%02d" % c["num"]) if c["num"] else "—"
            tag = ('<span class="tag tag--ko">한국어</span>' if status.get(s)
                   else '<span class="tag">번역 준비 중</span>')
            rows.append("""      <a class="ch-row" href="chapters/{slug}.html">
        <span class="ch-row__n">{num}</span>
        <span>
          <span class="ch-row__t">{ko}</span>
          <span class="ch-row__sub">{en}</span>
        </span>
        <span class="ch-row__meta">
          {tag}
          <span class="ch-row__arrow"><svg viewBox="0 0 24 24" fill="none"><path d="M5 12h14M13 6l6 6-6 6"/></svg></span>
        </span>
      </a>""".format(slug=s, num=num, ko=html.escape(c["ko"]),
                     en=html.escape(c["en"]), tag=tag))
        blocks.append("""  <section class="part reveal">
    <h2 class="part__label">{ko} <span class="part__en">· {en}</span></h2>
    <div class="ch-list">
{rows}
    </div>
  </section>""".format(ko=html.escape(ko_name), en=html.escape(en_name), rows="\n".join(rows)))

    return """{head}
{nav}
<main id="main">
  <section class="section" style="padding-bottom:0">
    <div class="shell">
      <div class="section__head reveal">
        <h1>커리큘럼</h1>
      </div>
    </div>
  </section>

  <section class="section" style="padding-top:56px">
    <div class="shell">
      <a class="linkrow reveal" href="prove.html" style="border-top:1px solid var(--line);margin-bottom:34px">
        <span>
          <strong>증명 연습 — 피치 증명 도구</strong>
          <span>규칙을 직접 적용해 증명을 쌓고, 틀린 단계는 이유와 함께 즉시 거절됩니다</span>
        </span>
        <span class="ch-row__arrow"><svg viewBox="0 0 24 24" fill="none"><path d="M5 12h14M13 6l6 6-6 6"/></svg></span>
      </a>
{blocks}
    </div>
  </section>
</main>
{footer}
<script src="assets/js/alto.js"></script>
</body>
</html>
""".format(head=head("커리큘럼 - Alto Logic",
                     "AltoMind가 만드는 한국어 논리학 강좌 Alto Logic의 전체 커리큘럼.", 0),
           nav=nav("curriculum", 0), blocks="\n\n".join(blocks), footer=footer(0))


# --------------------------------------------------------------------------
def main():
    os.makedirs(OUT, exist_ok=True)
    status = {}

    for i, c in enumerate(CHAPTERS):
        out_path = os.path.join(OUT, c["slug"] + ".html")
        ko_block, translated = None, False

        if os.path.exists(out_path):
            old = read(out_path)
            m = re.search(r"<!-- KO:START -->\n?(.*?)\n?<!-- KO:END -->", old, re.S)
            if m:
                ko_block = m.group(1)
            pane = re.search(r'<div class="prose lang-pane" id="pane-ko"([^>]*)>', old)
            translated = bool(pane) and "data-empty" not in pane.group(1)

        prev_c = CHAPTERS[i - 1] if i > 0 else None
        next_c = CHAPTERS[i + 1] if i < len(CHAPTERS) - 1 else None

        write(out_path, chapter_page(c, prev_c, next_c, ko_block, translated))
        status[c["slug"]] = translated
        print("  %-14s  KO %s" % (c["slug"], "완료" if translated else "준비 중"))

    write(os.path.join(ROOT, "curriculum.html"), curriculum_page(status))
    print("\n%d개 장 생성 · 한국어 완료 %d개 · curriculum.html 갱신"
          % (len(CHAPTERS), sum(1 for v in status.values() if v)))


if __name__ == "__main__":
    main()
