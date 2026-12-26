"""@drop.the.food 렌더러 v5 (컬러 블록 포스터형 · 1회차 1이야기)
slides.json 최상위에 "format": "v5"가 있으면 render.py가 이 파일로 넘겨요. 키는 v4와 같아서
v4 회차도 format만 "v5"로 바꾸면 그대로 다시 그릴 수 있어요.

디자인: 사진 + 꽉 찬 색면, 같은 계열 두 색(톤온톤) 조합, 아주 큰 굵은 제목(검은고딕), 숫자는 Anton,
태그 상자·스티커, 종이 질감. 참고: 넷플릭스 바이츠, 딜리버루, 테아트르 세나르 포스터, 컬러 밴드 포스터.

장(layout) 종류
  cover   : 위 사진(아래쪽 사선 자르기) + 아래 색면에 큰 제목 · 렌즈 태그 · 회차
  photo   : cover와 같은 틀
  facts   : 파스텔 배경 + 스티커 태그 + 제목 + 둥근 사진 상자 + 사실 3줄
  number  : 위 색면에 아주 큰 숫자 / 아래는 색을 뒤집은 띠에 제목·설명
  summary : 색 띠를 쌓은 포스터(제목 띠 + 정리 3띠 + 댓글 질문 띠)
공통 키: kicker, h(<br>, <em>), sub, src, swipe, bg, fg(=글자색), em
사진 키: img_url, img_credit, img_referer, img_pos, img_zoom / 일러스트 키: illus_svg, illus_bg, illus_label
usage: python3 render_v5.py <회차폴더>/slides.json -> slide_XX.png (1080x1350)
"""
import json, sys, html, base64, re
from pathlib import Path
from playwright.sync_api import sync_playwright

# 톤온톤 색 조합 (배경, 글자)
RED = ("#E8321E", "#FFE14D")
YELLOW = ("#FFE14D", "#E8321E")
BLUE = ("#1F3FD1", "#FF9BD2")
GREEN = ("#13704B", "#C6F432")
LAVENDER = ("#9C8CF5", "#141216")
PINK = ("#F9B2C7", "#0E5B57")
CORAL = ("#FF6B4A", "#141216")
COBALT_G = ("#1F3FD1", "#5BE37A")
# v4 배경색 → v5 조합 (예전 회차를 다시 그릴 때)
V4MAP = {"#FF4D2E": RED, "#FFD43B": YELLOW, "#141216": BLUE, "#A8EFD2": GREEN,
         "#B9DCFF": LAVENDER, "#D9CCFF": PINK}
COVER_SET = [GREEN, RED, BLUE, YELLOW, PINK, CORAL]          # 회차 번호로 돌려 써요
COVER_SET = [("#13704B", "#FF9BD2"), RED, COBALT_G, YELLOW, PINK, CORAL]
FACTS_SET = [("#A6EBB4", "#141216", "#FF5FA2"), ("#FFC2DA", "#141216", "#13704B"),
             ("#FFE98A", "#141216", "#1F3FD1"), ("#BFD9FF", "#141216", "#E8321E")]

GRAIN = ("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='320' height='320'>"
         "<filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.9' numOctaves='2' stitchTiles='stitch'/>"
         "<feColorMatrix values='0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 .55 0'/></filter>"
         "<rect width='100%' height='100%' filter='url(%23n)'/></svg>")

