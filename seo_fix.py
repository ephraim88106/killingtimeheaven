#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
seo_fix.py — 킬링타임천국 SEO 정비 (재실행 안전 · 멱등)

왜 만들었나 (2026-12-03)
------------------------
감사에서 이 사이트에 **robots.txt·sitemap.xml 이 없고**(요청하면 HTML 을 200 으로 반환)
`<link rel="canonical">` 태그도 없다는 지적이 나왔다. GSC 에도 등록돼 있지 않다.
싸이트맵이 없으면 구글이 페이지를 알 방법이 홈 링크 하나뿐이다.

하는 일
  1) 모든 *.html 의 <head> 에 canonical · robots · description · og · twitter 주입
     (기존 description 이 있으면 존중) — <!-- SEO:BEGIN --> ~ <!-- SEO:END --> 로 감싼다
  2) sitemap.xml 을 실제 파일 목록으로 재생성
  3) robots.txt 재생성 (네이버 Yeti · 다음 Daumoa 명시 허용 + Sitemap)
  4) 운영자(사업자) 정보 푸터를 </body> 직전에 주입 (광고 정책·E-E-A-T)

주의
  - Cloudflare Pages 가 .html 확장자를 자동 제거하므로 URL 은 **확장자 없는 절대경로**.
  - 주입 블록은 마커로 감싸므로 몇 번을 돌려도 결과가 같다(멱등).

