"""@drop.the.food 렌더러 v4 (사진 중심 매거진형 · 1회차 1이야기)
slides.json 최상위에 "format": "v4"가 있으면 render.py가 이 파일로 넘겨요.

장(layout) 종류
  cover   : 사진 꽉 채움 + 큰 헤드라인. 사진이 없으면 단색 타이포 표지로 대신해요.
  photo   : cover와 같은 틀, 헤드라인이 조금 작아요.
  facts   : 위 절반 사진 + 아래 사실 3줄(facts: [["3.7조 원","현금 28억 달러"], ...]). 사진이 없으면 글만.
  number  : 단색 배경 + 아주 큰 숫자(num, unit, ncap) + 헤드라인 + 설명(sub)
  summary : 밝은 종이색 배경 + 정리 3줄(points) + 댓글 질문(cta) + 저장 유도(save)
공통 키: kicker, h(<br>, <em> 사용), sub, src, swipe, bg, fg
사진 키: img_url, img_credit("사진 제공: 회사" 또는 "참고 사진 · Unsplash / 작가"), img_referer, img_pos("50% 50%"), img_zoom(1~2)
일러스트 키(사진이 없을 때 cover·photo·facts에 크게 그려요): illus_svg(viewBox 0 0 400 400 도형), illus_bg, illus_label
usage: python3 render_v4.py <회차폴더>/slides.json -> slide_XX.png (1080x1350)
"""
import json, sys, html, base64
from pathlib import Path
from playwright.sync_api import sync_playwright

CSS = """
*{margin:0;padding:0;box-sizing:border-box}
html,body{width:1080px;height:1350px}
body{font-family:'Noto Sans CJK KR',sans-serif;-webkit-font-smoothing:antialiased;word-break:keep-all;position:relative;overflow:hidden;color:var(--fg);background:var(--bg)}
.prog{position:absolute;top:40px;left:56px;right:56px;display:flex;gap:8px;z-index:5}
.prog i{flex:1;height:6px;border-radius:3px;background:var(--fg);opacity:.28}
.prog i.on{opacity:1}
.brand{position:absolute;top:70px;left:56px;font-weight:900;font-size:24px;letter-spacing:.18em;z-index:5}
.no{position:absolute;top:66px;right:56px;font-weight:900;font-size:26px;z-index:5}
.bgimg{position:absolute;inset:0;overflow:hidden}
.bgimg img,.pic img{width:100%;height:100%;object-fit:cover}
.shade{position:absolute;inset:0;background:linear-gradient(180deg,rgba(0,0,0,.45) 0%,rgba(0,0,0,0) 22%,rgba(0,0,0,0) 38%,rgba(10,8,12,.92) 72%,#0A080C 100%)}
.txt{position:absolute;left:56px;right:56px;bottom:120px;z-index:4}
.kick{display:inline-block;background:#FF4D2E;color:#fff;font-weight:900;font-size:28px;padding:8px 18px;border-radius:8px}
.h{font-weight:900;letter-spacing:-.045em;line-height:1.1;margin-top:24px}
.h em{font-style:normal;color:var(--em)}
.cover .h{font-size:112px}
.photo .h{font-size:84px}
.sub{font-size:34px;font-weight:700;line-height:1.45;margin-top:26px;opacity:.9}
.src{position:absolute;left:56px;right:56px;bottom:44px;font-size:19px;z-index:4;display:flex;justify-content:space-between;gap:24px}
.src span:first-child{opacity:.62}
.swipe{font-weight:900;flex:0 0 auto}
.credit{position:absolute;right:56px;top:116px;font-size:18px;background:rgba(0,0,0,.55);color:#fff;padding:4px 12px;border-radius:6px;z-index:5}
/* 사진 없는 표지·사진 장 */
.noimg .txt{bottom:150px}
.noimg .deco{position:absolute;left:30px;top:120px;font-weight:900;font-size:560px;line-height:1;letter-spacing:-.08em;color:var(--fg);opacity:.07}
/* 일러스트 */
.illus{position:absolute;left:0;right:0;top:0;height:820px;display:flex;align-items:center;justify-content:center;background:var(--ibg)}
.illus svg{width:640px;height:640px;margin-top:60px}
.illus:after{content:'';position:absolute;inset:0;background:linear-gradient(180deg,rgba(0,0,0,0) 62%,var(--bg))}
.ilabel{position:absolute;right:56px;top:116px;font-size:18px;background:rgba(0,0,0,.55);color:#fff;padding:4px 12px;border-radius:6px;z-index:5}
.illusmode.cover .txt,.illusmode.photo .txt{bottom:120px}
.facts.illusmode .illus{height:640px}.facts.illusmode .illus svg{width:500px;height:500px;margin-top:40px}
/* facts */
.facts .pic{position:absolute;left:0;right:0;top:0;height:640px;overflow:hidden}
.facts .pic:after{content:'';position:absolute;inset:0;background:linear-gradient(180deg,rgba(0,0,0,.45),rgba(0,0,0,0) 30%,rgba(0,0,0,0) 70%,var(--bg))}
.facts .txt{top:560px;bottom:auto}
.facts.noimg .txt{top:200px}
.facts .h{font-size:72px}
.facts.noimg .h{font-size:88px}
.list{margin-top:36px}
.list div{display:flex;gap:24px;align-items:baseline;border-top:2px solid rgba(255,255,255,.18);padding:22px 0;font-size:34px;font-weight:700}
.list b{font-size:44px;font-weight:900;color:var(--em);min-width:210px;letter-spacing:-.03em}
/* number */
.number .big{position:absolute;left:40px;right:40px;top:170px;font-weight:900;font-size:380px;letter-spacing:-.07em;line-height:1;white-space:nowrap}
.number .big.m{font-size:300px}.number .big.s{font-size:230px}
.number .unit{font-size:150px;letter-spacing:-.03em}
.ncap{position:absolute;left:56px;top:600px;font-size:30px;font-weight:800;opacity:.78;border-left:6px solid var(--fg);padding-left:16px}
.number .txt{bottom:130px}
.number .h{font-size:76px}
.number .kick{background:var(--fg);color:var(--bg)}
.rule{height:6px;width:140px;background:var(--fg);margin-top:40px}
/* summary */
.summary .txt{top:190px;bottom:auto}
.summary .h{font-size:88px}
.pts{margin-top:56px;counter-reset:p}
.pts div{display:flex;gap:26px;align-items:flex-start;padding:28px 0;border-top:3px solid var(--fg);font-size:40px;font-weight:800;line-height:1.35;letter-spacing:-.02em}
.pts div:before{counter-increment:p;content:counter(p,decimal-leading-zero);font-weight:900;color:#FF4D2E;font-size:40px}
.cta{position:absolute;left:56px;right:56px;bottom:120px;background:#141216;color:#fff;border-radius:22px;padding:34px 36px;z-index:4}
.cta .q{font-size:40px;font-weight:900;line-height:1.3;letter-spacing:-.02em}
.cta .s{font-size:26px;font-weight:700;margin-top:14px;color:#FFD43B}
"""