CSS = """
*{margin:0;padding:0;box-sizing:border-box}
html,body{width:1080px;height:1350px}
body{font-family:'Noto Sans CJK KR',sans-serif;-webkit-font-smoothing:antialiased;word-break:keep-all;position:relative;overflow:hidden;background:var(--bg);color:var(--ink)}
body:after{content:'';position:absolute;inset:0;background:url("GRAIN");opacity:.16;mix-blend-mode:multiply;pointer-events:none;z-index:50}
.d{font-family:'Black Han Sans','Noto Sans CJK KR',sans-serif;font-weight:400;letter-spacing:-.02em;line-height:1.04}
.n{font-family:'Anton','Black Han Sans',sans-serif;font-weight:400;letter-spacing:-.01em;line-height:.9}
.top{position:absolute;top:44px;left:56px;right:56px;display:flex;justify-content:space-between;align-items:center;z-index:20;font-family:'Anton',sans-serif;font-size:30px;letter-spacing:.06em}
.top .vno{font-weight:400;opacity:.7;margin-left:10px}
.dots{display:flex;gap:10px;align-items:center}
.dots i{display:block;width:16px;height:16px;border-radius:50%;border:3px solid currentColor}
.dots i.on{width:44px;border-radius:9px;background:currentColor}
.foot{position:absolute;left:56px;right:56px;bottom:34px;display:flex;justify-content:space-between;gap:28px;align-items:flex-end;font-size:19px;font-weight:700;z-index:20;color:var(--fink,var(--ink))}
.foot .s{opacity:.72;line-height:1.35}
.foot .w{font-family:'Black Han Sans',sans-serif;font-size:28px;flex:0 0 auto;letter-spacing:-.01em}
.tag{display:inline-block;border:3px solid currentColor;padding:6px 16px 4px;font-family:'Black Han Sans',sans-serif;font-size:32px;letter-spacing:-.01em}
.sticker{display:inline-block;background:var(--stk);color:#141216;padding:8px 22px 6px;border-radius:999px;font-family:'Black Han Sans',sans-serif;font-size:34px;transform:rotate(-2deg)}
em{font-style:normal}
.fit{white-space:nowrap}
/* cover */
.cv .ph{position:absolute;left:0;right:0;top:0;height:800px;overflow:hidden;clip-path:polygon(0 0,100% 0,100% 88%,0 100%)}
.cv .ph img,.fx .box img{width:100%;height:100%;object-fit:cover}
.cv .ph:before{content:'';position:absolute;inset:0;background:linear-gradient(180deg,rgba(0,0,0,.42),rgba(0,0,0,0) 22%);z-index:2}
.cv .top{color:#fff}
.cv .cred{position:absolute;right:40px;top:690px;z-index:6;background:#141216;color:#fff;font-size:18px;font-weight:700;padding:6px 14px;transform:rotate(-1.5deg)}
.cv .blk{position:absolute;left:56px;right:56px;top:808px;z-index:5}
.cv .row{display:flex;gap:16px;align-items:center;margin-bottom:22px}
.cv .vol{font-family:'Anton',sans-serif;font-size:38px;letter-spacing:.02em}
.cv .h{font-size:132px}
.cv .h em{background:var(--ink);color:var(--bg);padding:0 .1em;margin:0 .04em 0 0;box-decoration-break:clone;-webkit-box-decoration-break:clone}
.cv .sub{font-size:34px;font-weight:900;margin-top:22px;letter-spacing:-.02em}
.cv.noimg .blk{top:250px}.cv.noimg .h{font-size:150px}
.cv.noimg .deco{position:absolute;right:-40px;top:60px;font-family:'Anton';font-size:620px;opacity:.12;line-height:1}
/* illustration area */
.ill{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;background:var(--ibg)}
.ill svg{width:78%;height:78%}
.ilab{position:absolute;right:16px;bottom:16px;z-index:6;background:#141216;color:#fff;font-size:17px;font-weight:700;padding:4px 12px}
/* facts */
.fx .head{position:absolute;left:56px;right:56px;top:120px}
.fx .h{font-size:88px;margin-top:22px}
.fx .box{position:absolute;left:56px;right:56px;top:420px;height:440px;border-radius:30px;overflow:hidden;border:5px solid #141216;box-shadow:16px 16px 0 var(--stk);transform:rotate(-1deg);background:#fff}
.fx .cred{position:absolute;left:14px;bottom:14px;background:#141216;color:#fff;font-size:17px;font-weight:700;padding:4px 12px;z-index:3}
.fx .list{position:absolute;left:56px;right:56px;top:902px}
.fx .list div{display:flex;align-items:baseline;gap:26px;border-top:5px solid #141216;padding:16px 0 12px}
.fx .list b{font-family:'Black Han Sans',sans-serif;font-weight:400;font-size:56px;min-width:330px;letter-spacing:-.02em}
.fx .list span{font-size:34px;font-weight:900;letter-spacing:-.02em}
.fx.noimg .list{top:470px}.fx.noimg .list div{padding:30px 0 26px}.fx.noimg .list b{font-size:76px;min-width:400px}.fx.noimg .list span{font-size:40px}
/* number */
.nb .up{position:absolute;left:0;right:0;top:0;height:800px;background:var(--bg);color:var(--ink)}
.nb .lo{position:absolute;left:0;right:0;top:800px;bottom:0;background:var(--ink);color:var(--bg)}
.nb .kk{position:absolute;left:56px;top:120px}
.nb .big{position:absolute;left:50px;right:50px;top:200px;height:470px;display:flex;align-items:flex-end;gap:14px}
.nb .big .v{font-size:470px}
.nb .big .u{font-family:'Black Han Sans',sans-serif;font-size:120px;line-height:1;padding-bottom:16px;white-space:nowrap;flex:0 0 auto}
.nb .big .v{white-space:nowrap;flex:0 0 auto}
.nb .cap{position:absolute;left:56px;right:56px;top:704px;font-size:30px;font-weight:900;letter-spacing:-.02em;border-left:10px solid var(--ink);padding:2px 0 2px 18px}
.nb .lo .h{position:absolute;left:56px;right:56px;top:58px;font-size:92px}
.nb .lo .sub{position:absolute;left:56px;right:56px;top:286px;font-size:34px;font-weight:700;line-height:1.5;letter-spacing:-.02em}
.nb .foot{color:var(--bg)}
/* summary */
.sm .band{position:absolute;left:0;right:0;display:flex;align-items:center;padding:0 56px}
.sm .b0{top:0;height:400px;flex-direction:column;align-items:flex-start;justify-content:flex-end;padding-bottom:34px}
.sm .b0 .h{font-size:92px;margin-top:18px;width:100%}

.sm .pt{gap:30px;height:168px}
.sm .pt .i{font-family:'Anton',sans-serif;font-size:96px;line-height:1;min-width:120px}
.sm .pt .t{font-family:'Black Han Sans',sans-serif;font-size:54px;letter-spacing:-.02em;line-height:1.1}
.sm .cta{top:904px;height:446px;flex-direction:column;align-items:flex-start;justify-content:flex-start;padding-top:46px;background:#141216;color:#fff}
.sm .cta .q{font-family:'Black Han Sans',sans-serif;font-size:66px;line-height:1.12;letter-spacing:-.02em}
.sm .cta .s{font-size:32px;font-weight:900;margin-top:20px;color:#FFE14D;letter-spacing:-.02em}
.sm .cta .me{margin-top:26px;font-family:'Anton',sans-serif;font-size:30px;letter-spacing:.05em;color:#FF9BD2}
.sm .foot{color:#fff}
"""
CSS = CSS.replace("GRAIN", GRAIN)

