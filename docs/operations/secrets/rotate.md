---
description: Write new secret values into OpenBao and get them to Kionga's services on Kubernetes, Compose and a single server, and renew the OpenBao certificate and Agent login.
---

# Seed and rotate secrets

This guide shows you how to write a secret into OpenBao, replace it, and get
the new value to the services that read it. `scripts/openbao-bootstrap.sh seed`
writes values without printing them: they travel to OpenBao on standard input,
never in command arguments or output.

!!! info "Available in a later release"
    `scripts/openbao-bootstrap.sh` and the bundled OpenBao are not in deploy
    v0.2.1 or earlier.

Kionga's services read secrets when they start. How a new value reaches them:

| Where | From OpenBao to the file | From the file to the service |
| --- | --- | --- |
| Kubernetes, platform | ESO rereads OpenBao every `externalSecrets.refreshInterval` (default `1h`) and updates the Secret | Reloader rolls each Deployment that mounts the Secret |
| Kubernetes, workloads | ESO updates the Secret in the workload namespace | The operator hashes the Secret into the pods, so the application or function rolls |
| Compose and single server | The OpenBao Agent rewrites the file within its render interval (default 60 seconds) | You recreate the service, or run `public-up.sh` again |

## Before you begin

- An unsealed OpenBao. See [Unseal OpenBao](unseal.md).
- A token: `BAO_TOKEN` with your administrator policy, or the key file while
  its root token is still valid.
- The path and key of the secret, from the
  [Secrets reference](../../reference/secrets.md). The layouts differ between
  Kubernetes and Compose.
- A checkout of the `deploy` repository. Run the commands from the folder that
  holds `deploy/`.

## Write or replace a value

1. **Choose how the value is made.**

    - A random value: `--generate PATH/KEY=hex:N` writes it only when the key
      is absent, and `--rotate PATH/KEY=hex:N` always writes a new one. Use
      `base64:N` instead of `hex:N` for a base64 value. `N` is the number of
      random bytes, 16 to 128.
    - A value you choose, such as a new database password: write it to a file
      at `DIR/<path>/<KEY>`, mode 600, with no trailing newline, and pass
      `--from-dir DIR`. Add `--overwrite` to replace a key that exists.

2. **Write it.**

    === "Kubernetes"

        ```bash
        bash deploy/scripts/openbao-bootstrap.sh seed --kube-context CONTEXT \
          --rotate shared/KIONGA_INTERNAL_TOKEN=hex:24
        ```

    === "Single server"

        ```bash
        bash deploy/scripts/openbao-bootstrap.sh seed --compose kionga-public --key-file KEYS \
          --from-dir DIR --overwrite
        ```

    === "Local Compose"

        ```bash
        cd deploy && bash scripts/openbao-bootstrap.sh seed --compose kionga --key-file .local-state/openbao/init.json \
          --rotate gateway/KIONGA_LOCAL_PASSWORD=hex:24
        ```

    Each line of output names the path and key it wrote, never the value.
    Delete `DIR` afterwards.

3. **Get the value to the services.**

    === "Kubernetes"

        Wait for the next refresh, or ask ESO to sync now:

        ```bash
        kubectl --context CONTEXT -n kionga-system annotate externalsecret kionga-gateway force-sync="$(date +%s)" --overwrite
        ```

        Reloader then rolls the Deployments that mount the Secret.

    === "Single server"

        ```bash
        bash deploy/public-up.sh /etc/kionga/deployment.json
        ```

        The installer removes the old files, waits for the Agent to render new
        ones, checks them and recreates the platform containers.

    === "Local Compose"

        Wait for the Agent to rewrite the file (within
        `KIONGA_OPENBAO_RENDER_SECONDS`, default 60), then recreate the reader:

        ```bash
        cd deploy && bash scripts/container.sh compose -f compose.yaml up -d --force-recreate gateway
        ```

        The wrapper adds the OpenBao files to the command for you.

Plan these rotations with care:

