#!/usr/bin/env python3
"""Builds the For the One Chiropractic website into public/.

- Copies site/ (the main page and media) into public/
- Pulls the shared styles and logo out of site/index.html into public/assets/
- Turns every post in content/posts/*.md whose date has arrived
  (America/Denver time) into public/blog/<slug>/index.html
- Writes public/blog/index.html, public/sitemap.xml and public/robots.txt

Usage: python3 scripts/build.py            (publishes posts dated today or earlier)
       python3 scripts/build.py --all      (preview: includes future-dated posts)
No third-party packages needed.
"""
import base64, datetime, html, json, re, shutil, sys
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
SITE, POSTS, OUT = ROOT / "site", ROOT / "content" / "posts", ROOT / "public"
DOMAIN = "https://fortheonechiro.com"
TZ = ZoneInfo("America/Denver")
AUTHOR = "Dr. Preston Yurt, DC"
PHONE_DISPLAY, PHONE_TEL = "970-818-8185", "9708188185"
EMAIL = "drpreston@fortheonechiro.com"

# ---------------------------------------------------------------- posts

def parse_post(path):
    text = path.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.S)
    if not m:
        sys.exit(f"{path.name}: missing front matter")
    meta = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip()
    for req in ("title", "seo_title", "description", "slug", "date", "summary"):
        if not meta.get(req):
            sys.exit(f"{path.name}: front matter needs '{req}'")
    meta["date_obj"] = datetime.date.fromisoformat(meta["date"])
    meta["keywords"] = [k.strip() for k in meta.get("keywords", "").split(",") if k.strip()]
    meta["body_md"] = m.group(2).strip()
    meta["source"] = path.name
    return meta


def inline(s):
    s = html.escape(s, quote=False)
    s = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", lambda m: f'<a href="{html.escape(m.group(2))}">{m.group(1)}</a>', s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", s)
    return s


def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def md_to_html(md):
    """Small markdown subset: ## / ### headings, paragraphs, - and 1. lists, **bold**, *italic*, [links](url)."""
    out, para, lst, ltype = [], [], [], None

    def flush():
        nonlocal para, lst, ltype
        if para:
            out.append(f"<p>{inline(' '.join(para))}</p>")
            para = []
        if lst:
            out.append(f"<{ltype}>" + "".join(f"<li>{inline(i)}</li>" for i in lst) + f"</{ltype}>")
            lst, ltype = [], None

    for line in md.splitlines():
        s = line.strip()
        if not s:
            flush(); continue
        h = re.match(r"^(#{2,3})\s+(.*)$", s)
        if h:
            flush()
            lvl = len(h.group(1))
            out.append(f'<h{lvl} id="{slugify(h.group(2))}">{inline(h.group(2))}</h{lvl}>')
            continue
        b = re.match(r"^[-*]\s+(.*)$", s)
        n = re.match(r"^\d+\.\s+(.*)$", s)
        if b or n:
            if para:
                out.append(f"<p>{inline(' '.join(para))}</p>"); para = []
            t = "ul" if b else "ol"
            if ltype and ltype != t:
                flush()
            ltype = t
            lst.append((b or n).group(1)); continue
        if lst:
            flush()
        para.append(s)
    flush()
    return "\n".join(out)


def faqs(md):
    """Questions under '## Common questions' (### headings) become FAQ structured data."""
    m = re.search(r"^## Common questions\s*$(.*?)(?=^## |\Z)", md, re.M | re.S)
    if not m:
        return []
    items = re.findall(r"^### (.+?)\s*$\n+(.*?)(?=^### |\Z)", m.group(1), re.M | re.S)
    clean = lambda t: re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", t).replace("**", "").strip()
    return [(clean(q), " ".join(clean(a).split())) for q, a in items]


def fmt_date(d):
    return f"{d.strftime('%B')} {d.day}, {d.year}"

# ---------------------------------------------------------------- shared page parts

def extract_assets(index_html):
    css = re.search(r"<style>(.*?)</style>", index_html, re.S).group(1)
    pngs = re.findall(r'src="data:image/png;base64,([A-Za-z0-9+/=]+)"', index_html)
    sprite = re.search(r'(<svg[^>]*>\s*<defs>.*?</defs>\s*</svg>)', index_html, re.S).group(1)
    return css, pngs, sprite


