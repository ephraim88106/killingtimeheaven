#!/usr/bin/env python3
"""킬링타임천국 — 쿠팡 파트너스 카드 · 허브 복귀 링크 멱등 주입 스크립트.

마커
  <!-- COUPANG-CARD:BEGIN ... --> ... <!-- COUPANG-CARD:END -->
  <!-- KTH-HOME:BEGIN ... --> ... <!-- KTH-HOME:END -->

사용
  python3 site_inject.py            # 주입(재실행하면 바뀐 파일 0개)
  python3 site_inject.py --check    # 미적용/불일치가 있으면 종료코드 1
  python3 site_inject.py --dry-run  # 쓰기 없이 바뀔 파일만 출력
  python3 site_inject.py --verbose  # 변경 없는 파일도 출력

규칙
  - 마커 사이만 교체한다. 손으로 고친 다른 부분은 유지.
  - 배정표에 없는 페이지는 건드리지 않는다.
  - 상품 정의는 coupang-products.json 하나. 가격 필드는 두지 않는다.
  - 공정위 문구: 홈은 기존 .ad-disclaimer 1줄을 공유, 게임·블로그는 카드마다 1줄.
"""
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PRODUCTS_FILE = ROOT / "coupang-products.json"

# ── 배정표 ────────────────────────────────────────────────────────────────
HOME_PICKS = ["earbuds", "battery", "stand", "snack"]

BLOG_PICKS = {                 # blog.html 글 순서 → 상품
    0: "pad",                  # 용사의 모험: 초보자를 위한 생존 가이드
    1: "earbuds",              # SSS급 도전하기: 고득점을 위한 팁 3가지
    2: "battery",              # 웹게임의 미래: HTML5와 WebAssembly
}

ASSIGN = {                     # 오버레이형 게임 23곳 → 상품
    "game.html": "pad",
    "game2.html": "pad",
    "game4.html": "wrist",
    "game3.html": "wrist",
    "game - mobi.html": "earbuds",
    "game2 - mobi.html": "earbuds",
    "game3-mobi.html": "battery",
    "game4-mobi.html": "battery",
    "beat-catch.html": "earbuds",
    "chosung-sniper.html": "earbuds",
    "typing-racer.html": "earbuds",
    "word-chain.html": "earbuds",
    "game-2048.html": "sudoku-book",
    "memory-master.html": "sudoku-book",
    "hanbot-escape.html": "sudoku-book",
    "number-baseball.html": "sudoku-book",
    "whack-mole.html": "snack",
    "dodge-game.html": "snack",
    "wave-runner.html": "battery",
    "tower-stack.html": "stand",
    "city-builder.html": "cupnoodle",
    "roulette.html": "cupnoodle",
    "destiny-card.html": "cupnoodle",
}

# 허브(index.html#games) 복귀 링크 — 지금 사이트 링크가 없는 게임 페이지
HOME_LINK_TL = [p for p in ASSIGN if p not in ("game.html", "game2.html")]
HOME_LINK_BL = ["game.html", "game2.html"]          # 좌상단에 HP 패널이 있어 좌하단
HOME_LINK_INLINE = [                                 # style.css 미사용 단일 파일형
    "block-breaker.html", "bubble-shooter.html", "gomoku.html", "minesweeper.html",
    "pacman.html", "sliding-puzzle.html", "snake-game.html", "solitaire.html",
    "space-shooter.html", "sudoku.html",
]

DISCLOSURE = "이 포스팅은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다."
HOME_LABEL = "🏠 홈으로"

CARD_OPEN = "<!-- COUPANG-CARD:BEGIN"
CARD_END = "<!-- COUPANG-CARD:END -->"
HOME_OPEN = "<!-- KTH-HOME:BEGIN"
HOME_END = "<!-- KTH-HOME:END -->"

