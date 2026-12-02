# Frontend: Cloudflare Pages to Workers (2026-11-18)

- **Problem:** with Next.js 16.4.6 (needed for a critical advisory), the Pages preview answered 500 on every rendered page (`Cannot read properties of undefined (reading 'require')` while loading `app-page-turbo.runtime.prod.js`). OpenNext was already at its latest version (1.20.17), and the same bundle ran fine locally.
- **Decision:** deploy the frontend as a Worker (`event7-web`), the target OpenNext actually supports, and serve it on `event7.flux7.art`. The Pages project only redirects.
- **Why:** the same commit that fails on Pages answers 200 on Workers, with clean logs. The Pages path depended on copying `worker.js` to `_worker.js` and letting Pages rebundle it. The root cause inside Pages was not investigated further.
- **Where:** `frontend/wrangler.jsonc`, `frontend/open-next.config.ts`, `frontend/package.json` (`cf:*` scripts), `docs/CLOUDFLARE_DEPLOYMENT.md`.
- **Left open:** free plan CPU limit (10 ms; cold renders measured at 100 to 130 ms, warm at 7 to 22 ms), same exposure as on Pages.