BLOG_CSS = """
.crumbs{font-size:.9rem;font-weight:700;color:#e6efd6;margin-bottom:14px}
.crumbs a{color:#fff;text-decoration:none}.crumbs a:hover{text-decoration:underline}
.post-meta{margin-top:14px;font-weight:700;color:#e6efd6;font-size:.98rem}
.article{max-width:720px;margin:0 auto;background:var(--white);border:1px solid var(--line);border-radius:var(--radius);box-shadow:var(--shadow);padding:44px 48px}
.article p,.article li{font-size:1.08rem;line-height:1.75;color:var(--ink)}
.article p{margin:0 0 18px}
.article h2{font-size:clamp(1.45rem,3vw,1.85rem);color:var(--navy);margin:38px 0 14px}
.article h3{font-size:1.12rem;color:var(--green-deep);margin:24px 0 8px}
.article ul,.article ol{margin:0 0 20px;padding-left:1.3em}
.article li{margin-bottom:8px}
.article a{color:var(--green-deep);font-weight:700}
.article .sig{margin-top:30px;padding-top:20px;border-top:1px solid var(--line);font-weight:800;color:var(--navy)}
.post-cta{max-width:720px;margin:28px auto 0;background:var(--green-deep);color:#fff;border-radius:var(--radius);padding:30px 32px;display:flex;flex-wrap:wrap;gap:18px;align-items:center;justify-content:space-between}
.post-cta h2{font-size:1.45rem;color:#fff}.post-cta p{color:#e6efd6;margin-top:6px}
.more-posts{max-width:720px;margin:40px auto 0}
.more-posts h2{font-size:1.4rem;color:var(--navy);margin-bottom:14px}
.post-list{display:grid;gap:22px;grid-template-columns:repeat(auto-fill,minmax(300px,1fr))}
.post-card{display:flex;flex-direction:column;text-decoration:none;color:inherit;transition:transform .15s}
.post-card:hover{transform:translateY(-2px)}
.post-card h3{margin:14px 0 8px;font-size:1.2rem;line-height:1.3}
.post-card time{display:block;font-size:.88rem;font-weight:700;color:var(--muted)}
.post-card p{margin-top:8px}
.post-card .more{margin-top:auto;padding-top:14px}
@media (max-width:640px){.article{padding:28px 22px}.post-cta{padding:24px}}
"""

NAV_JS = """<script>
(function(){
  var bar=document.querySelector('.tabbar'),drops=[];
  var mouse=window.matchMedia&&window.matchMedia('(hover:hover) and (pointer:fine)').matches;
  function dropdown(wrapId,btnId,menuId){
    var wrap=document.getElementById(wrapId),btn=document.getElementById(btnId),menu=document.getElementById(menuId),timer=null;
    if(!wrap||!btn||!menu){return;}
    function place(){var w=wrap.getBoundingClientRect(),b=bar.getBoundingClientRect();menu.style.left=Math.max(8,Math.min(w.left-b.left,bar.clientWidth-menu.offsetWidth-8))+'px';}
    function closeMenu(){clearTimeout(timer);if(menu.hidden){return;}menu.hidden=true;btn.setAttribute('aria-expanded','false');}
    function openMenu(){clearTimeout(timer);drops.forEach(function(d){if(d!==closeMenu){d();}});if(!menu.hidden){return;}menu.hidden=false;btn.setAttribute('aria-expanded','true');place();}
    drops.push(closeMenu);
    btn.addEventListener('click',function(){if(menu.hidden){openMenu();}else{closeMenu();}});
    if(mouse){[wrap,menu].forEach(function(el){el.addEventListener('mouseenter',openMenu);el.addEventListener('mouseleave',function(){timer=setTimeout(closeMenu,220);});});}
    document.addEventListener('click',function(e){if(!menu.hidden&&!menu.contains(e.target)&&!wrap.contains(e.target)){closeMenu();}});
    document.addEventListener('keydown',function(e){if(e.key==='Escape'&&!menu.hidden){closeMenu();btn.focus();}});
  }
  dropdown('more-wrap','more-btn','more-menu');
  dropdown('pricing-wrap','pricing-btn','pricing-menu');
  window.addEventListener('resize',function(){drops.forEach(function(d){d();});});
})();
</script>"""

CARET = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 9l6 6 6-6"/></svg>'
ICON = lambda name, sw="1.9": f'<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><use href="#{name}"/></svg>'