- **Shared values.** `KIONGA_INTERNAL_TOKEN` is read by several components,
  and each rolls on its own. Internal calls can fail until every component has
  the new value, so rotate it in a quiet period.
- **The database URL.** Change the password in PostgreSQL in a way your
  clients tolerate (for example a second role, or a short window), then write
  the new `DATABASE_URL`.
- **The credential key.** Never rotate `KIONGA_CREDENTIAL_KEY` this way. It
  encrypts the account credentials users stored, which would no longer open
  with a new key, and every user would have to reconnect. Move it into
  [OpenBao transit](credential-key.md) instead.

## Renew OpenBao's certificate

- **Kubernetes.** cert-manager renews the server certificate 30 days before it
  expires (it is valid for one year). OpenBao reads its certificate at start, so
  after a renewal run `bash deploy/scripts/openbao-bootstrap.sh reload-tls --kube-context CONTEXT`.
  It does not seal the servers.
- **Compose and single server.** The private CA and certificate last five years,
  and the CA key is deleted after signing. The installer warns when the
  certificate expires within 30 days. Run
  `bash deploy/scripts/openbao-bootstrap.sh tls --tls-dir STATE/tls --renew`,
  where `STATE` is `secrets.openbao.state_directory` (default
  `/etc/kionga/openbao`) on a single server, then restart the `openbao` and
  `openbao-agent` services and unseal.

## Replace the Agent's login

On Compose and a single server, the OpenBao Agent logs in with an AppRole
`secret-id`. To replace it, run `approle` with the same `--agent-path` list you
used at bootstrap and `--rotate-secret-id`, then restart `openbao-agent`:

```bash
bash deploy/scripts/openbao-bootstrap.sh approle --compose kionga-public --key-file KEYS \
  --approle-dir /etc/kionga/openbao/approle --agent-path gateway --agent-path shared --rotate-secret-id
```

The script writes the new `secret-id` with mode 600 and destroys the old one.
On a single server, run it as the user that runs `vm/up.py`.

## Verify

1. Check that the value reached its delivery point:

    === "Kubernetes"

        ```bash
        kubectl --context CONTEXT -n kionga-system get externalsecret kionga-gateway
        kubectl --context CONTEXT -n kionga-system rollout status deployment/kionga-gateway
        ```

        The ExternalSecret is `Ready` with a recent refresh time, and the
        rollout completes.

    === "Single server"

        `public-up.sh` ends with `Kionga is ready at https://<your-domain>`.

2. Exercise the rotated credential: sign in for a client secret, or check the
   gateway's readiness for a database URL. Never print the value to check it.

## Troubleshooting

| Symptom | Cause | Fix |
| --- | --- | --- |
| `expected PATH/KEY=hex:N or base64:N, got <spec>` | The specification has no path, no key or no size | Use the form `gateway/KIONGA_LOCAL_PASSWORD=hex:24` |
| `random size must be 16 to 128 bytes, got <spec>` | `N` is outside the range | Pick a size from 16 to 128 |
| `<file>: put files at <path>/<KEY>, for example gateway/DATABASE_URL` | A file sits directly in `DIR` | Move it into a folder named after its path |
| `refusing to write an empty value to kionga/<path> <KEY>` | The file is empty | Write the value into the file |
| `kionga/<path> <KEY> exists; kept` | `--generate` or `--from-dir` without `--overwrite` keeps existing keys | Use `--rotate`, or add `--overwrite` |
| The service still uses the old value | The service has not restarted since the file changed | Recreate it, as in step 3 |

For an Agent that stays unhealthy after a rotation, see
[Troubleshooting](../troubleshooting.md#openbao-agent-is-unhealthy).

## Related pages

- [Secrets reference](../../reference/secrets.md)
- [Unseal OpenBao](unseal.md)
- [Keep the credential key in OpenBao transit](credential-key.md)
- [Give workloads secrets from OpenBao](workload-secrets.md)
- [External Secrets Operator: ExternalSecret](https://external-secrets.io/latest/api/externalsecret/)