FIT_JS = """
document.querySelectorAll('.fit').forEach(el=>{
  const max=el.parentElement.clientWidth||el.clientWidth; let fs=parseFloat(getComputedStyle(el).fontSize);
  while(el.scrollWidth>max && fs>20){fs-=2; el.style.fontSize=fs+'px';}
});
document.querySelectorAll('.fitbig').forEach(box=>{
  const v=box.querySelector('.v'), u=box.querySelector('.u'); let fs=parseFloat(getComputedStyle(v).fontSize);
  while(box.scrollWidth>box.clientWidth && fs>120){fs-=6; v.style.fontSize=fs+'px'; if(u) u.style.fontSize=Math.min(120,fs*.32)+'px';}
});
"""


def esc(t):
    return (html.escape(str(t)).replace("&lt;br&gt;", "<br>").replace("&lt;em&gt;", "<em>")
            .replace("&lt;/em&gt;", "</em>"))


def lines(t, cls="d h"):
    """제목을 줄마다 나눠 한 줄씩 폭에 맞춰 줄여요."""
    parts = re.split(r"<br\s*/?>", str(t))
    return f'<div class="{cls}">' + "".join(f'<div class="fit">{esc(p)}</div>' for p in parts) + "</div>"


def img_tag(path, pos="50% 50%", zoom=1):
    data = Path(path).read_bytes()
    mime = "png" if data[:4] == b"\x89PNG" else ("webp" if data[8:12] == b"WEBP" else "jpeg")
    b = base64.b64encode(data).decode()
    return (f'<img src="data:image/{mime};base64,{b}" '
            f'style="object-position:{pos};transform:scale({zoom});transform-origin:{pos}">')