def header():
    return f"""<div class="topbar">
  <div class="container bar">
    <a class="brand" href="/" aria-label="For the One Chiropractic, home"><img src="/assets/logo.png" alt="For the One Chiropractic" width="132" height="54"></a>
    <a class="callbtn" href="tel:{PHONE_TEL}">{ICON('i-phone')}{PHONE_DISPLAY}</a>
  </div>
</div>
<div class="tabbar">
  <nav class="container tabs" id="tabs" aria-label="Pages">
    <a class="tab" href="/#home">Home</a>
    <div class="tab-split current" id="more-wrap">
      <a class="tab" href="/#about">About Us</a>
      <button class="tab tab-caret" id="more-btn" type="button" aria-expanded="false" aria-controls="more-menu" aria-label="Show Meet the team, Services, Areas We Serve and Blog">{CARET}</button>
    </div>
    <div class="tab-split" id="pricing-wrap">
      <a class="tab" href="/#pricing">Pricing</a>
      <button class="tab tab-caret" id="pricing-btn" type="button" aria-expanded="false" aria-controls="pricing-menu" aria-label="Show Individual, Family and Business pricing">{CARET}</button>
    </div>
    <a class="tab" href="/#contact">Contact Us</a>
    <a class="tab cta" href="/#schedule">Schedule an Appointment</a>
  </nav>
  <div class="tab-menu" id="more-menu" hidden>
    <a class="mi" href="/#about"><span><b>Meet the team</b><small>The people behind For the One</small></span></a>
    <a class="mi" href="/#services"><span><b>Services</b><small>Three techniques, matched to you</small></span></a>
    <a class="mi" href="/#areas"><span><b>Areas We Serve</b><small>Where we travel</small></span></a>
    <a class="mi current" href="/blog/" aria-current="page"><span><b>Blog</b><small>Tips and news</small></span></a>
  </div>
  <div class="tab-menu" id="pricing-menu" hidden>
    <a class="mi" href="/#pricing"><span><b>Individual</b><small>Per-visit and membership pricing</small></span></a>
    <a class="mi" href="/#pricing"><span><b>Couples</b><small>Two people, one visit</small></span></a>
    <a class="mi" href="/#pricing"><span><b>Family</b><small>Visits for the whole household</small></span></a>
    <a class="mi" href="/#pricing"><span><b>Business</b><small>On-site workplace care</small></span></a>
  </div>
</div>"""


def footer(has_footer_logo):
    logo = "/assets/logo-footer.png" if has_footer_logo else "/assets/logo.png"
    return f"""<footer class="site-footer">
  <div class="container foot">
    <div>
      <img src="{logo}" alt="For the One Chiropractic" width="167" height="70">
      <p>Mobile chiropractic care for individuals, families and businesses across Northern Colorado.</p>
    </div>
    <div>
      <h4>Explore</h4>
      <ul>
        <li><a href="/#home">Home</a></li>
        <li><a href="/#about">About Us</a></li>
        <li><a href="/#services">Services</a></li>
        <li><a href="/#areas">Areas We Serve</a></li>
        <li><a href="/blog/">Blog</a></li>
        <li><a href="/#pricing">Pricing</a></li>
        <li><a href="/#contact">Contact Us</a></li>
        <li><a href="/#schedule">Schedule an Appointment</a></li>
      </ul>
    </div>
    <div>
      <h4>Get in touch</h4>
      <ul>
        <li><a href="tel:{PHONE_TEL}">{PHONE_DISPLAY}</a></li>
        <li><a href="mailto:{EMAIL}">{EMAIL}</a></li>
        <li>Fort Collins &middot; Timnath &middot; Windsor &middot; Wellington &middot; Loveland</li>
      </ul>
    </div>
    <div class="legal"><span>Preston Yurt, DC</span><span>&copy; For the One Chiropractic</span></div>
  </div>
</footer>"""


def page(title, description, canonical, body, sprite, footer_logo, og_type="website", jsonld=(), extra_head=""):
    ld = "\n".join(f'<script type="application/ld+json">{json.dumps(j, ensure_ascii=False)}</script>' for j in jsonld)
    e = lambda s: html.escape(s, quote=True)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(description)}">