DEFAULTS = {  # layout별 기본 배경·글자·강조색
    "cover": ("#141216", "#FFFFFF", "#FFD43B"), "photo": ("#141216", "#FFFFFF", "#FFD43B"),
    "facts": ("#141216", "#FFFFFF", "#FFD43B"), "number": ("#FF4D2E", "#FFFFFF", "#FFD43B"),
    "summary": ("#F5F1EA", "#141216", "#FF4D2E"),
}


def esc(t):
    return (html.escape(str(t)).replace("&lt;br&gt;", "<br>").replace("&lt;em&gt;", "<em>")
            .replace("&lt;/em&gt;", "</em>"))


def img_tag(path, pos="50% 50%", zoom=1):
    data = Path(path).read_bytes()
    mime = "png" if data[:4] == b"\x89PNG" else ("webp" if data[8:12] == b"WEBP" else "jpeg")
    b = base64.b64encode(data).decode()
    return (f'<img src="data:image/{mime};base64,{b}" '
            f'style="object-position:{pos};transform:scale({zoom});transform-origin:{pos}">')


def illus_html(s):
    lab = s.get("illus_label", "일러스트 · 이해를 돕기 위한 연출")
    return (f'<div class="illus" style="--ibg:{s.get("illus_bg", "#FFF0B8")}">'
            f'<svg viewBox="0 0 400 400" xmlns="http://www.w3.org/2000/svg">{s["illus_svg"]}</svg></div>'
            f'<div class="ilabel">{esc(lab)}</div>')


