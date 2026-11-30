# thekeyschurch.site

Static frontend (`public/`) + Vercel serverless functions (`api/`).

- `GET/POST /api/join` — member signup, believer counter
- `GET/POST /api/testimonies` — public testimony wall

## Deploy
1. `npm i -g vercel` then `vercel` in this folder (or push to GitHub and import in Vercel).
2. Vercel dashboard → Storage → add **Upstash Redis** (Marketplace) and connect it to the project. It sets `KV_REST_API_URL` / `KV_REST_API_TOKEN`. Without it, data lives in memory and resets.
3. Project → Domains → add `thekeyschurch.site`, then set the DNS records Vercel shows at your registrar.
4. `vercel --prod`.

Local: `vercel dev`.
