---
description: Run the bundled OpenBao and its Agent on a single server or with the local Compose stack, bootstrap and seed it, and move an existing install to it.
---

# OpenBao on Compose and a single server

On a single server and with the Compose stack, Kionga bundles one OpenBao
server and an OpenBao Agent. The server runs on Raft storage with TLS from a
private CA, never in development mode, and publishes no port. The Agent logs in with
AppRole (a `role-id` and a `secret-id` file, mode 600), reads only the KV paths
it renders, and writes each secret to a file. The services read
`<NAME>_FILE`. This guide shows you how to set it up, and what happens to an
install you already run.

!!! info "Available in a later release"
    The bundled OpenBao, the `secrets` block of `deployment.json`,
    `make local-up SECRETS=openbao` and `KIONGA_SECRETS` are not in deploy v0.2.1
    or earlier. Check the [release notes](../../changelog.md) for the deploy
    release that includes them.

**Existing installs keep their current secret source.** A `deployment.json`
without a `secrets` block keeps the files you deliver yourself, exactly as
before, and nothing about OpenBao starts. A `.env` without a `KIONGA_SECRETS`
line keeps every secret in `.env`. You move to OpenBao when you choose to, as
described in [Move an existing single server to OpenBao](#move-an-existing-single-server-to-openbao).

## Before you begin

- For a single server: a host prepared as in
  [Deploy on a single server](../public-vm.md#before-you-begin), and a shell as
  the user that runs `vm/up.py`. Run every command here as that user: the Agent
  runs as that user, and the installer refuses AppRole files another user owns.
- A private place for the key file (`KEYS` below) off the server. It receives
  the unseal key shares and the root token.
- The values you will store, as files at `DIR/<path>/<NAME>`. The paths are in
  [Secrets reference](../../reference/secrets.md#single-server-kv-layout).
- A checkout of the `deploy` repository. Run the commands from the folder that
  holds `deploy/`.

## Set up OpenBao on a single server

1. **Choose OpenBao in the deployment file.** `deploy/vm/deployment.example.json`
   already does:

    ```json
    "secrets_directory": "/run/kionga/secrets",
    "secrets": {
      "provider": "openbao",
      "openbao": {
        "state_directory": "/etc/kionga/openbao"
      }
    }
    ```

    Optional settings under `secrets.openbao`: `render_interval_seconds` (how
    often the Agent rereads OpenBao, default 60), `wait_seconds` (how long the
    installer waits for the files, default 120) and `image` (the OpenBao image,
    pinned by digest; the default is the version the deploy release pins).

2. **Create the two directories** for the installing user. The state directory
   holds the TLS material, the Agent configuration and the AppRole files.
   `/run` is emptied at boot, so create the secret directory at every boot, for
   example with a `systemd-tmpfiles` rule such as
   `d /run/kionga/secrets 0750 <user> 65532 -`. These commands need root; run
   them yourself:

    ```bash
    sudo install -d -o "$USER" -m 0700 /etc/kionga/openbao
    sudo install -d -o "$USER" -g 65532 -m 0750 /run/kionga/secrets
    ```

3. **Start OpenBao.**

    ```bash
    bash deploy/public-up.sh /etc/kionga/deployment.json
    ```

    The first time, the installer creates the private CA and certificate,
    starts OpenBao, then stops with `OpenBao is not ready (...). The platform was
    not started or changed.` and prints the next two commands for your
    deployment file, including the KV paths it needs.

4. **Initialize OpenBao and create the Agent's login.** Use the `--agent-path`
   list the installer printed. Without agent teams, it is:

    ```bash
    bash deploy/scripts/openbao-bootstrap.sh all --compose kionga-public --key-file KEYS \
      --approle-dir /etc/kionga/openbao/approle --agent-path gateway --agent-path shared
    ```

    Move `KEYS` off the server afterwards, and hand out the shares.

5. **Write the secrets.** Put the values you choose in files at
   `DIR/gateway/DATABASE_URL` and `DIR/gateway/OIDC_CLIENT_SECRET`, then let the
   script generate the internal token and the credential key:

    ```bash
    bash deploy/scripts/openbao-bootstrap.sh seed --compose kionga-public --key-file KEYS --from-dir DIR \
      --generate shared/KIONGA_INTERNAL_TOKEN=hex:24 --generate gateway/KIONGA_CREDENTIAL_KEY=base64:32
    ```

    Agent teams add `agent-designer/KIONGA_DESIGNER_RUNNER_TOKEN` and the
    `tracing` keys, sandboxes add `sandbox/KIONGA_SANDBOX_TOKEN`, and each name
    in `secret_references.files` lives at `secret-references/<NAME>`. Delete
    `DIR` afterwards.

6. **Start Kionga.**

    ```bash
    bash deploy/public-up.sh /etc/kionga/deployment.json
    ```

    The installer deletes any old secret files, starts the Agent, waits until it
    has written every file into `secrets_directory` (owner the installing user,
    group 65532, mode 0640), applies the same checks as for files you deliver
    yourself, and starts the platform. To render and check the files without
    starting the platform, run
    `python3 deploy/vm/up.py /etc/kionga/deployment.json --secrets-only`.

After every restart of OpenBao or the host, [unseal](unseal.md) it and run
`public-up.sh` again.

## Move an existing single server to OpenBao

1. Add the `secrets` block from step 1 above to your `deployment.json`.
2. Copy the values your files hold today into `DIR/<path>/<NAME>`, following
   the [single-server layout](../../reference/secrets.md#single-server-kv-layout).
   Keep `KIONGA_CREDENTIAL_KEY` exactly as it is: a new key would make users'
   stored credentials unreadable.
3. Follow steps 2 to 6 above, without `--generate` for values you copied.
4. Once Kionga is ready, remove the old files from wherever your secret agent
   wrote them, so each secret has one source.

## Use OpenBao with the local stack

The local stack keeps generated secrets in `.local-state` by default. To try
OpenBao instead:

1. Start the stack with OpenBao:

    ```bash
    make -C deploy local-up SECRETS=openbao
    ```

    The choice is remembered for this checkout; `SECRETS=local` goes back. The
    script initializes, unseals and seeds OpenBao by itself and keeps the key
    file in `.local-state/openbao`, which is right for a laptop only.

2. Remove the secrets OpenBao now owns from `deploy/.env` and the shell, if
   the start refuses them. OpenBao owns the sign-in client secret
   (`DEX_CLIENT_SECRET` and `DEX_KIONGA_CLIENT_SECRET`), `KIONGA_LOCAL_PASSWORD`,
   `KIONGA_CREDENTIAL_KEY`, `KIONGA_SANDBOX_TOKEN` and
   `KIONGA_DESIGNER_RUNNER_TOKEN`. Other credentials, such as the PostgreSQL
   password and the object store keys, stay where they were, because a service
   that needs each of them can only read it from its environment.

Each reader's files live on its own in-memory volume, owned by root with the
reader's group and mode 0440, so no other user in that container can read them.
The local sign-in stays `admin` / `kionga-local`.

The legacy [Compose public overlay](../../hosting.md) uses the same files when
`deploy/.env` sets `KIONGA_SECRETS=openbao`, which `deploy/.env.example` does
for new installs. Its start script prints the bootstrap commands. A `.env`
without the line, or with `KIONGA_SECRETS=env`, keeps every secret in `.env`.

## Verify

1. Check that OpenBao is unsealed and the Agent is healthy:

    ```bash
    bash deploy/scripts/openbao-bootstrap.sh status --compose kionga-public
    docker compose -p kionga-public ps openbao openbao-agent
    ```

    The first command prints `initialized=true sealed=false`, and both services
    are running, the Agent `healthy`. For the local stack, use the project
    `kionga`.

2. On a single server, `public-up.sh` ends with
   `Kionga is ready at https://<your-domain>`. Continue with
   [Verify](../public-vm.md#verify) on the single-server page.

## Troubleshooting

The installer prints `Deployment failed: <reason>`, and the local stack prints
its reason before it stops.

| Symptom | Cause | Fix |
| --- | --- | --- |
| `OpenBao is not ready (...). The platform was not started or changed.` | OpenBao is new, sealed, or has no Agent login yet | Run the commands it prints: steps 4 and 5 for a new server, `unseal` after a restart |
| `cannot create <path>; create it as root, or point secrets_directory and secrets.openbao.state_directory at directories this user can write` | The installing user cannot create a directory | Create it as in step 2 |
| `<path> belongs to another user. Run scripts/openbao-bootstrap.sh approle as the user that runs vm/up.py` | The bootstrap ran as another user, for example root | Run `approle` again as the installing user, or give that user the file |
| `the OpenBao Agent did not render: <names>` | A value is missing in OpenBao, or OpenBao is sealed | Write the missing values with `seed`, unseal if needed, and read `docker compose -p kionga-public logs openbao-agent` |
| `<NAME> is set in the shell or .env, but with --secrets openbao it comes from OpenBao` | The local stack found a secret OpenBao owns in a second place | Remove it, or write its value into OpenBao with `seed --from-dir` |
| `public preflight: <NAME> is set, but with the secrets profile it comes from OpenBao` | The legacy overlay found a secret OpenBao owns in `.env` or the shell | Remove it, or set `KIONGA_SECRETS=env` to keep secrets in `.env` |

More entries are in [Troubleshooting](../troubleshooting.md#secrets-and-openbao).

## Related pages

- [Deploy on a single server](../public-vm.md)
- [Run locally](../local.md)
- [Unseal OpenBao](unseal.md)
- [Seed and rotate secrets](rotate.md)
- [Back up and restore OpenBao](backup.md)
- [Secrets reference](../../reference/secrets.md)
- [OpenBao Agent](https://openbao.org/docs/agent-and-proxy/agent/)
