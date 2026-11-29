---
icon: material/shield-key-outline
description: Install, unseal, seed, rotate and back up OpenBao, the secret store bundled with Kionga, and deliver its secrets on Kubernetes, Compose and a single server.
---

# Secrets management

Kionga keeps its secrets in [OpenBao](https://openbao.org) (MPL-2.0), which is
bundled with every way to run it. On Kubernetes, External Secrets Operator
copies the secrets into Kubernetes Secrets. On Compose and a single server, an
OpenBao Agent writes them as files. Services read each secret from the file
named by `<NAME>_FILE`. For the model and the reasons behind it, see
[Secrets management](../../concepts/secrets-management.md) in Concepts.

!!! info "Available in a later release"
    The bundled OpenBao, External Secrets Operator and Reloader, the
    `secretStore.openbao` chart values and `scripts/openbao-bootstrap.sh` are not
    in deploy v0.2.1 or earlier. Check the [release notes](../../changelog.md) for
    the deploy release that includes them.

## Set up

- [Install and bootstrap OpenBao on Kubernetes](kubernetes.md): the default for
  a cluster.
- [OpenBao on Compose and a single server](compose-and-single-server.md): the
  OpenBao Agent, and what happens to an existing install.
- [Use an OpenBao you already run](existing-openbao.md) instead of the bundled
  one.
- [Use a cloud secret store](cloud-stores.md): AWS Secrets Manager, Google
  Secret Manager or Azure Key Vault, as an alternative on Kubernetes.

## Operate

- [Unseal OpenBao](unseal.md) after a restart, and the auto-unseal options.
- [Seed and rotate secrets](rotate.md).
- [Back up and restore OpenBao](backup.md) with Raft snapshots.
- [Give workloads secrets from OpenBao](workload-secrets.md): applications and
  functions on Kubernetes.
- [Keep the credential key in OpenBao transit](credential-key.md), and move
  stored credentials with `gateway rewrap`.

## Look up

- [Secrets reference](../../reference/secrets.md): KV layouts, chart values,
  bootstrap commands and gateway variables.
- [Troubleshooting](../troubleshooting.md#secrets-and-openbao): sealed OpenBao,
  ExternalSecrets that are not ready, refused starts and transit errors.
