# Launch checklist for fortheonechiro.com

Status (Dec 21, 2026): everything is built and deployed on Netlify (project `fortheonechiro-website`), but the site is
**not launched yet**. Dr. Preston wants to launch in about a week, when he says so.

Ready now:
- Netlify project `fortheonechiro-website` (site id 3a39d82a-d5c7-468f-a438-5398bbf7ff54) publishes `public/` from `main`.
- fortheonechiro.com is already added in Netlify as the primary domain.
- Netlify visitor access is set to **Netlify team login for all deploys**, so only he can view it until launch.
- The weekly blog scheduled task starts Monday, Jan 4, 2027 (post 1 is already in `content/posts/`).

On launch day:
1. Squarespace (domains.squarespace.com → fortheonechiro.com → DNS → DNS Settings). Squarespace asks him to
   re-verify with Google before DNS changes; he must do that sign-in himself.
2. Delete the **Squarespace Defaults** preset (A records 198.185.159.144/145, 198.49.23.144/145, CNAME www →
   ext-sq.squarespace.com, HTTPS record). Keep **Squarespace Domain Connect** and every Google Workspace record
   (MX smtp.google.com, TXT spf, TXT google._domainkey).
3. Add custom records: `A  @  75.2.60.5` and `CNAME  www  fortheonechiro-website.netlify.app`.
4. Netlify: set visitor access to team login for **non-production** deploys only, so the live site is public.
5. Wait for DNS, then check Netlify → Domain management → HTTPS shows a certificate (click "Verify DNS configuration"
   if not) and that https://fortheonechiro.com, https://www.fortheonechiro.com and /blog/ load.
6. Suggest to him: add the site in Google Search Console and submit https://fortheonechiro.com/sitemap.xml, and put
   https://fortheonechiro.com on his Google Business Profile.