def shrink(path, max_side=2200):
    """너무 큰 원본(10MB 이상 등)은 렌더용으로만 줄여요. 원본 파일은 그대로 둬요."""
    p = Path(path)
    if p.stat().st_size < 3_000_000:
        return p
    from PIL import Image, ImageOps
    im = ImageOps.exif_transpose(Image.open(p)).convert("RGB")
    im.thumbnail((max_side, max_side))
    out = p.parent.parent / f".render_{p.stem}.jpg"
    im.save(out, quality=90)
    return out


def illus(s):
    lab = s.get("illus_label", "일러스트 · 이해를 돕기 위한 연출")
    return (f'<div class="ill" style="--ibg:{s.get("illus_bg", "#FFF0B8")}">'
            f'<svg viewBox="0 0 400 400" xmlns="http://www.w3.org/2000/svg">{s["illus_svg"]}</svg></div>'
            f'<div class="ilab">{esc(lab)}</div>')


def pair_for(s, default):
    bg = s.get("bg")
    if bg and bg.upper() in V4MAP:
        return V4MAP[bg.upper()]
    if s.get("v5_bg"):
        return s["v5_bg"], s.get("v5_fg", default[1])
    return default


def vol_no(issue):
    m = re.search(r"VOL\.?\s*(\d+)", issue or "")
    return int(m.group(1)) if m else 0


def foot(s, i, n, swipe=""):
    w = swipe or s.get("swipe", "")
    right = esc(w) if w else ("" if i == n - 1 else "→")
    return f'<div class="foot"><span class="s">{esc(s.get("src", ""))}</span><span class="w">{right}</span></div>'


def slide_html(s, i, n, issue):
    k = s.get("layout", "photo")
    vol = vol_no(issue)
    has_img = bool(s.get("img")) and Path(s["img"]).exists()
    pos, zoom = s.get("img_pos", "50% 50%"), s.get("img_zoom", 1)
    dots = "".join(f'<i class="{"on" if j == i else ""}"></i>' for j in range(n))
    top = f'<div class="top"><span>DROP THE FOOD <b class="vno">VOL.{vol:02d}</b></span><span class="dots">{dots}</span></div>'
    style, cls, body = "", [], ""

    if k in ("cover", "photo"):
        bg, ink = COVER_SET[vol % len(COVER_SET)] if not s.get("v5_bg") else (s["v5_bg"], s.get("v5_fg", "#141216"))
        cls.append("cv")
        kick = s.get("kicker", "")
        lens = kick.split(" · ")[0].strip()
        row = f'<div class="row"><span class="tag">{esc(lens)}</span><span class="vol">VOL.{vol:02d}</span></div>' if lens else ""
        sub = f'<div class="sub">{esc(s["sub"])}</div>' if s.get("sub") else ""
        if has_img:
            cred = f'<div class="cred">{esc(s["img_credit"])}</div>' if s.get("img_credit") else ""
            body = f'<div class="ph">{img_tag(shrink(s["img"]), pos, zoom)}</div>{cred}'
        elif s.get("illus_svg"):
            body = f'<div class="ph">{illus(s)}</div>'
        else:
            cls.append("noimg"); body = f'<div class="deco">{vol:02d}</div>'
            top = top.replace('class="top"', 'class="top" style="color:var(--ink)"')
        body += f'<div class="blk">{row}{lines(s["h"])}{sub}</div>'
        style = f"--bg:{bg};--ink:{ink}"
        body += foot(s, i, n)
    elif k == "facts":
        bg, ink, stk = FACTS_SET[vol % len(FACTS_SET)]
        cls.append("fx")
        kick = s.get("kicker", "무슨 일")
        rows = "".join(f'<div><b>{esc(a)}</b><span>{esc(b)}</span></div>' for a, b in s.get("facts", []))
        body = f'<div class="head"><span class="sticker">#{esc(kick.replace(" ", ""))}</span>{lines(s["h"])}</div>'
        if has_img:
            cred = f'<div class="cred">{esc(s["img_credit"])}</div>' if s.get("img_credit") else ""
            body += f'<div class="box">{img_tag(shrink(s["img"]), pos, zoom)}{cred}</div>'
        elif s.get("illus_svg"):
            body += f'<div class="box">{illus(s)}</div>'
        else:
            cls.append("noimg")
        body += f'<div class="list">{rows}</div>' + foot(s, i, n)
        style = f"--bg:{bg};--ink:{ink};--stk:{stk}"
    elif k == "number":
        bg, ink = pair_for(s, RED)
        cls.append("nb")
        kick = f'<div class="kk"><span class="tag">{esc(s["kicker"])}</span></div>' if s.get("kicker") else ""
        cap = f'<div class="cap">{esc(s["ncap"])}</div>' if s.get("ncap") else ""
        sub = f'<div class="sub">{esc(s["sub"])}</div>' if s.get("sub") else ""
        body = (f'<div class="up">{kick}<div class="big fitbig"><span class="n v">{esc(s.get("num", ""))}</span>'
                f'<span class="u">{esc(s.get("unit", ""))}</span></div>{cap}</div>'
                f'<div class="lo">{lines(s["h"])}{sub}</div>') + foot(s, i, n)
        style = f"--bg:{bg};--ink:{ink}"
    else:  # summary
        cls.append("sm")
        bands = [("#FFE14D", "#E8321E"), ("#1F3FD1", "#FF9BD2"), ("#13704B", "#FFB23F"), ("#F9B2C7", "#0E5B57")]
        h0bg, h0ink = bands[0]
        body = (f'<div class="band b0" style="background:{h0bg};color:{h0ink}">'
                f'<span class="tag">{esc(s.get("kicker", "정리"))}</span>{lines(s["h"])}</div>')
        for j, p in enumerate(s.get("points", [])[:3]):
            pb, pi = bands[j + 1]
            body += (f'<div class="band pt" style="top:{400 + j * 168}px;background:{pb};color:{pi}">'
                     f'<span class="i">{j + 1:02d}</span><span class="t">{esc(p)}</span></div>')
        body += (f'<div class="band cta"><div class="q">{esc(s.get("cta", ""))}</div>'
                 f'<div class="s">{esc(s.get("save", ""))}</div><div class="me">@DROP.THE.FOOD ///  매일 아침 F&amp;B 이야기 하나</div></div>')
        body += foot(s, i, n)
        style = "--bg:#141216;--ink:#fff"
        top = top.replace('class="top"', 'class="top" style="color:#E8321E"')
    return (f'<html><head><meta charset="utf-8"><style>{CSS}</style></head>'
            f'<body class="{" ".join(cls)}" style="{style}">{top}{body}</body></html>')