BLOCK_RE = re.compile(r"[ \t]*<!-- COUPANG-CARD:BEGIN.*?<!-- COUPANG-CARD:END -->[ \t]*\n?", re.S)
HOME_RE = re.compile(r"[ \t]*<!-- KTH-HOME:BEGIN.*?<!-- KTH-HOME:END -->[ \t]*\n?", re.S)

GW_ANCHOR = '  <div class="game-wrapper">\n'
AD_ANCHOR = '      <div class="ad-disclaimer">'


def load_products():
    data = json.loads(PRODUCTS_FILE.read_text(encoding="utf-8"))
    return {p["key"]: p for p in data["products"]}


def esc(text):
    return html.escape(text, quote=True)


# ── 마크업 ────────────────────────────────────────────────────────────────
def home_card(p):
    return (
        f'<a class="pick" href="{esc(p["links"]["home"])}" target="_blank" rel="nofollow sponsored noopener">\n'
        f'  <img src="{esc(p["image"])}" alt="" loading="lazy" width="52" height="52">\n'
        f'  <span class="pick-body">\n'
        f'    <b>{esc(p["cardTitle"])}</b>\n'
        f'    <small>{esc(p["shortName"])} · 로켓배송</small>\n'
        f'    <em>쿠팡에서 보기 →</em>\n'
        f'  </span>\n'
        f'</a>'
    )


def home_block(products):
    cards = "\n".join(indent(home_card(products[k]), 4) for k in HOME_PICKS)
    return (
        "<!-- COUPANG-CARD:BEGIN key=home-picks scope=home -->\n"
        '<section class="picks" aria-label="쉬는 시간 추천템">\n'
        '  <div class="picks-head">\n'
        "    <h3>🎮 쉬는 시간 추천템</h3>\n"
        "    <span>게임 한 판 사이, 손이 가는 것들</span>\n"
        "  </div>\n"
        '  <div class="picks-grid">\n'
        f"{cards}\n"
        "  </div>\n"
        "</section>\n"
        "<!-- COUPANG-CARD:END -->\n"
    )


def game_block(p):
    return (
        f'<!-- COUPANG-CARD:BEGIN key={p["key"]} scope=game -->\n'
        f'<a class="pick-line" href="{esc(p["links"]["game"])}" target="_blank" rel="nofollow sponsored noopener">\n'
        f'  <img src="{esc(p["image"])}" alt="" loading="lazy" width="40" height="40">\n'
        f'  <span class="pick-line-body">\n'
        f'    <b>쉬는 시간엔 이것도 — {esc(p["shortName"])}</b>\n'
        f'    <small>{esc(p["gameLine"])} · 쿠팡에서 보기 →</small>\n'
        f'  </span>\n'
        f'</a>\n'
        f'<p class="pick-note">{esc(DISCLOSURE)}</p>\n'
        f'<!-- COUPANG-CARD:END -->\n'
    )


def blog_block(p):
    return (
        f'<!-- COUPANG-CARD:BEGIN key={p["key"]} scope=blog -->\n'
        f'<a class="pick pick-wide" href="{esc(p["links"]["blog"])}" target="_blank" rel="nofollow sponsored noopener">\n'
        f'  <img src="{esc(p["image"])}" alt="" loading="lazy" width="56" height="56">\n'
        f'  <span class="pick-body">\n'
        f'    <b>{esc(p["shortName"])}</b>\n'
        f'    <small>{esc(p["shortSpec"])} · 로켓배송</small>\n'
        f'    <span class="pick-reason">{esc(p["reason"])}</span>\n'
        f'    <em>쿠팡에서 보기 →</em>\n'
        f'  </span>\n'
        f'</a>\n'
        f'<p class="pick-note">{esc(DISCLOSURE)}</p>\n'
        f'<!-- COUPANG-CARD:END -->\n'
    )