def slide_html(s, i, n):
    k = s.get("layout", "photo")
    bg, fg, em = DEFAULTS.get(k, DEFAULTS["photo"])
    bg, fg, em = s.get("bg", bg), s.get("fg", fg), s.get("em", em)
    has_img = bool(s.get("img")) and Path(s["img"]).exists()
    kick = f'<span class="kick">{esc(s["kicker"])}</span>' if s.get("kicker") else ""
    sub = f'<div class="sub">{esc(s["sub"])}</div>' if s.get("sub") else ""
    cred = f'<div class="credit">{esc(s["img_credit"])}</div>' if (has_img and s.get("img_credit")) else ""
    pos, zoom = s.get("img_pos", "50% 50%"), s.get("img_zoom", 1)
    cls = [k]
    if k in ("cover", "photo"):
        if has_img:
            body = (f'<div class="bgimg">{img_tag(s["img"], pos, zoom)}</div><div class="shade"></div>{cred}')
            bg, fg = "#141216", "#FFFFFF"
        elif s.get("illus_svg"):
            cls.append("illusmode"); body = illus_html(s)
        else:
            cls.append("noimg")
            body = f'<div class="deco">{esc(s.get("deco", "“"))}</div>'
        body += f'<div class="txt">{kick}<div class="h">{esc(s["h"])}</div>{sub}</div>'
    elif k == "facts":
        rows = "".join(f'<div><b>{esc(a)}</b><span>{esc(b)}</span></div>' for a, b in s.get("facts", []))
        if has_img:
            body = f'<div class="pic">{img_tag(s["img"], pos, zoom)}</div>{cred}'
        elif s.get("illus_svg"):
            cls.append("illusmode"); body = illus_html(s)
        else:
            cls.append("noimg"); body = ""
        body += f'<div class="txt">{kick}<div class="h">{esc(s["h"])}</div><div class="list">{rows}</div></div>'
    elif k == "number":
        num = str(s.get("num", "")) + str(s.get("unit", ""))
        size = "" if len(num) <= 4 else ("m" if len(num) <= 5 else "s")
        body = (f'<div class="big {size}">{esc(s.get("num", ""))}<span class="unit">{esc(s.get("unit", ""))}</span></div>'
                + (f'<div class="ncap">{esc(s["ncap"])}</div>' if s.get("ncap") else "")
                + f'<div class="txt">{kick}<div class="h">{esc(s["h"])}</div><div class="rule"></div>{sub}</div>')
    else:  # summary
        pts = "".join(f'<div>{esc(p)}</div>' for p in s.get("points", []))
        body = (f'<div class="txt">{kick}<div class="h">{esc(s["h"])}</div><div class="pts">{pts}</div></div>'
                f'<div class="cta"><div class="q">{esc(s.get("cta", ""))}</div><div class="s">{esc(s.get("save", ""))}</div></div>')
    bars = "".join(f'<i class="{"on" if j <= i else ""}"></i>' for j in range(n))
    chrome = f'<div class="prog">{bars}</div><div class="brand">DROP THE FOOD</div><div class="no">{i + 1:02d}/{n:02d}</div>'
    swipe = s.get("swipe", "넘겨보기 →" if i == 0 else "")
    src = f'<div class="src"><span>{esc(s.get("src", ""))}</span><span class="swipe">{esc(swipe)}</span></div>'
    style = f"--bg:{bg};--fg:{fg};--em:{em}"
    return (f'<html><head><meta charset="utf-8"><style>{CSS}</style></head>'
            f'<body class="{" ".join(cls)}" style="{style}">{chrome}{body}{src}</body></html>')


def main(spec_path):
    import render  # 사진 받기(fetch_images)는 v3와 같은 방식을 써요
    spec_path = Path(spec_path)
    spec = json.loads(spec_path.read_text())
    out = spec_path.parent
    slides = spec["slides"]
    for s in slides:
        if s.get("img") and not s.get("img_url"):
            s["img"] = str(out / s["img"])
    render.fetch_images(slides, out)
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1080, "height": 1350})
        for i, s in enumerate(slides):
            pg.set_content(slide_html(s, i, len(slides)))
            pg.wait_for_timeout(200)
            pg.screenshot(path=str(out / f"slide_{i + 1:02d}.png"))
        b.close()
    print("rendered v4", len(slides))


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).parent))
    main(sys.argv[1])