<link rel="canonical" href="{canonical}">
<meta property="og:type" content="{og_type}">
<meta property="og:site_name" content="For the One Chiropractic">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(description)}">
<meta property="og:url" content="{canonical}">
<meta property="og:image" content="{DOMAIN}/assets/logo.png">
<meta name="twitter:card" content="summary">
<link rel="icon" type="image/png" href="/assets/logo.png">
<link rel="alternate" type="application/rss+xml" title="For the One Chiropractic blog" href="/blog/feed.xml">
{extra_head}<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,500;9..144,600&family=Manrope:wght@400;500;600;700;800&family=Caveat:wght@500;600&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/assets/site.css">
<link rel="stylesheet" href="/assets/blog.css">
{ld}
</head>
<body>
{sprite}
{header()}
{body}
{footer(footer_logo)}
{NAV_JS}
</body>
</html>
"""


def card(p):
    return f"""<a class="card post-card stripe" href="/blog/{p['slug']}/">
  <span class="kicker" style="align-self:flex-start">{html.escape(p.get('category') or 'Blog')}</span>
  <h3>{html.escape(p['title'])}</h3>
  <time datetime="{p['date']}">{fmt_date(p['date_obj'])}</time>
  <p>{html.escape(p['summary'])}</p>
  <span class="more">Read the post {ICON('i-arrow', '2')}</span>
</a>"""

# ---------------------------------------------------------------- build

def main():
    include_future = "--all" in sys.argv
    today = datetime.datetime.now(TZ).date()
    index_html = (SITE / "index.html").read_text(encoding="utf-8")
    css, pngs, sprite = extract_assets(index_html)

    if OUT.exists():
        shutil.rmtree(OUT)
    shutil.copytree(SITE, OUT)
    assets = OUT / "assets"
    assets.mkdir(exist_ok=True)
    (assets / "site.css").write_text(css, encoding="utf-8")
    (assets / "blog.css").write_text(BLOG_CSS, encoding="utf-8")
    (assets / "logo.png").write_bytes(base64.b64decode(pngs[0]))
    footer_logo = len(pngs) > 1 and pngs[1] != pngs[0]
    if footer_logo:
        (assets / "logo-footer.png").write_bytes(base64.b64decode(pngs[1]))

    posts = [parse_post(p) for p in sorted(POSTS.glob("*.md"))]
    slugs = [p["slug"] for p in posts]
    dupes = {s for s in slugs if slugs.count(s) > 1}
    if dupes:
        sys.exit(f"duplicate slugs: {dupes}")
    live = sorted((p for p in posts if include_future or p["date_obj"] <= today), key=lambda p: p["date"], reverse=True)

    for p in live:
        url = f"{DOMAIN}/blog/{p['slug']}/"
        others = [o for o in live if o is not p][:2]
        more = ""
        if others:
            more = '<div class="more-posts"><h2>More from the blog</h2><div class="post-list">' + "".join(card(o) for o in others) + "</div></div>"
        body = f"""<main>
  <section class="page-head">
    <div class="container">
      <div class="crumbs"><a href="/">Home</a> / <a href="/blog/">Blog</a></div>
      <span class="eyebrow">{html.escape(p.get('category') or 'Blog')}</span>
      <h1>{html.escape(p['title'])}</h1>
      <p class="post-meta">By {AUTHOR} &middot; <time datetime="{p['date']}">{fmt_date(p['date_obj'])}</time></p>
    </div>
    <svg class="arc" aria-hidden="true"><use href="#arc" width="100%" height="100%"/></svg>
  </section>
  <section class="section">
    <div class="container">
      <article class="article">
{md_to_html(p['body_md'])}
<p class="sig">&mdash; {AUTHOR}, For the One Chiropractic</p>
      </article>
      <div class="post-cta">
        <div><h2>Ready for care that comes to you?</h2><p>Call or text {PHONE_DISPLAY}, or email {EMAIL}.</p></div>
        <div class="actions" style="margin:0"><a class="btn btn-white" style="color:var(--navy)" href="/#schedule">Schedule an appointment</a><a class="btn btn-ghost" href="tel:{PHONE_TEL}">Call or text</a></div>
      </div>
      {more}
    </div>
  </section>