사용:  python3 seo_fix.py
"""

import os, re, glob, json, html, datetime, unicodedata
from urllib.parse import quote

SITE      = "https://killingtimeheaven.pages.dev"
SITE_NAME = "킬링타임천국"
SITE_DESC = "설치 없이 브라우저에서 바로 즐기는 무료 웹게임 모음 — 퍼즐·아케이드·보드게임 33종"

# 2026-12-03: 운영자(사업자) 표기 — ephseed.com·expectant.ephseed.com 에 이미 공개된 값만 쓴다.
BIZ = {
    "name": "에브라임 시드(Ephraim Seed)",
    "ceo": "김남호",
    "reg": "359-05-03748",
    "addr": "인천광역시 연수구 아카데미로 446",
    "tel": "010-5944-0714",
    "mail": "ephraimseed88@gmail.com",
}

ROOT  = os.path.dirname(os.path.abspath(__file__))
TODAY = datetime.date.today().isoformat()
BEGIN, END = "<!-- SEO:BEGIN -->", "<!-- SEO:END -->"
FOOT_BEGIN, FOOT_END = "<!-- BIZINFO:BEGIN -->", "<!-- BIZINFO:END -->"

SKIP_FILES = set()          # 사이트맵·메타 주입에서 뺄 파일 (지금은 없음)


def pages():
    return sorted(os.path.basename(p) for p in glob.glob(os.path.join(ROOT, "*.html"))
                  if os.path.basename(p) not in SKIP_FILES)


def clean_url(fname):
    if fname == "index.html":
        return SITE + "/"
    return SITE + "/" + quote(fname[:-len(".html")], safe="-_./~")


def esc(s):
    return html.escape(s or "", quote=True)


def strip_tags(s):
    s = re.sub(r"<script.*?</script>", " ", s, flags=re.S | re.I)
    s = re.sub(r"<style.*?</style>", " ", s, flags=re.S | re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", html.unescape(s)).strip()


def head_of(src):
    m = re.search(r"<head[^>]*>(.*?)</head>", src, flags=re.S | re.I)
    return m.group(1) if m else ""


def get_title(src):
    m = re.search(r"<title[^>]*>(.*?)</title>", src, flags=re.S | re.I)
    return strip_tags(m.group(1)) if m else SITE_NAME


def get_description(src, title):
    h = head_of(src)
    m = re.search(r'<meta\s+name=["\']description["\']\s+content=["\'](.*?)["\']', h, flags=re.S | re.I)
    if m and m.group(1).strip():
        return strip_tags(m.group(1))[:200]
    name = re.split(r"\s*[-|｜]\s*", title)[0].strip()
    if name == SITE_NAME:
        return SITE_DESC
    return ("%s — %s. 설치 없이 브라우저에서 바로 플레이하세요." % (name, SITE_NAME))[:160]


def lastmod_of(fname):
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", fname)
    return m.group(0) if m else TODAY


def build_block(fname, src):
    title = get_title(src)
    desc = get_description(src, title)
    url = clean_url(fname)
    h = head_of(src)
    parts = [BEGIN]

    if not re.search(r'<meta\s+name=["\']description["\']', h, flags=re.I):
        parts.append('<meta name="description" content="%s">' % esc(desc))

    parts += [
        '<link rel="canonical" href="%s">' % url,
        '<meta name="robots" content="index, follow, max-image-preview:large, max-snippet:-1">',
        '<meta property="og:type" content="website">',
        '<meta property="og:site_name" content="%s">' % esc(SITE_NAME),
        '<meta property="og:title" content="%s">' % esc(title),
        '<meta property="og:description" content="%s">' % esc(desc),
        '<meta property="og:url" content="%s">' % url,
        '<meta property="og:locale" content="ko_KR">',
        '<meta name="twitter:card" content="summary">',
        '<meta name="twitter:title" content="%s">' % esc(title),
        '<meta name="twitter:description" content="%s">' % esc(desc),
    ]

    if "application/ld+json" not in h:
        org = {"@type": "Organization", "@id": SITE + "/#organization",
               "name": SITE_NAME, "url": SITE + "/"}
        node = {"@type": "WebPage",
                "@id": url + "#page", "url": url,
                "name": title,
                "description": desc, "inLanguage": "ko-KR",
                "isPartOf": {"@id": SITE + "/#website"}}
        site = {"@type": "WebSite", "@id": SITE + "/#website", "url": SITE + "/",
                "name": SITE_NAME, "description": SITE_DESC, "inLanguage": "ko-KR",
                "publisher": {"@id": SITE + "/#organization"}}
        parts.append('<script type="application/ld+json">%s</script>'
                     % json.dumps({"@context": "https://schema.org", "@graph": [org, site, node]},
                                  ensure_ascii=False))

    parts.append(END)
    return "\n".join(parts)


def bizfooter_block():
    return (
        FOOT_BEGIN + "\n"
        '<div style="text-align:center;padding:16px 12px;font-size:12px;line-height:1.7;'
        'color:#9aa0ab;background:#14161d;border-top:1px solid #2c313c;">\n'
        '  <p style="margin:0;">%s · 대표 %s · 사업자등록번호 %s</p>\n'
        '  <p style="margin:2px 0 0;">%s · 전화 %s · 이메일 %s</p>\n'
        '  <p style="margin:2px 0 0;">© 2026 %s All Rights Reserved</p>\n'
        "</div>\n"
        % (BIZ["name"], BIZ["ceo"], BIZ["reg"], BIZ["addr"], BIZ["tel"], BIZ["mail"], BIZ["name"])
    ) + FOOT_END


def fix_bizfooter(src):
    src = re.sub(r"(?:[ \t]*\n)*[ \t]*" + re.escape(FOOT_BEGIN) + r".*?" + re.escape(FOOT_END) + r"[ \t]*\n*",
                 "", src, flags=re.S)
    m = re.search(r"[ \t]*</body>", src, flags=re.I)
    if not m:
        return src
    head = re.sub(r"\n{2,}$", "\n", src[:m.start()])
    return head + "\n" + bizfooter_block() + "\n" + src[m.start():]


def fix_file(fname):
    path = os.path.join(ROOT, fname)
    with open(path, encoding="utf-8") as f:
        src = f.read()
    if "</head>" not in src.lower():
        return "head없음"

    src = re.sub(r"[ \t]*\n?" + re.escape(BEGIN) + r".*?" + re.escape(END) + r"[ \t]*\n?",
                 "", src, flags=re.S)

    def clean_head(m):
        h = m.group(0)
        h = re.sub(r'[ \t]*<link[^>]+rel=["\']canonical["\'][^>]*>[ \t]*\n?', "", h, flags=re.I)
        h = re.sub(r'[ \t]*<meta[^>]+property=["\']og:[^"\']*["\'][^>]*>[ \t]*\n?', "", h, flags=re.I)
        h = re.sub(r'[ \t]*<meta[^>]+name=["\']twitter:[^"\']*["\'][^>]*>[ \t]*\n?', "", h, flags=re.I)
        h = re.sub(r"\n{3,}", "\n\n", h)
        h = re.sub(r"[ \t\n]*</head>", "\n</head>", h, flags=re.I)
        return h
    src = re.sub(r"<head[^>]*>.*?</head>", clean_head, src, flags=re.S | re.I)

    block = build_block(fname, src)
    src = re.sub(r"[ \t\n]*</head>", "\n" + block + "\n</head>", src, count=1, flags=re.I)

    src = fix_bizfooter(src)

    with open(path, "w", encoding="utf-8") as f:
        f.write(src)
    return "ok"


def write_sitemap(fnames):
    urls = []
    for fname in fnames:
        pr = "1.0" if fname == "index.html" else "0.8"
        urls.append("  <url>\n    <loc>%s</loc>\n    <lastmod>%s</lastmod>\n"
                    "    <changefreq>monthly</changefreq>\n    <priority>%s</priority>\n  </url>"
                    % (clean_url(fname), lastmod_of(fname), pr))
    with open(os.path.join(ROOT, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n'
                '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                + "\n".join(urls) + "\n</urlset>\n")
    return len(urls)


def write_robots():
    with open(os.path.join(ROOT, "robots.txt"), "w", encoding="utf-8") as f:
        f.write("""User-agent: *
Allow: /

# 네이버
User-agent: Yeti
Allow: /

# 다음(카카오)
User-agent: Daum
Allow: /

User-agent: Daumoa
Allow: /

# 구글
User-agent: Googlebot
Allow: /

# 빙
User-agent: Bingbot
Allow: /

Sitemap: %s/sitemap.xml
""" % SITE)


if __name__ == "__main__":
    fnames = pages()
    stats, ok = {}, []
    for fname in fnames:
        r = fix_file(fname)
        stats[r] = stats.get(r, 0) + 1
        if r == "ok":
            ok.append(fname)
    n = write_sitemap(ok)
    write_robots()
    print("메타 주입: %s" % ", ".join("%s %d개" % (k, v) for k, v in stats.items()))
    print("sitemap.xml: %d개 URL (%s)" % (n, SITE))
    print("robots.txt: 갱신 완료")
