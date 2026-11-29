---
icon: material/server-outline
description: Deploy the Kionga gateway behind Caddy on one Linux server from digest-pinned images, with configuration in JSON and secrets from the bundled OpenBao or files you deliver.
---

# Deploy on a single server

This guide shows you how to run the Kionga gateway (console and API) on one
Linux server with the single-server installer, `deploy/vm/up.py`. The installer
runs two containers from images pinned by digest: the gateway, and Caddy as the
TLS edge. Your identity provider, PostgreSQL and ML engines run elsewhere.

Use this deployment for a pilot or as a control plane in front of
infrastructure you already operate. It has no workload plane: it cannot
provision notebooks, IDE workspaces or deployed agents, and it has no gateway failover. For
those, see [Deploy on Kubernetes](managed-kubernetes.md).

Agent teams are an optional addition to this deployment. They add the designer runner, the
trace proxy and, if you enable them, code sandboxes under gVisor. See
[Enable sandboxes on a single server](sandboxes.md#enable-sandboxes-on-a-single-server).

## Before you begin

**Server**

- A maintained Linux host with Docker Engine, the Docker Compose plugin,
  Python 3 and Git. Make is optional.
- Inbound TCP 80 and 443 open to your users and to Let's Encrypt. Restrict SSH
  to administrators. Expose no other ports.
- Outbound HTTPS to `ghcr.io`, Let's Encrypt and your identity provider, and
  private network access to PostgreSQL and any engines you connect.
- An owner for patching, disk monitoring, backups and recovery.

**DNS**

- A public DNS name (for example `kionga.example.org`) that resolves to the
  server. Caddy requests the certificate for this name on first start.

**Identity provider and database**

- An OIDC identity provider with an HTTPS issuer. Register a client for Kionga
  with the callback `https://<your-domain>/auth/callback`.
- A PostgreSQL database the gateway can reach over TLS with certificate
  verification (`sslmode=verify-full`).

**Access**

- A GitHub account with access to the `ghcr.io/kiongahq` packages and a token
  with only the `read:packages` scope. Use a dedicated machine account.
- `sudo` on the server to create `/etc/kionga` and the secret directory.
- The image digests of the release you are deploying, for the gateway
  (`ghcr.io/kiongahq/gateway@sha256:...`) and for Caddy (`caddy@sha256:...`).

**Secrets**

Four values, never in Git, cloud-init user data, shell history or command
arguments. By default the bundled OpenBao holds them and its Agent writes each
one as a file. You can instead deliver the files yourself, from your own
secret manager or configuration management:

| File | Value | Requirement in production |
| --- | --- | --- |
| `DATABASE_URL` | PostgreSQL connection URI | `postgres://` or `postgresql://` with `sslmode=verify-full` |
| `OIDC_CLIENT_SECRET` | The identity provider's client secret | At least 24 characters, not a development value |
| `KIONGA_INTERNAL_TOKEN` | Shared token for platform services | At least 24 characters, not a development value; generate with `openssl rand -hex 24` |
| `KIONGA_CREDENTIAL_KEY` | Key that encrypts users' stored personal credentials | Base64 encoding of exactly 32 bytes; generate with `openssl rand -base64 32` |

Back up `KIONGA_CREDENTIAL_KEY` with your recovery plan. Replacing it makes
previously stored personal credentials unreadable.

!!! info "Available in a later release"
    The bundled OpenBao and the `secrets` block of `deployment.json` are not in
    deploy v0.2.1 or earlier. With deploy v0.2.1, deliver the files yourself as
    in step 5. A deployment file without a `secrets` block keeps delivering its
    own files after you upgrade.

## Install Kionga

1. **Get the deployment files.** The installer needs only the `deploy`
   repository; it never builds from source.

    ```bash
    mkdir ~/kionga && cd ~/kionga
    git clone https://github.com/kiongahq/deploy.git
    ```

    Run the remaining commands from `~/kionga`.

2. **Sign in to the registry.** The `ghcr.io/kiongahq` images are private. As
   the user that runs the installer, sign in once:

    ```bash
    echo "$GHCR_TOKEN" | docker login ghcr.io -u <github-user> --password-stdin
    ```

    Docker stores the credential in `~/.docker/config.json` (or
    `$DOCKER_CONFIG`, which the installer passes through). Rotate the token
    like any other secret.

3. **Write the deployment file.** Copy `deploy/vm/deployment.example.json` to
   `/etc/kionga/deployment.json` and replace every value:

    | Field | Value |
    | --- | --- |
    | `domain` | Your DNS name, without a scheme or port. Example domains are rejected. |
    | `acme_email` | Contact address for Let's Encrypt |
    | `gateway_image` | `ghcr.io/kiongahq/gateway@sha256:<digest>` |
    | `caddy_image` | `caddy@sha256:<digest>` |
    | `config_file` | Path of the application configuration, for example `/etc/kionga/config.json` |
    | `secrets_directory` | Directory that holds the four secret files, for example `/run/kionga/secrets` |
    | `secrets` | `{"provider": "openbao", ...}` (the example) for the bundled OpenBao, or `{"provider": "files"}` to deliver the files yourself. Without the block, you deliver the files. |
    | `agent_teams` | Optional, and off in the example. See [Sandboxes and gVisor](sandboxes.md#enable-sandboxes-on-a-single-server). |

    The installer rejects image references that are not pinned by a SHA-256
    digest.

4. **Write the application configuration.** Copy
   `deploy/vm/config.example.json` to the `config_file` path and set your
   values. Every value must be a JSON string.

    - `KIONGA_ALLOWED_ORIGIN`: `https://<your-domain>`. It must match
      `domain`.
    - `OIDC_ISSUER`, `OIDC_JWKS_URL`, `OIDC_AUTH_URL`, `OIDC_TOKEN_URL`: your
      identity provider's HTTPS endpoints.
    - `OIDC_CLIENT_ID` and `OIDC_AUDIENCE`: the client you registered.
    - `OIDC_REDIRECT_URL`: `https://<your-domain>/auth/callback`.
    - Optional engine addresses, such as `MLFLOW_URL`, `PREFECT_API_URL` and
      `KAFKA_REST_URL`.

    Do not put secrets in this file. The gateway refuses to start if a key is
    a secret name, ends in `_FILE`, or contains `PASSWORD`, `SECRET`, `TOKEN`
    (other than `OIDC_TOKEN_URL`) or `API_KEY`.

5. **Store the secrets.** With the bundled OpenBao (the example's
   `"provider": "openbao"`), follow steps 2 to 5 of
   [Set up OpenBao on a single server](secrets/compose-and-single-server.md#set-up-openbao-on-a-single-server):
   create the directories, start OpenBao, initialize it and write the four
   values. The Agent then writes the files with the right owner and mode, and
   you can skip the rest of this step.

    With `"provider": "files"`, have your secret agent write the four files
    from [Before you begin](#before-you-begin) into `secrets_directory`, one
    value per file, named exactly as in the table. The installer requires each
    file to be non-empty, readable by the deploying user and not
    world-accessible.

    On a standard Docker host that runs as root, make the files owned by root with
    group `65532` (the gateway's user and group), mode `0640`, in a directory
    with mode `0750`:

    ```bash
    sudo chown -R root:65532 /run/kionga/secrets
    sudo chmod 0750 /run/kionga/secrets
    sudo chmod 0640 /run/kionga/secrets/*
    ```

    Rootless Docker or user-namespace remapping needs the matching mapped
    ownership instead. `/run` is cleared at reboot, so configure your secret
    agent to write the files again before Docker starts the containers.

6. **Validate the inputs.**

    ```bash
    python3 deploy/vm/up.py /etc/kionga/deployment.json --validate-only
    ```

    Expected output:

    ```text
    VM deployment inputs and Compose configuration validated
    ```

    Validation checks the deployment file, the configuration origin, the secret
    files and the Compose configuration. With OpenBao, the output adds
    `; the secret files are checked when OpenBao has rendered them`, because the
    files do not exist yet. It does not check credentials, the database or your
    identity provider.

7. **Start Kionga.**

    ```bash
    make -C deploy public-up DEPLOYMENT=/etc/kionga/deployment.json
    ```

    Without Make, run `bash deploy/public-up.sh /etc/kionga/deployment.json`.
    With OpenBao, the installer first waits for the Agent to write the secret
    files and checks them. It then pulls the pinned images, recreates the
    platform containers and polls
    `https://<your-domain>/api/v1/ready` (60 attempts, 3 seconds apart). When
    the gateway answers, it prints:

    ```text
    Kionga is ready at https://<your-domain>
    ```

## Verify

1. Check readiness from outside the server:

    ```bash
    curl -s https://<your-domain>/api/v1/ready   # {"status":"ready"}
    ```

    The gateway reports ready when it can reach PostgreSQL.

2. Open `https://<your-domain>`, sign in through your identity provider and
   select **Log out** in the console header.

3. Check that anonymous API access is denied:

    ```bash
    curl -s -o /dev/null -w '%{http_code}\n' https://<your-domain>/api/v1/projects   # 401
    ```

4. Inspect the containers if something fails:

    ```bash
    docker compose -p kionga-public ps
    docker compose -p kionga-public logs --tail 100 gateway
    ```

Readiness is not acceptance. Before you admit users, complete the
[production readiness checklist](production-operations.md#acceptance-checklist).

## Optional: add a break-glass administrator

By default the server accepts only single sign-on. To keep a local `admin`
account for when the identity provider is unavailable:

1. Add `"KIONGA_LOCAL_LOGIN": "true"` to the application configuration.
2. Deliver the password as a fifth secret file, `KIONGA_LOCAL_PASSWORD`, in
   `secrets_directory`. The OpenBao Agent writes only the standard files, so
   deliver this one yourself, also with OpenBao, and write it again after a
   reboot empties `/run`. In
   production the gateway refuses to start unless the password has at least
   16 characters and contains none of `local`, `change-me` or `password`.
3. The installer mounts only the four standard secrets. Add the file to the
   gateway's `secrets` list in `deploy/vm/compose.yaml`, with a matching entry
   under the top-level `secrets` key, and set
   `KIONGA_LOCAL_PASSWORD_FILE: /run/secrets/KIONGA_LOCAL_PASSWORD` in the
   gateway's `environment`.
4. Run the start command again.

Connect optional engines that need credentials (for example `MLFLOW_TOKEN` or
`KAFKA_REST_TOKEN`) the same way: mount the secret file and set the matching
`NAME_FILE` variable.

## Upgrade and roll back

**Upgrade.** Replace the image digests in `deployment.json` with the reviewed
digests of the new release, then run the start command again. The installer
always recreates the containers, so it also picks up replaced secret files.
Expect a short outage: there is one gateway.

**Rotate secrets.** With OpenBao, write the new value with
`openbao-bootstrap.sh seed`, as in [Seed and rotate secrets](secrets/rotate.md).
With files, have your secret agent write the new file contents. Then run the
start command again: the gateway reads secret files only at startup.
When you rotate `KIONGA_INTERNAL_TOKEN`, update every service that uses it at
the same time.

**Roll back.** Restore the previous digests and configuration, then run the
start command again. Rollback does not undo database migrations or restore
earlier secret values. Back up PostgreSQL before every upgrade.

**Restart the host.** OpenBao starts sealed after a reboot or a restart of its
container. [Unseal it](secrets/unseal.md), then run the start command again.

**Stop.** Stop the containers without deleting the certificate volumes:

```bash
make -C deploy public-down DEPLOYMENT=/etc/kionga/deployment.json
```

`python3 deploy/vm/up.py /etc/kionga/deployment.json --stop` does the same.
Never use `docker compose down -v` to upgrade or troubleshoot: it deletes
Caddy's certificate data.

## Troubleshooting

The installer prints `Deployment failed: <reason>` and stops before it starts
anything. The gateway messages are in
[Troubleshooting](troubleshooting.md#the-gateway-exits-at-startup-with-a-configuration-error).

| Symptom | Cause | Fix |
| --- | --- | --- |
| `Deployment failed: ... must be pinned to a verified SHA256 image digest` | `gateway_image` or `caddy_image` in `deployment.json` uses a tag | Use `repository@sha256:<64 hex characters>` for both |
| `Deployment failed: config public origin must match the deployment domain` | `KIONGA_ALLOWED_ORIGIN` is not exactly `https://` followed by `domain` | Make them match, with no trailing slash or port |
| `Deployment failed: missing or empty secret file`, `must not be world-accessible` or `deploy user cannot read secret file` | One of the four secret files is missing, empty, readable by everyone, or unreadable by the installing user | Write the file again, then set ownership and modes as in step 5. Never print secret contents while you diagnose this |
| `Deployment failed: OpenBao is not ready (...). The platform was not started or changed.` | OpenBao is new, sealed after a restart, or has no Agent login | Run the commands it prints. See [OpenBao on Compose and a single server](secrets/compose-and-single-server.md#troubleshooting) |
| `Deployment failed: the OpenBao Agent did not render: <names>` | A value is missing in OpenBao | Write it with `openbao-bootstrap.sh seed --compose kionga-public`, then run the start command again |
| `Could not pull the pinned images` | The `ghcr.io/kiongahq` images are private, the digest is wrong, or the server cannot reach the registry | Sign in again as the installing user (step 2), then check the digests and outbound HTTPS |
| `Readiness failed; check DNS, TLS, secrets, database and container logs` | `https://<your-domain>/api/v1/ready` never answered `200`: DNS does not point at the server, ports 80 and 443 are blocked so Caddy cannot get a certificate, the gateway exited at startup, or PostgreSQL is unreachable | Read the gateway and Caddy logs with the commands in [Verify](#verify). The installer does not roll back data |
| `/api/v1/ready` answers `503` with code `not_ready` and `Database is unavailable` | The gateway cannot reach PostgreSQL within 2 seconds | Check `DATABASE_URL`, the database's network rules and its certificate |

## Related pages

- [Production readiness](production-operations.md): monitoring, backups and the
  acceptance checklist.
- [Single sign-on](single-sign-on.md): map identity provider groups to Kionga
  roles.
- [Troubleshooting](troubleshooting.md#single-server): installer and gateway
  startup errors.
- [Deploy on Kubernetes](managed-kubernetes.md) when you need notebooks, IDE
  workspaces or agents.
- [Sandboxes and gVisor](sandboxes.md#enable-sandboxes-on-a-single-server):
  agent teams on a single server.
- [OpenBao on Compose and a single server](secrets/compose-and-single-server.md)
- [Docker Compose secrets](https://docs.docker.com/compose/how-tos/use-secrets/)
- [Caddy automatic HTTPS](https://caddyserver.com/docs/automatic-https)
