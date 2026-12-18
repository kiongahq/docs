---
icon: material/lifebuoy
description: Symptoms, causes and fixes for common problems with the local stack, the single-server deployment and Kubernetes deployments of Kionga.
---

# Troubleshooting

Find the symptom you see, then follow the fix. Entries are grouped by
deployment: [local stack](#local-stack), [single server](#single-server) and
[Kubernetes](#kubernetes). Problems with OpenBao and secret delivery are in
[Secrets and OpenBao](#secrets-and-openbao).

## Before you begin

- Know which deployment you run: the local stack, a single server or
  Kubernetes. Each has its own commands below.
- Have shell access to the machine that runs the stack or the server, or a
  `kubectl` context for the cluster. On Kubernetes, you also need access to the
  release namespace, `kionga-system` by default.
- Have the failing command or the page that shows the problem open, so you can
  match its exact message with an entry.

## First checks

For the local stack, start with the state of every service, the logs of the
one that fails and the end-to-end smoke test:

```bash
make -C deploy local-status
docker compose -f deploy/compose.yaml logs --tail 100 <service>
make -C deploy smoke
```

For a single server, check the containers and gateway logs:

```bash
docker compose -p kionga-public ps
docker compose -p kionga-public logs --tail 100 gateway
```

For Kubernetes, check pods and events in the release namespace:

```bash
kubectl --context CONTEXT -n kionga-system get pods
kubectl --context CONTEXT -n kionga-system get events --sort-by=.lastTimestamp
```

## Local stack

### Image download ends with `EOF`

**Cause.** A registry or CDN ended an image transfer early. This is a network
problem, not a Kionga configuration error. `make -C deploy local-up` already
limits downloads to two at a time and retries four times.

**Fix.** Run `make -C deploy local-up` again; Docker keeps completed layers. On
a slow or unstable connection, lower the concurrency or raise the retries:

```bash
COMPOSE_PARALLEL_LIMIT=1 KIONGA_START_RETRIES=6 make -C deploy local-up
```

If a failure persists, the command prints the service state and recent
startup logs.

### Startup says a port is in use

**Symptom.** `make -C deploy local-up` stops with
`Kionga startup failed: <service> port <port> is in use and <VARIABLE>=<port>
was set for this command`, or with `<service> port <port> and every fallback
are occupied; set <VARIABLE> to a free port.`

**Cause.** A busy default port moves automatically to default + 10000 (5432
becomes 15432). The command stops instead when you set the port yourself, or
when the fallback ports are taken. A native PostgreSQL or Redis is the
usual cause.

**Fix.** Find the process that owns the port, then stop it or choose another
port:

```bash
lsof -nP -iTCP:8080 -sTCP:LISTEN
echo "GATEWAY_PORT=18080" >> deploy/.env
make -C deploy local-up
```

Tools on your machine that connect to `localhost:5432` reach the native server,
not Kionga's PostgreSQL; use the port `local-up` printed. See
[Change ports](local.md#changing-ports).

### Other machines cannot reach the stack

**Symptom.** "Connection refused" from another machine, while the stack works
locally.

**Cause.** Every published port binds to `127.0.0.1` by default.

**Fix.** Confirm the binding, then, on a trusted network only, widen it:

```bash
docker compose -f deploy/compose.yaml port gateway 8080   # 127.0.0.1:8080
echo "KIONGA_BIND_ADDRESS=0.0.0.0" >> deploy/.env
make -C deploy local-up
```

This also exposes the data services with their development credentials. For
single sign-on from another machine, also set `KIONGA_GATEWAY_URL` and
`DEX_ISSUER`; see [Network exposure](local.md#network-exposure). Jupyter
always stays on `127.0.0.1`; open it through the console.

### Services start again after Docker restarts

**Cause.** Long-running services use the restart policy `unless-stopped`, so a
Docker restart or a reboot brings them back.

**Fix.** Stop the stack with `make -C deploy local-down` when you want it to
stay down.

### A connection on the Platform page shows `unhealthy`

**Cause.** The gateway checks connections from inside its container, so
`localhost` there is the gateway itself.

**Fix.** Use in-stack host names, such as `http://mlflow:5000/health`. To see
what the check sees, probe from a throwaway container on the stack's network
(the gateway image has no shell):

```bash
docker run --rm --network kionga_default curlimages/curl:8.10.1 -fsS http://mlflow:5000/health
```

See [Service endpoints](../reference/service-endpoints.md) for the right
addresses.

### An address works in the console but not from your machine (or the reverse)

**Cause.** Inside the stack, services use service names
(`http://objectstore:9000`). From your machine, you use `localhost` and the
published port (`http://localhost:9000`).

**Fix.** Use the address for where the client runs; see
[Service endpoints](../reference/service-endpoints.md).

### MLflow returns 403 "Invalid Host header"

**Cause.** MLflow accepts only the host names in `MLFLOW_SERVER_ALLOWED_HOSTS`
(in `deploy/compose.yaml`): `mlflow` and `mlflow:5000` inside the stack, and
`localhost` or `127.0.0.1` on any port from this machine. Opening it by
another name or IP address, for example after you set `KIONGA_BIND_ADDRESS`,
is rejected.

**Fix.** Add the name to the list and recreate MLflow:

```bash
docker compose -f deploy/compose.yaml up -d mlflow
```

### A model fails to deploy or the endpoint does not serve

**Cause.** Usually training-serving skew: the model was trained with different
library versions than the serving image. The trainer, the serving image and
the workbench must use [matching MLflow and scikit-learn versions](../guides/models-serving.md#avoid-training-serving-skew).
Check the actual image digests against your release.

**Fix.** Check the logs:

```bash
docker compose -f deploy/compose.yaml logs serving-manager
docker compose -f deploy/compose.yaml logs mlflow
```

If you change a pin, change it in `pipeline-runner/requirements.txt`,
`deploy/mlflow/Dockerfile` (`ARG MLFLOW_VERSION`) and
`workspace/jupyter/Dockerfile`, then run `make -C deploy local-up`.

### The serving manager reports "permission denied" on the Docker socket

**Cause.** The serving manager starts model containers through the Docker
socket. It runs as `user: "0:0"` with `/var/run/docker.sock` mounted.

**Fix.** If you changed `deploy/compose.yaml`, restore both settings. On Docker
Desktop, make sure the socket path exists on the host.

### Prefect returns 404 when a flow run is created

**Cause.** `PREFECT_API_URL` was changed to an address without the `/api`
suffix.

**Fix.** Keep the suffix, for example `http://prefect-server:4200/api`. The
gateway handles the prefix for you.

### Agent replies start with `[mock]`

**Cause.** The default LLM backend is `mock`, so the stack runs without API
keys.

**Fix.** Set `KIONGA_LLM_BACKEND`, `KIONGA_LLM_MODEL` and the provider key in
`deploy/.env`, then recreate the agent runtime:

```bash
docker compose -f deploy/compose.yaml up -d agent-runtime
```

See [Agents](../guides/agents.md#using-a-real-llm).

### Real-time statistics stay empty

**Cause.** The processor is still starting, or events went to the wrong topic.

**Fix.**

- Give the processor about 10 seconds after a restart.
- Check that it is consuming:
  `docker compose -f deploy/compose.yaml logs realtime-processor` shows
  `realtime processor consuming [...]`.
- Produce events onto the input topic, not the output topic:
  `python -m realtime.produce --demo fraud --count 5`.

### The first build runs out of disk space

**Symptom.** The build fails with
`You don't have enough free space in /var/cache/apt/archives`.

**Cause.** The Jupyter and ML images install large system and Python
dependencies. A cold build needs 25 to 35 GB of Docker storage.

**Fix.** Inspect the Docker disk usage, remove only stale build cache and start
again:

```bash
docker system df
docker builder prune --force
make -C deploy local-up
```

Do not run `docker volume prune` or `docker compose down -v` to free space: both
delete databases, artifacts and workspace files. To start over on purpose,
[back up local data](local.md#back-up-local-data) first and follow
[Reset the stack](local.md#reset-the-stack).

### Services are killed for memory or the stack is slow

**Cause.** The stack runs 22 services and one-shot jobs, and the first build
compiles several images in parallel.

**Fix.** Give Docker at least 8 GB of memory (Docker Desktop: **Settings** >
**Resources**). If Docker Desktop crashes, start it again (`open -a Docker` on
macOS), wait for the daemon, then run `make -C deploy local-up`.

### Sign-in says "Too many failed attempts for this account"

**Cause.** The gateway throttles local sign-in per account. After 5 failed
attempts, each further attempt waits a doubling delay (1, 2, 4 seconds and so
on, up to 60 seconds).

**Fix.** Wait a minute and use the correct password. Failures are forgotten
15 minutes after the latest one, or after a successful sign-in. With
PostgreSQL, all gateway replicas share one count, and a gateway restart doesn't
reset it.

!!! info "Available in a later release"
    The shared count is not in platform v0.2.3 or earlier. In those versions,
    each gateway replica keeps its own count, and a gateway restart forgets
    it.

### The stack is broken after an update

**Cause.** After `make -C deploy workspace-pull`, images are usually stale or a
service did not start in the right order. Your data is rarely the problem.

**Fix.** Work through these steps in order. None of them deletes data.

1. See which services are unhealthy or exited, and why:

    ```bash
    make -C deploy local-status
    make -C deploy local-logs
    ```

2. Rebuild the images whose sources changed and resume the stack:

    ```bash
    make -C deploy local-build-up
    ```

3. Rebuild every image from scratch, then start:

    ```bash
    make -C deploy local-rebuild
    ```

4. Run the gateway's database migrations again. The gateway applies them when
   it starts, so recreate it and read its log:

    ```bash
    bash deploy/scripts/container.sh compose -f deploy/compose.yaml up -d --force-recreate gateway
    bash deploy/scripts/container.sh compose -f deploy/compose.yaml logs --tail 50 gateway
    ```

5. Check the whole platform: `make -C deploy smoke`.

If a failure remains, note the failing service and its log before you change
anything else.

!!! danger "Reset only as a last resort"
    A reset permanently deletes every project, model, notebook and artifact.
    Before it, [back up local data](local.md#back-up-local-data) and check the
    backup. Then follow [Reset the stack](local.md#reset-the-stack), which also
    explains how to restore. The single-server deployment never uses a reset for
    troubleshooting; see [Single server](public-vm.md).

## Single server

### `Deployment failed: ... must be pinned to a verified SHA256 image digest`

**Cause.** `gateway_image` or `caddy_image` in `deployment.json` uses a tag
instead of a digest.

**Fix.** Use `repository@sha256:<64 hex characters>` for both.

### `Deployment failed: config public origin must match the deployment domain`

**Cause.** `KIONGA_ALLOWED_ORIGIN` in the application configuration is not
exactly `https://` followed by `domain`.

**Fix.** Make them match, with no trailing slash or port.

### `Deployment failed: missing or empty secret file`, `must not be world-accessible` or `deploy user cannot read secret file`

**Cause.** One of the four secret files in `secrets_directory` is missing,
empty, readable by everyone, or unreadable by the user running the installer.

**Fix.** Have your secret agent write the file, then set ownership and modes
as in [Deliver the secret files](public-vm.md#install-kionga). Never print secret
contents while you diagnose this.

### `Could not pull the pinned images`

**Cause.** The `ghcr.io/kiongahq` images are private, the digest is wrong, or
the server cannot reach the registry.

**Fix.** As the user running the installer, sign in with a token that has
`read:packages`, then check the digests and outbound HTTPS:

```bash
echo "$GHCR_TOKEN" | docker login ghcr.io -u <github-user> --password-stdin
```

### `Readiness failed; check DNS, TLS, secrets, database and container logs`

**Cause.** The installer started the containers, but
`https://<domain>/api/v1/ready` never answered `200`. Common causes: DNS does
not point at the server, ports 80 and 443 are blocked so Caddy cannot get a
certificate, the gateway exited at startup, or PostgreSQL is unreachable.

**Fix.** Check the gateway and Caddy logs:

```bash
docker compose -p kionga-public logs --tail 100 gateway
docker compose -p kionga-public logs --tail 100 caddy
```

Then look up the gateway message below. The installer does not roll back data.

### The gateway exits at startup with a configuration error

| Message | Fix |
| --- | --- |
| `production requires <NAME>` | Set the missing value in the configuration file or as a secret file |
| `production requires an HTTPS URL for <NAME>` | Use an `https://` URL without credentials |
| `OIDC_REDIRECT_URL must match the public origin and /auth/callback` | Set it to `https://<domain>/auth/callback` |
| `production DATABASE_URL must use PostgreSQL with sslmode=verify-full` | Add `sslmode=verify-full` to the URI and make sure the server certificate verifies |
| `production <NAME> must be a strong non-development credential` | Use at least 24 random characters without `local` or `change-me` |
| `production KIONGA_LOCAL_PASSWORD (break-glass sign-in) must be at least 16 characters and not a development default` | Use a longer password without `local`, `change-me` or `password`, or turn off `KIONGA_LOCAL_LOGIN` |
| `KIONGA_CREDENTIAL_KEY must encode 32 bytes` | Generate it with `openssl rand -base64 32` |
| `config key <NAME> is invalid or must be supplied separately as a secret` | Move the value out of the JSON file into a secret file |
| `KIONGA_CONFIG_FILE must be a JSON object of string values` | Quote every value, including `true`, `false` and numbers |
| `set only one of <NAME> and <NAME>_FILE` | Remove the environment variable or the file reference |
| `<NAME>_FILE is empty` | Write the value into the file |
| `KIONGA_KEY_PROVIDER must be static or openbao` | Set `static` (the default) or `openbao` |
| `production KIONGA_KEY_PROVIDER=openbao requires <NAME>` | Set `OPENBAO_ADDR`, `OPENBAO_TRANSIT_KEY` and `OPENBAO_AUTH_ROLE`; the chart does this with `secretStore.openbao.transit.enabled` |
| `production KIONGA_KEY_PROVIDER=openbao requires KIONGA_SIGNING_KEY: ...` | Deliver `KIONGA_SIGNING_KEY`; see [Keep the credential key in OpenBao transit](secrets/credential-key.md) |
| `production KIONGA_SIGNING_KEY must be at least 32 characters and not a development default` | Generate a new one with `--rotate gateway/KIONGA_SIGNING_KEY=base64:32` |

The same messages apply to the gateway on Kubernetes.

The key provider messages come from a later platform release; platform v0.2.2
and earlier do not have `KIONGA_KEY_PROVIDER`.

## Kubernetes

### Helm rendering fails with a values error

**Cause.** The chart refuses unsafe values. Common messages:

| Message | Fix |
| --- | --- |
| `images.<name> must be an immutable repository@sha256:digest` | Pin every image, including `jupyter` and `ide`, by digest |
| `storageClass must be explicitly configured` | Set `storageClass` |
| `production mode is required` | Keep `config.KIONGA_ENVIRONMENT: production` |
| `components.<name>.replicas must be at least 2` | Use two or more replicas |
| `workspaceIngress.baseDomain must match config.KIONGA_WORKSPACE_BASE_DOMAIN` | Set both to the same base domain |
| `workspaceIngress must be enabled when KIONGA_WORKSPACE_BASE_DOMAIN is configured` | Enable `workspaceIngress`, or clear the base domain |
| `isolated workspace ingress requires the trusted same-origin proxy disabled` | Set `config.KIONGA_TRUSTED_WORKSPACE_PROXY: "false"` |
| `workspaceNamespace must differ from the control-plane namespace` | Use a separate workload namespace |

### The deploy script stops at a `NotFound` error for a custom resource definition

**Cause.** `deploy/scripts/deploy-kubernetes.sh` checks prerequisites before it
installs: the namespace, the Kionga CRDs and, when your values use them, the
External Secrets and Prometheus Operator CRDs.

**Fix.** Create the namespace and apply `deploy/config/crd/` with a
cluster-administrator identity, and install External Secrets Operator (with
`deploy/helm/prerequisites/install.sh`) or the Prometheus Operator if your
values need them. Then run the script again.

### Pods stay in `ImagePullBackOff` or `ErrImagePull`

**Cause.** The `ghcr.io/kiongahq` images are private, and the pull Secret is
missing from the namespace or from `imagePullSecrets`.

**Fix.** Create the pull Secret in both the release namespace and the
workload namespace, and set `imagePullSecrets: [{name: ghcr-pull}]` in your
values; see [Deploy on Kubernetes](managed-kubernetes.md#install-the-chart). Platform pods
and the workspace and agent pods the operator creates use the same Secret
name.

### Gateway pods are not ready

**Cause.** The gateway reports ready only when it can reach PostgreSQL. The
network policy denies external traffic that `networkPolicy.externalEgress`
does not allow, and a missing Secret or an invalid value stops the gateway at
startup.

**Fix.** Read the gateway logs for a [configuration error](#the-gateway-exits-at-startup-with-a-configuration-error),
check that the ExternalSecrets are synced, and add the database address and
port to `networkPolicy.externalEgress`:

```bash
kubectl --context CONTEXT -n kionga-system logs deployment/kionga-gateway --tail 100
kubectl --context CONTEXT -n kionga-system get externalsecrets
```

### An application's sign-in link is refused

**Cause.** The gateway signs people in to an `sso` application with a link
that works once, for 60 seconds, for that application only. The messages are:

| Status | Message | Cause |
| --- | --- | --- |
| `401` | `Sign-in link expired, already used or invalid. Open the application again.` | The link was used before, is older than 60 seconds, or was changed. A reload of the link, or a second person who opens it, gets this answer. |
| `503` | `Sign-in is temporarily unavailable. Open the application again.` | The gateway could not reach its database to record the link as used, so it refused the link. |

**Fix.** Open the application's address again, which starts a new sign-in. For
`503`, first check that the [gateway pods are ready](#gateway-pods-are-not-ready)
and can reach PostgreSQL. See
[Sign-in for single sign-on applications](../guides/applications.md#application-sign-in).

!!! info "Added in platform v0.2.2"
    Sign-in on an application's host is not in platform v0.2.1 or earlier.

### Local sign-in or sign-out returns `503`

**Cause.** The gateway keeps local sessions and the failed sign-in count in
PostgreSQL. When it can't read or update the count, sign-in returns `503` with
`could not check sign-in attempts` and checks no password. When it can't store
a new session, sign-in returns `503` with `could not create session` and issues
no session. When it can't revoke a session, sign-out returns `503` with `could
not end the session` and keeps the cookie, so the session is not reported as
ended while it is still valid.

**Fix.** Check that the gateway can reach PostgreSQL, then sign in or sign out
again.

!!! info "Added in platform v0.2.2"
    In platform v0.2.1 and earlier, each gateway replica keeps local sessions
    in its own memory, and these two answers don't occur.

!!! info "Available in a later release"
    `could not check sign-in attempts` is not in platform v0.2.3 or earlier.

### A workspace is `Failed` with reason `StorageNotAllowed`

**Cause.** The storage class of the workspace is not on
`WORKSPACE_ALLOWED_STORAGE_CLASSES`, or a volume uses a source tenants may not
mount.

**Fix.** Add the chart's `storageClass` to the allowlist, or remove the
allowlist; see [Tenant storage on Kubernetes](external-storage.md#tenant-storage-on-kubernetes).

## Secrets and OpenBao

!!! info "Added in deploy v0.2.2 and platform v0.2.3"
    The bundled OpenBao and the messages below are not in deploy v0.2.1 or
    earlier. The transit messages are not in platform v0.2.2 or earlier.

### OpenBao is sealed

**Cause.** OpenBao starts sealed after every restart of a server, a pod, a
container or the host. On Kubernetes the SecretStore then is not ready and
`helm install` or `helm upgrade` stops at the preflight. On a single server
`public-up.sh` stops with `OpenBao is not ready (...)`. With transit, a gateway
pod that restarts does not start.

**Fix.** Check which servers are sealed, then unseal them with the key file:

```bash
bash deploy/scripts/openbao-bootstrap.sh status --kube-context CONTEXT
bash deploy/scripts/openbao-bootstrap.sh unseal --kube-context CONTEXT --key-file /secure/kionga-openbao-init.json
```

On a single server use `--compose kionga-public` instead of `--kube-context`,
then run `public-up.sh` again. See [Unseal OpenBao](secrets/unseal.md), which
also covers auto-unseal.

### An ExternalSecret is not `Ready`

**Cause.** External Secrets Operator could not read a value: OpenBao is sealed
or unreachable, the store's role cannot read the path, or the path or field in
`externalSecrets.targets` does not exist in OpenBao.

**Fix.** Read the store's and the ExternalSecret's conditions and events:

```bash
kubectl --context CONTEXT -n kionga-system describe secretstore kionga-store
kubectl --context CONTEXT -n kionga-system describe externalsecret <name>
```

Unseal OpenBao if it is sealed. Write a missing value with
`openbao-bootstrap.sh seed`. Keep platform values on the paths the platform role
reads and workload values under `kionga/workloads/`; see
[Roles and policies](../reference/secrets.md#roles-and-policies). Never print a
Secret's values while you diagnose this.

### The chart preflight refuses the SecretStore

**Cause.** With `externalSecrets.enabled`, a live install checks the store
before it changes anything:

| Message | Fix |
| --- | --- |
| `preflight: SecretStore kionga-store in kionga-system is not Ready (<reason>: <message>). If OpenBao is sealed, run scripts/openbao-bootstrap.sh unseal --key-file PATH; ...` | Unseal OpenBao, or fix the cause in the message. Set `preflight.allowUnreadySecretStore=true` only for an upgrade that itself repairs the chart's own OpenBao store |
| `preflight: externalSecrets names SecretStore kionga-store, which does not exist in kionga-system` | Turn on `secretStore.openbao.enabled`, or apply a store yourself; see [Use a cloud secret store](secrets/cloud-stores.md) |
| `preflight: secretStore.openbao.enabled needs external-secrets.io/v1/SecretStore, which this cluster does not serve` | Install External Secrets Operator with `deploy/helm/prerequisites/install.sh` |
| `secretStore.openbao renders a namespaced SecretStore: set externalSecrets.storeKind to SecretStore` | Set `externalSecrets.storeKind: SecretStore` |
| `secretStore.openbao.server must be an https:// URL` | Use the `https://` address of OpenBao |

### A start is refused because a secret is set twice

**Cause.** On Compose and a single server, a secret OpenBao owns must have no
second source. The message names the variable, never its value:

- Local stack: `<NAME> is set in the shell or .env, but with --secrets openbao it comes from OpenBao`.
- Legacy overlay: `public preflight: <NAME> is set, but with the secrets profile it comes from OpenBao`.

**Fix.** Remove the variable from `deploy/.env` and the shell. To keep its value,
write it into OpenBao first with `openbao-bootstrap.sh seed --from-dir`. To keep
secrets in `.env` instead, use `--secrets local` for the local stack or
`KIONGA_SECRETS=env` for the legacy overlay.

### OpenBao Agent is unhealthy

**Cause.** The `openbao-agent` service reports healthy only once it has written
every secret file. A value is missing in OpenBao, OpenBao is sealed, or the
Agent's login failed. An Agent that stops after a failed login usually has a
`secret-id` OpenBao no longer knows.

**Fix.** Read the Agent's log, which names the path it cannot read:

```bash
docker compose -p kionga-public logs openbao-agent
```

For the local stack, use the project `kionga`. Write the missing value with
`seed`, or unseal OpenBao. For a failed login, run `openbao-bootstrap.sh approle`
again with the same `--agent-path` list: it replaces a `secret-id` OpenBao no
longer knows. On a single server, run it as the user that runs `vm/up.py`; the
installer explains when the AppRole files belong to another user. See
[OpenBao on Compose and a single server](secrets/compose-and-single-server.md#troubleshooting).

### The gateway cannot reach OpenBao transit

**Cause.** With `KIONGA_KEY_PROVIDER=openbao`, the gateway checks OpenBao at
startup and refuses to start when it fails, with a log line that starts with
`credential keyring:`. The rest names the cause:

| Log line contains | Cause |
| --- | --- |
| `openbao login failed: OpenBao could not be reached` or `timed out` | OpenBao is down or sealed, or a network policy blocks port 8200 |
| `openbao login failed: HTTP 403: ...` | The role does not accept the gateway's service account: another release name or namespace, or the role was not configured |
| `cannot read OPENBAO_CACERT_FILE` or a certificate error | `secretStore.openbao.caBundle` is missing or not the CA that signed OpenBao's certificate |
| `openbao transit key "<name>" ignores the derivation context` | The transit key was not created with `derived=true` |

After startup, users see `Credential encryption is temporarily unavailable.
Please retry` while OpenBao does not answer.

**Fix.** Unseal OpenBao and check its address in
`secretStore.openbao.transit.address` (the active server). For an OpenBao
outside the cluster, list it in `secretStore.openbao.gatewayEgress.to`. Run
`openbao-bootstrap.sh configure` again to restore the gateway role. See
[Keep the credential key in OpenBao transit](secrets/credential-key.md).

## Verify

After you apply a fix, confirm that the deployment is healthy.

1. Check that the gateway reports ready. It answers `{"status":"ready"}` when it
   can reach PostgreSQL, and `503` with code `not_ready` when it cannot:

    === "Local stack"

        ```bash
        export GATEWAY="${GATEWAY:-http://localhost:8080}"
        curl -s "$GATEWAY/api/v1/ready"
        ```

    === "Single server"

        ```bash
        curl -s https://<your-domain>/api/v1/ready
        ```

    === "Kubernetes"

        ```bash
        kubectl --context CONTEXT -n kionga-system get pods
        kubectl --context CONTEXT -n kionga-system rollout status deployment/kionga-gateway
        ```

2. Run the deeper check for your deployment:

    - Local stack: `make -C deploy smoke`. The stack is healthy when there are
      zero failures.
    - Single server: sign in and sign out, as in [Verify](public-vm.md#verify).
    - Kubernetes: `deploy/scripts/verify-production.py`, as in
      [Verify](managed-kubernetes.md#verify).

## Related pages

- [Run locally](local.md)
- [Single server](public-vm.md)
- [Deploy on Kubernetes](managed-kubernetes.md)
- [Production readiness](production-operations.md)
- [Updates and rollback](updates.md)
- [Secrets management](secrets/index.md)
- [Sandboxes and gVisor](sandboxes.md#troubleshooting)
- [Service endpoints](../reference/service-endpoints.md)
