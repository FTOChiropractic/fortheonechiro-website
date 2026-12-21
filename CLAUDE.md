# fortheonechiro.com

Website for For the One Chiropractic (Dr. Preston Yurt, DC), a mobile chiropractic practice in Fort Collins, CO.
Hosted on Netlify, which publishes `public/` from `main`.

- `site/index.html` — the main one-page site (edit this, not `public/index.html`). `site/media/` holds its photos/video.
- `content/posts/*.md` — blog posts. A post goes live once its `date` has arrived (America/Denver).
- `scripts/build.py` — rebuilds `public/` (blog pages, blog index, RSS, sitemap, robots, shared CSS and logo). Run it
  after any change and commit `public/` with your change.
- `BLOG_GUIDE.md` — voice, setup, health-claim rules, topic plan and the weekly publishing steps. Follow it for every post.
- `LAUNCH.md` — launch status and the steps to point fortheonechiro.com at Netlify. Read it before any domain or launch work.