def home_link_block(variant):
    cls = "kth-home kth-home--bl" if variant == "bl" else "kth-home"
    return (
        f"<!-- KTH-HOME:BEGIN variant={variant} -->\n"
        f'<a class="{cls}" href="index.html#games" aria-label="다른 게임 보러가기">{HOME_LABEL}</a>\n'
        f"<!-- KTH-HOME:END -->\n"
    )


def home_link_block_inline():
    style = (
        "position:fixed;top:8px;left:8px;z-index:900;padding:7px 11px;"
        "font:700 12px/1 'Noto Sans KR',sans-serif;color:#e6e2ff;"
        "background:rgba(12,12,26,.78);border:1px solid rgba(168,85,247,.45);"
        "border-radius:999px;text-decoration:none;box-shadow:0 4px 14px rgba(0,0,0,.4)"
    )
    return (
        "<!-- KTH-HOME:BEGIN variant=inline -->\n"
        f'<a href="index.html#games" style="{style}" aria-label="다른 게임 보러가기">{HOME_LABEL}</a>\n'
        "<!-- KTH-HOME:END -->\n"
    )


# ── 조작 ──────────────────────────────────────────────────────────────────
def strip_cards(text):
    return BLOCK_RE.sub("", text)


def strip_home_links(text):
    return HOME_RE.sub("", text)


def insert_before(text, anchor, block, what, count=1):
    n = text.count(anchor)
    if n != count:
        raise RuntimeError(f"{what}: 앵커 {n}개(기대 {count}) — {anchor[:50]!r}")
    return text.replace(anchor, block + anchor, count)


def game_desc_close_index(text, what):
    m = re.search(r"<!--\s*Game Description\s*-->", text)
    if not m:
        raise RuntimeError(f"{what}: 'Game Description' 마커 없음")
    start = text.find("<section", m.end())
    if start == -1:
        raise RuntimeError(f"{what}: game-description <section> 없음")
    depth = 0
    for tag in re.finditer(r"</?section\b", text[start:]):
        if tag.group(0).startswith("</"):
            depth -= 1
            if depth == 0:
                return start + tag.start()
        else:
            depth += 1
    raise RuntimeError(f"{what}: </section> 짝을 찾지 못함")


def indent(block, n):
    pad = " " * n
    return "".join(pad + line if line.strip() else line for line in block.splitlines(True))


def add_game_card(text, block, what):
    t = strip_cards(text)
    idx = game_desc_close_index(t, what)
    line_start = t.rfind("\n", 0, idx) + 1
    return t[:line_start] + indent(block, 2) + t[line_start:]


def add_home_card(text, block):
    t = strip_cards(text)
    return insert_before(t, AD_ANCHOR, indent(block, 6), "index.html")


def add_blog_cards(text, products):
    t = strip_cards(text)
    closes = [m.start() for m in re.finditer(r"</article>", t)]
    if len(closes) != 3:
        raise RuntimeError(f"blog.html: article {len(closes)}개(기대 3)")
    for i in sorted(BLOG_PICKS, reverse=True):
        idx = closes[i]
        line_start = t.rfind("\n", 0, idx) + 1
        t = t[:line_start] + indent(blog_block(products[BLOG_PICKS[i]]), 8) + t[line_start:]
    return t


def add_home_link(text, variant):
    t = strip_home_links(text)
    if variant == "inline":
        m = re.search(r"<body[^>]*>\n?", t)
        if not m:
            raise RuntimeError("<body> 없음")
        return t[:m.end()] + home_link_block_inline() + t[m.end():]
    n = t.count(GW_ANCHOR)
    if n != 1:
        raise RuntimeError(f"게임 wrapper 앵커 {n}개(기대 1)")
    return t.replace(GW_ANCHOR, GW_ANCHOR + indent(home_link_block(variant), 4), 1)


