# event7 — Cloudflare Workers Deployment Guide

> Deploy the Next.js frontend on Cloudflare Workers via OpenNext.
>
> **Status:** Production (https://event7.flux7.art, Worker `event7-web`)
> **Last updated:** 18 novembre 2026

---

## Architecture

```
Cloudflare Worker event7-web (frontend, event7.flux7.art)
    | NEXT_PUBLIC_API_URL
Railway (backend FastAPI)
    | NEXT_PUBLIC_SUPABASE_URL
Supabase Cloud (Auth)
```

`@opennextjs/cloudflare` turns the Next.js build into a Worker (`.open-next/worker.js`,
SSR + middleware) plus static assets (`.open-next/assets`, served by the `ASSETS` binding).

The frontend ran on Cloudflare Pages until November 2026. OpenNext targets Workers; the
Pages setup relied on copying `worker.js` to `_worker.js`, and broke at runtime with
Next.js 16.4 (see `docs/decisions/2026-11-18-frontend-pages-to-workers.md`).

---

## Files

| File | Role |
|------|------|
| `frontend/wrangler.jsonc` | Worker name, entry point, assets binding, custom domain |
| `frontend/open-next.config.ts` | OpenNext config: prerendered pages read from static assets, no KV |
| `frontend/package.json` | `cf:build`, `cf:preview`, `cf:deploy` scripts |

There is no ISR or revalidation in the app, so no cache namespace is needed. In
`wrangler dev`, the read-only cache logs `Failed to set to read-only cache`: harmless,
absent from production logs.

---

## Build variables

`NEXT_PUBLIC_*` are inlined by `next build`. They are **build** variables, not runtime
variables: set them in the Worker's dashboard (Settings > Build > Variables), not in
`wrangler.jsonc`.

- `NEXT_PUBLIC_SUPABASE_URL` → Supabase project URL
- `NEXT_PUBLIC_SUPABASE_ANON_KEY` → anon key (`eyJ...`)
- `NEXT_PUBLIC_API_URL` → backend URL (also baked into the `/api/v1/*` rewrite)

Without them the build would still succeed, and `middleware.ts` would then skip auth
(self-hosted mode): a public site with no login page. `npm run cf:build` therefore runs
`scripts/check-deploy-env.mjs` first and fails if one is missing or points at localhost.
CI sets `ALLOW_UNCONFIGURED_BUILD=1` because it never deploys the bundle.

After the first deployment from a new build setup, check that `/` redirects to `/login`.

---

## Deploy

### Git (Workers Builds)

Connect the repository to the Worker (Settings > Build):

- Root directory: `frontend`
- Build command: `npm run cf:build`
- Deploy command: `npx wrangler deploy`

Push to `main` → build and deploy.

The lockfile must be written by the npm that `npm ci` runs in the build (npm 10):
after a dependency change, `npx npm@10.9.2 install --package-lock-only`.

### Manual

A local build reads `.env.local`, which points at a local backend. Export the
production values first:

```bash
cd frontend
export NEXT_PUBLIC_SUPABASE_URL=... NEXT_PUBLIC_SUPABASE_ANON_KEY=... NEXT_PUBLIC_API_URL=...
npm run cf:deploy
```

### Local preview

```bash
npm run cf:preview     # builds, then serves the Worker with workerd
```

---

## After a change of address

- Supabase Auth: Site URL and Redirect URLs.
- Backend `CORS_ORIGINS`.
- `frontend/src/app/sitemap.ts` and `robots.ts`.

---

## Frontend standalone mode (Docker)

For self-hosted Docker deployment, Next.js standalone mode is injected via `sed` in the Dockerfile — `next.config.ts` stays unchanged for Cloudflare compatibility.

```dockerfile
# In frontend/Dockerfile
RUN sed -i 's/};/output: "standalone",};/' next.config.ts
```

---

## Troubleshooting

| Problem | Cause | Solution |
|---------|-------|---------|
| 500 on every rendered page, `Cannot read properties of undefined (reading 'require')` | Bundle deployed through Pages (`_worker.js`) | Deploy as a Worker (`wrangler deploy`) |
| App calls `localhost:8000` in production | Built with `.env.local` | Build with the production `NEXT_PUBLIC_*` |
| `npm ci` fails in the build | Lockfile written by npm 11 | Regenerate with npm 10 |
| Error 1102 (exceeded resources) | Free plan: 10 ms CPU per request; a cold render takes ~100 ms | Workers Paid, or accept occasional failures |
| `Can't resolve 'tailwindcss'` | Resolver climbs to parent dir | `turbopack.root: import.meta.dirname` in next.config.ts |
| Font not applied | `variable` on body instead of html | `className={font.variable}` on `<html>` |
| Git embedded repository | `frontend/.git` created by shadcn init | `rm -rf frontend/.git` |

---


## Auth flow

```
Request → middleware.ts → updateSession()
  ├── Valid session + dashboard route → pass through
  ├── Valid session + auth route → redirect /
  ├── No session + dashboard route → redirect /login
  └── No session + auth route → pass through
```

When Supabase env vars are not set, middleware bypasses auth entirely (self-hosted mode).

---

## API routing

| Mode | Mechanism |
|------|-----------|
| Dev | `next.config.ts` rewrites `/api/v1/*` → `http://localhost:8000/api/v1/*` |
| Prod | `NEXT_PUBLIC_API_URL` points directly to Railway backend |

The `ApiClient` (`lib/api/client.ts`) auto-injects Supabase Bearer token when available.
