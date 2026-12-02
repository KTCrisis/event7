// Guard for the Cloudflare build (npm run cf:build).
//
// NEXT_PUBLIC_* are inlined by `next build`. Without them the build still
// succeeds, but middleware.ts then skips auth (self-hosted mode) and the app
// calls localhost:8000: a public deployment with no login page.
// This script makes that build fail instead.
//
// It reads process.env only, on purpose: .env.local points at a local backend
// and must not be what gets deployed.
//
// CI builds the bundle without deploying it: ALLOW_UNCONFIGURED_BUILD=1 skips the check.

const required = [
  "NEXT_PUBLIC_SUPABASE_URL",
  "NEXT_PUBLIC_SUPABASE_ANON_KEY",
  "NEXT_PUBLIC_API_URL",
];

if (process.env.ALLOW_UNCONFIGURED_BUILD === "1") {
  console.log("check-deploy-env: skipped (ALLOW_UNCONFIGURED_BUILD=1), bundle not deployable");
  process.exit(0);
}

const problems = [];
for (const name of required) {
  if (!process.env[name]) problems.push(`${name} is not set`);
}
for (const name of ["NEXT_PUBLIC_SUPABASE_URL", "NEXT_PUBLIC_API_URL"]) {
  const value = process.env[name];
  if (value && !/^https:\/\/(?!localhost|127\.)/.test(value)) {
    problems.push(`${name} must be a public https URL (got ${value})`);
  }
}

if (problems.length > 0) {
  console.error("check-deploy-env: refusing to build a deployable bundle");
  for (const p of problems) console.error(`  - ${p}`);
  console.error("Set them as BUILD variables of the Worker, or export them before a manual deploy.");
  process.exit(1);
}
console.log("check-deploy-env: ok");
