---
description: The Compose public overlay is a legacy demo path that exposes the local development stack through Caddy; use the single-server or Kubernetes deployment instead.
---

# Compose public overlay (legacy)

!!! warning "Legacy path, not supported for production"
    The Compose public overlay runs the local development stack on a public
    server. It builds from source, keeps its secrets in `deploy/.env` (or a
    few of them in the bundled OpenBao, with `KIONGA_SECRETS=openbao`) and runs
    every data service with local defaults. To host Kionga for other people,
    use the [single-server deployment](operations/public-vm.md) or
    [Deploy on Kubernetes](operations/managed-kubernetes.md). See
    [Choose a deployment](operations/index.md) to compare them.

The overlay adds two things to the local stack in `deploy/compose.yaml`: a Caddy
TLS edge with automatic Let's Encrypt certificates, and Dex served at
`https://<domain>/dex` for single sign-on. Only Caddy publishes ports (80 and
443). Caddy routes `/dex/*` to Dex, `/langfuse/*` to the Langfuse UI and
everything else to the gateway.

`make -C deploy public-up` no longer starts this overlay: it runs the
single-server installer. The overlay starts only when you set
`KIONGA_LEGACY_PUBLIC_DEPLOY=1`, and the script prints a warning that it is not
the supported production path.

## If you already run the overlay

The overlay reads `deploy/.env`. It refuses to start until every setting in
[Compose public overlay](reference/configuration.md#compose-public-overlay) is
set and no credential equals a local default such as `kionga-local`. The start
script and a preflight service inside Compose run the same check, so starting
the overlay with `docker compose` directly fails the same way. Generate each
credential with `openssl rand -hex 24`; `deploy/.env.example` lists them.

`deploy/.env.example` sets `KIONGA_SECRETS=openbao` for new installs. The
overlay then takes the sign-in client secret, `KIONGA_LOCAL_PASSWORD`,
`KIONGA_CREDENTIAL_KEY`, `KIONGA_SANDBOX_TOKEN` and
`KIONGA_DESIGNER_RUNNER_TOKEN` from the bundled OpenBao, refuses them in `.env`,
and prints the bootstrap commands on the first start. A `.env` without the line
keeps every secret in `.env`, as before. See
[OpenBao on Compose and a single server](operations/secrets/compose-and-single-server.md).

!!! info "Available in a later release"
    `KIONGA_SECRETS` and the bundled OpenBao are not in deploy v0.2.1 or
    earlier.

If your overlay already ran with the default PostgreSQL password, the database
volume keeps that password. Change it before you set `POSTGRES_PASSWORD`:

```bash
docker compose -f deploy/compose.yaml -f deploy/compose.public.yaml exec postgres \
  psql -U kionga -c "ALTER ROLE kionga PASSWORD '<new password>'"
```

| Task | Command |
| --- | --- |
| Start or update after `make -C deploy workspace-pull` | `KIONGA_LEGACY_PUBLIC_DEPLOY=1 bash deploy/public-up.sh` |
| Follow the gateway logs | `docker compose -f deploy/compose.yaml -f deploy/compose.public.yaml logs -f gateway` |
| Stop (volumes are kept) | `docker compose -f deploy/compose.yaml -f deploy/compose.public.yaml down` |

Back up before you change anything, as described in
[Back up local data](operations/local.md#back-up-local-data); the overlay uses
the same volumes as the local stack.

## Move to a supported deployment

1. Choose the [single-server deployment](operations/public-vm.md) for one host,
   or [Kubernetes](operations/managed-kubernetes.md) for teams that need
   workspaces.
2. Provide the infrastructure the overlay bundled: an OIDC identity provider
   with an HTTPS issuer, PostgreSQL with TLS, and any ML engines your users
   need.
3. Plan how to move the data you want to keep. There is no automated
   migration from the overlay's PostgreSQL and object store volumes.
4. Follow the new deployment's guide, then stop the overlay.

## OpenFaaS functions on a VM (faasd)

Connecting faasd is described in
[Run locally: Connect OpenFaaS functions](operations/local.md#connect-openfaas-functions).
