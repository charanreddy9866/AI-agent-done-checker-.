# Deployment

The Docker image runs on any host that offers containers, https and PostgreSQL. It applies database migrations when it starts.

## Render

[render.yaml](../render.yaml) describes the web service and the database.

1. Sign in at <https://dashboard.render.com> with the GitHub account that can read this repository.
2. Select **New**, then **Blueprint**, and choose this repository.
3. Enter an email address for `BOOTSTRAP_ADMIN_EMAIL` and apply the Blueprint.
4. Find the generated `BOOTSTRAP_ADMIN_PASSWORD` under **Environment** of the web service, and sign in with it.

Render deploys a new commit only after its CI checks pass.

Check the current limits of the free plans before you rely on them. Free web services stop when idle, so the first request takes longer. Free databases expire. For lasting data, set `DATABASE_URL` to a paid database or another provider.

## Another host

Build the image from the `Dockerfile`, then set `DATABASE_URL` and, for the first start, the two `BOOTSTRAP_ADMIN_` variables. The server listens on `PORT` (8000 by default) and needs https in front of it, because the session cookie is only sent over https.

Use `/health` to check the process and `/health/ready` to also check the database.

## Client addresses

Behind a proxy, all visitors share one address, and so one limit for sign-ins, until `TRUSTED_PROXY_HOPS` is right. `render.yaml` sets it for Render.

For another host, open the site in a browser and find that request in the server log. Its `forwarded` field is the number of addresses that the proxies added. Use that number. A higher one would let visitors fake their address.

## After a deployment

1. `/health/ready` answers with `"database": "ok"`.
2. You can sign in, create a task and run a verification.
3. The browser console shows no errors.