def slide_colors(s, issue):
    """릴스·스토리에서 쓰는 장별 색: (배경, 글자, 포인트색). 포인트색은 검은 바탕에서 잘 보이는 쪽."""
    vol = vol_no(issue)
    k = s.get("layout", "photo")
    if k in ("cover", "photo"):
        bg, ink = COVER_SET[vol % len(COVER_SET)] if not s.get("v5_bg") else (s["v5_bg"], s.get("v5_fg", "#141216"))
        cands = [bg, ink]
    elif k == "facts":
        bg, ink, stk = FACTS_SET[vol % len(FACTS_SET)]
        cands = [bg, stk]
    elif k == "number":
        bg, ink = pair_for(s, RED)
        cands = [bg, ink]
    else:
        bg, ink = "#FFE14D", "#E8321E"
        cands = [ink, bg]

    def lum(h):
        r, g, b = (int(h.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4))
        f = lambda c: c / 12.92 if c <= .03928 else ((c + .055) / 1.055) ** 2.4
        return .2126 * f(r) + .7152 * f(g) + .0722 * f(b)
    accent = max(cands, key=lambda h: (lum(h) + .05) / .0574)
    if k == "summary":
        accent = "#FF9BD2"
    return bg, ink, accent


def main(spec_path):
    import render  # 사진 받기(fetch_images)는 v3·v4와 같은 방식을 써요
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
            pg.set_content(slide_html(s, i, len(slides), spec.get("issue", "")))
            pg.evaluate("document.fonts.ready")
            pg.wait_for_timeout(250)
            pg.evaluate(FIT_JS)
            pg.screenshot(path=str(out / f"slide_{i + 1:02d}.png"))
        b.close()
    for f in out.glob(".render_*.jpg"):
        f.unlink()
    print("rendered v5", len(slides))


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).parent))
    main(sys.argv[1])