# ── 실행 ──────────────────────────────────────────────────────────────────
def process(dry_run=False, verbose=False):
    products = load_products()
    changed, problems = [], []

    def run(name, fn):
        path = ROOT / name
        if not path.exists():
            problems.append(f"{name}: 파일 없음")
            return
        before = path.read_text(encoding="utf-8")
        try:
            after = fn(before)
        except RuntimeError as e:
            problems.append(f"{name}: {e}")
            return
        if after != before:
            if name not in changed:
                changed.append(name)
            if not dry_run:
                path.write_text(after, encoding="utf-8")
        elif verbose:
            print(f"  = {name}")

    run("index.html", lambda t: add_home_card(t, home_block(products)))
    run("blog.html", lambda t: add_blog_cards(t, products))
    for name, key in ASSIGN.items():
        run(name, lambda t, k=key, n=name: add_game_card(t, game_block(products[k]), n))
    for name in HOME_LINK_TL:
        run(name, lambda t: add_home_link(t, "tl"))
    for name in HOME_LINK_BL:
        run(name, lambda t: add_home_link(t, "bl"))
    for name in HOME_LINK_INLINE:
        run(name, lambda t: add_home_link(t, "inline"))

    print(f"{'[dry-run] ' if dry_run else ''}바뀐 파일 {len(changed)}개")
    for c in changed:
        print(("  [dry] " if dry_run else "  ~ ") + c)
    for pr in problems:
        print("  ! " + pr)
    return 0 if not problems else 1


# ── 검증 ──────────────────────────────────────────────────────────────────
def check():
    fails = []
    for name in ["index.html", "blog.html"] + list(ASSIGN):
        text = (ROOT / name).read_text(encoding="utf-8")
        opens = text.count(CARD_OPEN)
        if name == "index.html":
            if opens != 1:
                fails.append(f"index.html: 카드 블록 {opens}개(기대 1)")
            if text.count('class="pick"') != len(HOME_PICKS):
                fails.append(f"index.html: 홈 카드 {text.count('class=\"pick\"')}장(기대 {len(HOME_PICKS)})")
            if "subid=killingtime-home-" not in text:
                fails.append("index.html: home subid 없음")
        elif name == "blog.html":
            if opens != 3:
                fails.append(f"blog.html: 카드 블록 {opens}개(기대 3)")
        else:
            if opens != 1:
                fails.append(f"{name}: 카드 블록 {opens}개(기대 1)")
            if f"subid=killingtime-game-{ASSIGN[name]}" not in text:
                fails.append(f"{name}: game subid({ASSIGN[name]}) 없음")
            if DISCLOSURE[:12] not in text:
                fails.append(f"{name}: 공정위 문구 없음")
        if 'rel="nofollow sponsored noopener"' not in text:
            fails.append(f"{name}: rel 속성 없음")
    for name in HOME_LINK_TL + HOME_LINK_BL + HOME_LINK_INLINE:
        text = (ROOT / name).read_text(encoding="utf-8")
        if HOME_OPEN not in text or 'href="index.html#games"' not in text:
            fails.append(f"{name}: 허브 링크 없음")
    for p in sorted(ROOT.glob("*.html")):
        if p.name in {"index.html", "about.html", "blog.html", "contact.html",
                      "privacy.html", "terms.html"}:
            continue
        t = p.read_text(encoding="utf-8")
        if "index.html" not in t:
            fails.append(f"{p.name}: 사이트 허브 링크 없음")
    if fails:
        print("[FAIL]")
        for f in fails:
            print("  - " + f)
        return 1
    n_cards = 2 + len(ASSIGN)
    n_links = len(HOME_LINK_TL) + len(HOME_LINK_BL) + len(HOME_LINK_INLINE)
    print(f"[PASS] 쿠팡 카드 {n_cards}곳 · 허브 링크 {n_links}곳 · 게임 페이지 허브 링크 누락 0")
    return 0


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--check" in args:
        sys.exit(check())
    sys.exit(process(dry_run="--dry-run" in args, verbose="--verbose" in args))
