---
icon: material/shield-key-outline
description: How Kionga keeps secrets in OpenBao and delivers them to services as files, why it uses OpenBao, and the licenses of the components involved.
---

# Secrets management

Kionga keeps its secrets in [OpenBao](https://openbao.org), an open-source
secret store, and delivers each one to the services that need it as a file.
OpenBao is bundled with every way to run Kionga. Cloud secret stores remain an
option on Kubernetes. This page explains the model. The steps are in
[Secrets management](../operations/secrets/index.md) under Deploy and operate.

!!! info "Added in deploy v0.2.2 and platform v0.2.3"
    The bundled OpenBao, External Secrets Operator and Reloader, the
    `secretStore.openbao` chart values and `scripts/openbao-bootstrap.sh` are not
    in deploy v0.2.1 or earlier. The gateway's OpenBao key provider
    (`KIONGA_KEY_PROVIDER`) is not in platform v0.2.2 or earlier. Check the
    [release notes](../changelog.md) for the releases that include them.

## One store, files at the edge

OpenBao holds every platform secret in a KV version 2 engine mounted at
`kionga/`. Each path groups the values one component reads, and each field is
named after the variable it fills, for example `kionga/gateway` with the field
`DATABASE_URL`.

Services never call OpenBao to read a secret. A delivery agent reads the store
and writes files, and each service reads the file named by `<NAME>_FILE`, such
as `DATABASE_URL_FILE`. This keeps the services simple, keeps OpenBao tokens out
of application processes, and means the same image runs whether a secret came
from OpenBao, a cloud store or a file you wrote yourself. See
[Configuration files and secret files](../reference/configuration.md#configuration-files-and-secret-files).

The delivery agent depends on where Kionga runs:

| Where Kionga runs | Delivery agent | How it logs in to OpenBao | Where the files land |
| --- | --- | --- | --- |
| Kubernetes | External Secrets Operator (ESO) | Kubernetes auth, with a short-lived token for a dedicated service account | Kubernetes Secrets, mounted into the pods |
| Compose and single server | OpenBao Agent | AppRole: a `role-id` and a `secret-id` file, mode 600 | Files on a private volume or in `secrets_directory` |

```mermaid
flowchart LR
  accTitle: How a secret reaches a Kionga service
  accDescr: OpenBao stores the secret. On Kubernetes External Secrets Operator copies it into a Kubernetes Secret that the pod mounts as a file. On Compose and a single server the OpenBao Agent writes the file directly. The service reads the file. Only the gateway talks to OpenBao itself, for transit encryption of the credential key.
  bao[(OpenBao)]
  eso[External Secrets Operator]
  agent[OpenBao Agent]
  file[Secret file]
  svc[Kionga service]
  gw[Gateway]
  bao --> eso
  bao --> agent
  eso --> file
  agent --> file
  file --> svc
  gw -. transit only .-> bao
  class bao data
  class eso,agent runtime
  class svc,gw core
```

On Kubernetes, ESO uses its `vault` provider against OpenBao, because OpenBao
speaks the same API and ESO's dedicated OpenBao provider is still an alpha.
[Reloader](https://github.com/stakater/Reloader) watches the Secrets in the
release namespace and rolls a Deployment when a Secret it mounts changes, so a
rotated value reaches the pods without a manual restart.

## The one exception: the credential key

The gateway encrypts the Hugging Face and GitHub tokens that users connect.
By default it does that with `KIONGA_CREDENTIAL_KEY`, a 32-byte key delivered
like any other secret. With the OpenBao key provider on Kubernetes, the key
stays inside OpenBao's transit engine instead: the gateway sends each value to
OpenBao to encrypt or decrypt it, and never holds the key. That is the only
place where a Kionga service talks to OpenBao directly.

Transit binds each record to its owner. The transit key is created with
`derived=true`, and the gateway passes the record's owner as the key derivation
context, so a value sealed for one user fails to open for another. The gateway
refuses to start with a transit key that ignores the context. See
[Credential key in OpenBao transit](../operations/secrets/credential-key.md).

## Sealing and key custody

OpenBao encrypts its storage with a root key, and starts sealed after every
restart: it holds the data but cannot read it until enough unseal key shares
are entered. By default Kionga's bootstrap splits the root key into five
Shamir shares, any three of which unseal OpenBao, and writes them with the
initial root token to a key file that you keep off the cluster and off the
server. Nothing in the cluster or on the server can unseal OpenBao by itself.

That makes a restart an operator task. If that is not acceptable, OpenBao can
unseal itself through another key service (auto-unseal), at the cost of
trusting that service with the root key. See
[Unseal OpenBao](../operations/secrets/unseal.md).

## Least privilege by consumer

Each consumer gets its own OpenBao policy and role, and reads only its own
paths:

- ESO in the release namespace reads the platform paths.
- ESO in the workload namespace reads `kionga/workloads/*` and
  `kionga/model-storage`, nothing else, so a workload secret can never reach a
  platform credential.
- The gateway can encrypt and decrypt with its transit key and renew its own
  token, nothing else.
- The OpenBao Agent of a Compose or single-server install reads the paths it
  renders.

Kionga also refuses `OPENBAO_*`, `BAO_*`, `VAULT_*` and `KIONGA_KEY_PROVIDER` as
credential references, whatever an allowlist says, so a registered connection
can never learn where the key service is or receive a token for it.

## One source per secret

A secret has exactly one source. When OpenBao owns a secret on Compose or a
single server, the installer refuses the same value in `.env` or the shell,
and names the variable (never the value) in its message. Two copies would mean
an operator could rotate the one no service reads.

Existing installs keep the secret source they have. A `deployment.json`
without a `secrets` block keeps the files you deliver, and a `.env` without
`KIONGA_SECRETS` keeps its secrets in `.env`, until you choose to move them.

## Why OpenBao

For secrets, Kionga picks components under licenses approved by the
[Open Source Initiative](https://opensource.org/licenses). OpenBao is a
community fork of HashiCorp Vault, run as a Linux Foundation project, and is
licensed under MPL-2.0. HashiCorp Vault itself moved to the Business Source
License, which is not an open-source license, so Kionga does not use it.

OpenBao also gives Kionga what a secret store needs on every target: the same
store and the same layout on a laptop, a single server and a cluster, integrated
Raft storage with no external database, transit encryption for the credential
key, and auto-unseal options for operators who want them.

| Component | Role in Kionga | License |
| --- | --- | --- |
| [OpenBao](https://github.com/openbao/openbao) | Stores the secrets; transit encryption of the credential key | MPL-2.0 |
| [External Secrets Operator](https://github.com/external-secrets/external-secrets) | Copies secrets from OpenBao or a cloud store into Kubernetes Secrets | Apache-2.0 |
| [Reloader](https://github.com/stakater/Reloader) | Rolls Deployments when a Secret they mount changes | Apache-2.0 |

Cloud secret stores (AWS Secrets Manager, Google Secret Manager, Azure Key
Vault) are services, not software Kionga ships. They stay available on
Kubernetes through ESO for teams that already use one. See
[Cloud secret stores](../operations/secrets/cloud-stores.md).

## Related pages

- [Secrets management guides](../operations/secrets/index.md)
- [Secrets reference](../reference/secrets.md)
- [Open source and licensing](open-source.md)
- [OpenBao documentation](https://openbao.org/docs/)
