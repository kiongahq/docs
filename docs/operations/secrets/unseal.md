---
description: Unseal OpenBao after a restart on Kubernetes, Compose or a single server, and choose an auto-unseal option if a manual unseal does not suit you.
---

# Unseal OpenBao

OpenBao starts sealed after every restart of a server: a pod restart, a node
drain, a container restart or a host reboot. A sealed server holds its data but
cannot read it, so it serves no secrets. This guide shows you how to unseal it,
and which auto-unseal options OpenBao 2.7.3 offers.

What a sealed OpenBao does to Kionga depends on where it runs:

| Where | While OpenBao is sealed |
| --- | --- |
| Kubernetes | The SecretStore is not ready. Synced Secrets keep their last values, so running pods keep working, but no value changes, and `helm install` or `helm upgrade` stops at the chart's preflight. With transit, the gateway cannot encrypt or decrypt account credentials, and a gateway pod that restarts does not start. |
| Single server | `public-up.sh` stops before the platform and prints the unseal command. The secret files are not rendered. |
| Compose (`make local-up SECRETS=openbao`) | Nothing to do: the local stack keeps the key file in `.local-state/openbao` and unseals on every start. This is right for a laptop only. |

!!! info "Available in a later release"
    The bundled OpenBao and `scripts/openbao-bootstrap.sh` are not in deploy
    v0.2.1 or earlier.

## Before you begin

- The OpenBao key file that initialization wrote, with mode 600, or three
  share holders who can each enter a share.
- On Kubernetes, a `kubectl` context for the cluster. On a single server, a
  shell as the user that runs `vm/up.py`.
- A checkout of the `deploy` repository. Run the commands from the folder that
  holds `deploy/`.

## Unseal

1. **See which servers are sealed.**

    === "Kubernetes"

        ```bash
        bash deploy/scripts/openbao-bootstrap.sh status --kube-context CONTEXT
        ```

    === "Single server"

        ```bash
        bash deploy/scripts/openbao-bootstrap.sh status --compose kionga-public
        ```

    A sealed server reads `sealed=true`.

2. **Unseal with the key file.**

    === "Kubernetes"

        ```bash
        bash deploy/scripts/openbao-bootstrap.sh unseal --kube-context CONTEXT --key-file /secure/kionga-openbao-init.json
        ```

        The script unseals every sealed server, the first one first, and
        retries while the others join the Raft cluster.

    === "Single server"

        ```bash
        bash deploy/scripts/openbao-bootstrap.sh unseal --compose kionga-public --key-file KEYS
        ```

        For the local Compose stack, use `--compose kionga`.

    The script refuses a key file that group or others can read.

    If the shares are held by separate people instead, each holder enters a
    share on every sealed server, `openbao-0` first. On Kubernetes:

    ```bash
    for pod in openbao-0 openbao-1 openbao-2; do
      kubectl --context CONTEXT -n openbao exec -it "$pod" -c openbao -- bao operator unseal
    done
    ```

    Each command prompts for the share without echoing it. Three shares unseal
    a server, so three holders each run the loop.

3. **Let Kionga catch up.**

    - On Kubernetes, ESO marks the store ready again on its next check, and
      the gateway pods start once OpenBao answers. Run your pending
      `helm upgrade` again.
    - On a single server, run `bash deploy/public-up.sh /etc/kionga/deployment.json`
      again. It renders the secret files and starts the platform.

## Auto-unseal

With auto-unseal, OpenBao asks another key service to decrypt its root key at
start, so no person has to enter shares after a restart. You then trust that
service with the root key, and you lose OpenBao the moment you lose access to
it. Seals that OpenBao 2.7.3 has built in:

| Seal | Key service |
| --- | --- |
| Shamir (the default) | People holding key shares |
| `transit` | The transit engine of another OpenBao |
| `kmip` | A KMIP server, such as a hardware security module |
| `static` | A 32-byte key that you supply with the configuration. OpenBao advises using it only when a trusted secret manager already delivers that key. |

PKCS#11 and the cloud KMS seals (`awskms`, `gcpckms`, `azurekeyvault`,
`alicloudkms` and `ocikms`) are no longer in the OpenBao binary since 2.7.0.
They are KMS plugins from the
[openbao-plugins](https://github.com/openbao/openbao-plugins) project, so the
server needs the plugin binary and a `plugin` block for it.

To switch an initialized OpenBao from Shamir to auto-unseal, follow OpenBao's
[seal migration](https://openbao.org/docs/concepts/seal/#seal-migration): it
needs a backup first, both seals available, a restart and the `-migrate` flag
on unseal. On Kubernetes, the seal stanza goes in the server configuration
through `--openbao-values FILE`. The bundled server configuration is one string
(`server.ha.raft.config`), so your file must repeat the whole configuration
with the seal stanza added. Take a [snapshot](backup.md) before you start.

## Verify

1. Run `status` again, as in step 1. Every server reads `initialized=true sealed=false`.
2. On Kubernetes, check the store:

    ```bash
    kubectl --context CONTEXT -n kionga-system get secretstore kionga-store
    ```

    `Ready` is `True`.

3. On a single server, `public-up.sh` ends with `Kionga is ready at https://<your-domain>`.

## Troubleshooting

| Symptom | Cause | Fix |
| --- | --- | --- |
| `unseal needs --key-file with the key shares` | No key file was passed, or the path is wrong | Pass the key file from initialization |
| `<path> is readable by group or others; chmod 600 it` | The key file's mode allows other users | Run `chmod 600` on the file, then run the command again |
| `<pod> stayed sealed after 6 attempts` | The shares do not belong to this OpenBao, or the server cannot reach the first server | Check that the key file is the one from this cluster's initialization, and read `kubectl -n openbao logs <pod>` |
| `the openbao service of Compose project kionga-public is not running; start it first` | OpenBao is stopped on the single server | Run `public-up.sh`, which starts OpenBao and then stops, and unseal |
| The local stack prints `OpenBao holds data from an earlier start, but <path> is missing` | `.local-state/openbao/init.json` was deleted | Restore the file. Without it, the local OpenBao data cannot be opened |

More entries are in [Troubleshooting](../troubleshooting.md#openbao-is-sealed).

## Related pages

- [Install and bootstrap OpenBao on Kubernetes](kubernetes.md)
- [OpenBao on Compose and a single server](compose-and-single-server.md)
- [Back up and restore OpenBao](backup.md)
- [OpenBao seal concepts](https://openbao.org/docs/concepts/seal/)
- [OpenBao seal configuration](https://openbao.org/docs/configuration/seal/)