</main>"""
        ld = [
            {"@context": "https://schema.org", "@type": "BlogPosting", "headline": p["title"], "description": p["description"],
             "datePublished": p["date"], "dateModified": p.get("updated", p["date"]), "mainEntityOfPage": url, "url": url,
             "keywords": ", ".join(p["keywords"]), "image": f"{DOMAIN}/assets/logo.png",
             "author": {"@type": "Person", "name": "Preston Yurt", "honorificSuffix": "DC", "jobTitle": "Doctor of Chiropractic", "url": f"{DOMAIN}/#about"},
             "publisher": {"@type": "Organization", "name": "For the One Chiropractic", "url": DOMAIN + "/", "logo": {"@type": "ImageObject", "url": f"{DOMAIN}/assets/logo.png"}}},
            {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Home", "item": DOMAIN + "/"},
                {"@type": "ListItem", "position": 2, "name": "Blog", "item": f"{DOMAIN}/blog/"},
                {"@type": "ListItem", "position": 3, "name": p["title"], "item": url}]},
        ]
        fq = faqs(p["body_md"])
        if fq:
            ld.append({"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
                {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in fq]})
        extra = f'<meta property="article:published_time" content="{p["date"]}">\n<meta name="author" content="{AUTHOR}">\n'
        d = OUT / "blog" / p["slug"]
        d.mkdir(parents=True, exist_ok=True)
        (d / "index.html").write_text(page(p["seo_title"], p["description"], url, body, sprite, footer_logo, "article", ld, extra), encoding="utf-8")

    # Blog home
    if live:
        listing = '<div class="post-list">' + "\n".join(card(p) for p in live) + "</div>"
    else:
        listing = """<div class="embed"><div><h2>Our first post is on the way</h2><p>Check back Monday, January 4 for the first article from Dr. Preston.</p></div></div>"""
    blog_body = f"""<main>
  <section class="page-head">
    <div class="container">
      <div class="crumbs"><a href="/">Home</a> / Blog</div>
      <span class="eyebrow">Blog</span>
      <h1>Notes from For the One</h1>
      <p>Weekly articles from Dr. Preston Yurt on mobile chiropractic, Torque Release Technique, pregnancy and family care, and workplace wellness in Fort Collins and northern Colorado.</p>
    </div>
    <svg class="arc" aria-hidden="true"><use href="#arc" width="100%" height="100%"/></svg>
  </section>
  <section class="section"><div class="container">{listing}</div></section>
</main>"""
    blog_ld = [{"@context": "https://schema.org", "@type": "Blog", "name": "For the One Chiropractic blog", "url": f"{DOMAIN}/blog/",
                "blogPost": [{"@type": "BlogPosting", "headline": p["title"], "url": f"{DOMAIN}/blog/{p['slug']}/", "datePublished": p["date"]} for p in live]}]
    (OUT / "blog").mkdir(exist_ok=True)
    (OUT / "blog" / "index.html").write_text(page(
        "Chiropractic Blog | Mobile Chiropractor in Fort Collins | For the One Chiropractic",
        "Weekly articles from Dr. Preston Yurt, a mobile and concierge chiropractor serving Fort Collins, Loveland, Windsor, Timnath and Wellington.",
        f"{DOMAIN}/blog/", blog_body, sprite, footer_logo, "website", blog_ld), encoding="utf-8")

    # RSS feed
    def rfc822(d):
        return datetime.datetime(d.year, d.month, d.day, 6, 0, tzinfo=TZ).strftime("%a, %d %b %Y %H:%M:%S %z")
    items = "".join(f"""<item><title>{html.escape(p['title'])}</title><link>{DOMAIN}/blog/{p['slug']}/</link><guid>{DOMAIN}/blog/{p['slug']}/</guid><pubDate>{rfc822(p['date_obj'])}</pubDate><description>{html.escape(p['description'])}</description></item>""" for p in live)
    (OUT / "blog" / "feed.xml").write_text(f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel><title>For the One Chiropractic blog</title><link>{DOMAIN}/blog/</link><description>Mobile chiropractic in Fort Collins and northern Colorado</description>{items}</channel></rss>
""", encoding="utf-8")

    # Sitemap + robots
    newest = live[0]["date"] if live else today.isoformat()
    urls = [(f"{DOMAIN}/", today.isoformat()), (f"{DOMAIN}/blog/", newest)] + [(f"{DOMAIN}/blog/{p['slug']}/", p.get("updated", p["date"])) for p in live]
    (OUT / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "".join(f"  <url><loc>{u}</loc><lastmod>{d}</lastmod></url>\n" for u, d in urls) + "</urlset>\n", encoding="utf-8")
    (OUT / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {DOMAIN}/sitemap.xml\n", encoding="utf-8")

    print(f"Built {len(live)} live post(s) of {len(posts)} (today in Denver: {today}).")
    for p in live:
        print(f"  {p['date']}  /blog/{p['slug']}/")
    future = [p for p in posts if p not in live]
    for p in future:
        print(f"  scheduled {p['date']}  /blog/{p['slug']}/")


if __name__ == "__main__":
    main()
