# Cloud deployment and first launch — owner UI only

Status: deployment has not been performed. This document is an engineering runbook, not a request for the owner to perform command-line work.

## Security prerequisite

The Worker rejects every API request unless it receives a valid Cloudflare Access JWT. It verifies the JWT signature, issuer, audience and expiry against the Access certificate endpoint. Static PWA files contain no customer data or secrets.

Before the app can be used:
1. Create the Cloudflare account and enable Workers, Pages/Assets, D1 and Workers AI on the Free plan.
2. Create a D1 database named vitrin-ai and record its database ID.
3. Deploy the Worker to its workers.dev URL, then enable Cloudflare Access for that Worker from Workers & Pages > select Worker > Access (or Settings > Domains & Routes for the workers.dev URL). Cloudflare supports one-click Access protection for workers.dev; configure an allow policy for the owner's chosen email address. Use an allow policy for the owner's chosen email address and email one-time PIN or another secure identity provider. Do not allow public access.
4. Set CF_ACCESS_TEAM_DOMAIN and CF_ACCESS_AUD to the exact values from the Access setup. The Worker verifies the signed JWT; merely adding a header is not sufficient.
5. Apply migrations/0001_init.sql to the D1 database.
6. Deploy the Worker and static assets.
7. Verify an unauthenticated API request returns 401 and an authenticated owner request succeeds.
8. Verify the owner can open the app and use it without visiting Cloudflare dashboards again.

## Important deployment limitation

The project team cannot create resources inside the owner's Cloudflare account without an explicit account authorization flow. No Cloudflare credentials, API tokens, Access secrets, or passwords should be sent in chat or committed to Git. The eventual first-run experience should guide this one-time authorization; after deployment, normal work must stay inside the Vitrin UI.

## Free-tier safety

- Do not enable a paid plan.
- Do not configure paid fallback providers.
- Set spend limits to zero/disabled where available.
- If a free quota is exhausted, queue safe work and show a clear warning in Vitrin; never silently upgrade or incur charges.
- Free-tier access is not an uptime guarantee.

## Eitaa

Do not configure a live Eitaa token or enable sending in this first deployment. The integration must be tested separately with the owner's own channel/account, correct permissions, recipient consent and an explicit approval flow.
