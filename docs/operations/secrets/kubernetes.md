---
description: Install OpenBao with the Kubernetes prerequisites, initialize and configure it, seed the platform secrets and connect the Kionga chart through External Secrets Operator.
---

# Install and bootstrap OpenBao on Kubernetes

This guide shows you how to install OpenBao in your cluster, initialize it,
store Kionga's platform secrets in it and point the Kionga chart at it. External
Secrets Operator (ESO) then creates the platform Secrets from OpenBao, and
Reloader rolls the pods when a value changes. It replaces the secret manager
steps of [Deploy on Kubernetes](../managed-kubernetes.md#install-the-chart).

!!! info "Available in a later release"
    The OpenBao, External Secrets Operator and Reloader steps of
    `helm/prerequisites/install.sh`, `scripts/openbao-bootstrap.sh` and the
    `secretStore.openbao` chart values are not in deploy v0.2.1 or earlier. Check
    the [release notes](../../changelog.md) for the deploy release that includes
    them.

The prerequisites script installs, at pinned versions:

| Component | Version | What it runs |
| --- | --- | --- |
| OpenBao | `2.7.3`, chart `0.30.8` | Three servers on integrated Raft storage in the `openbao` namespace, with TLS from a private CA that cert-manager issues. Never development mode. |
| External Secrets Operator | `2.15.0` | The controller in the `external-secrets` namespace, with its resource definitions |
| Reloader | chart `2.2.20` | Rolls Kionga Deployments in the release namespace when a Secret they mount changes. It gets a Role there and no ClusterRole. |

## Before you begin

- A cluster that meets [Deploy on Kubernetes](../managed-kubernetes.md#before-you-begin),
  and a cluster-administrator identity for the prerequisites.
- `kubectl`, Helm, Python 3 and `openssl` on the machine you work from, and a
  checkout of the `deploy` repository. Run the commands from the folder that
  holds `deploy/`.
- A private place for the OpenBao key file, outside the cluster and outside any
  Git checkout: an encrypted volume or a password manager you can export to a
  file. The file receives the unseal key shares and the initial root token.
- Three to five people who will each hold one unseal key share.
- The values you will store: the PostgreSQL URL, the identity provider's client
  secret, the Redis URL, the object store keys and the trace proxy's project key
  hashes. See [Secrets reference](../../reference/secrets.md#kubernetes-kv-layout).

## Install and bootstrap

1. **Install the prerequisites.** With the cluster-administrator identity:

    ```bash
    bash deploy/helm/prerequisites/install.sh --kube-context CONTEXT
    ```

    Add `--dry-run` to print the commands without running them. Every step is
    `helm upgrade --install` or `kubectl apply`, so you can run it again to
    upgrade. Useful options:

    - `--skip NAME` leaves out a component you already run (`cert-manager`,
      `keda`, `keda-http`, `kserve`, `openbao`, `external-secrets` or
      `reloader`). To use your own OpenBao, see
      [Use an OpenBao you already run](existing-openbao.md).
    - `--openbao-values FILE` adds OpenBao chart values after the bundled ones,
      for example a storage class, resources or a seal stanza. A list in your
      file replaces the bundled list of the same name, so repeat every entry
      you keep.
    - `--kionga-namespace NS` names the release namespace Reloader watches
      (default `kionga-system`).

    The script ends with `OpenBao is installed and sealed.` The OpenBao pods run
    but are not ready until you unseal them in the next step.

2. **Initialize, unseal and configure OpenBao.**

    ```bash
    bash deploy/scripts/openbao-bootstrap.sh all --kube-context CONTEXT \
      --key-file /secure/kionga-openbao-init.json --ca-out openbao-ca.crt
    ```

    The command does four things, and each reads the current state first, so
    running it again changes nothing:

    - **Initialize** (only when OpenBao is not initialized yet). It splits the
      root key into five Shamir shares, any three of which unseal OpenBao
      (`--key-shares` and `--key-threshold` change the split), and writes them
      with the root token to the key file with mode 600. It refuses to
      overwrite an existing file, and the file's folder must exist.
    - **Unseal** every server, the first one first, so the others join its Raft
      cluster.
    - **Configure** the KV version 2 engine at `kionga/`, the transit key
      `kionga-credential`, Kubernetes auth, and one policy and role for each
      consumer. See [Roles and policies](../../reference/secrets.md#roles-and-policies).
    - **Write the CA certificate** that signed OpenBao's server certificate to
      `openbao-ca.crt`. It is public; the chart needs it to trust OpenBao.

3. **Secure the key file and the root token.** Give each share holder one share
   and keep the key file only where you planned in
   [Before you begin](#before-you-begin). Nothing in the cluster can unseal
   OpenBao without three shares.

    The root token can do anything in OpenBao. Create an administrator policy
    and token of your own (see
    [OpenBao policies](https://openbao.org/docs/concepts/policies/)), then revoke
    the root token. From then on, export your token as `BAO_TOKEN` before you
    run `openbao-bootstrap.sh`; without it, the script uses the root token from
    the key file.

4. **Seed the platform secrets.** Put each value you choose in its own file
   under a private folder, at `DIR/<path>/<KEY>`:

    ```bash
    umask 077
    mkdir -p /secure/kionga-seed/gateway /secure/kionga-seed/features \
      /secure/kionga-seed/storage /secure/kionga-seed/tracing
    # One value per file, with no trailing newline. read -s takes the value
    # without echoing it, and keeps it out of shell history:
    IFS= read -rs value && printf '%s' "$value" > /secure/kionga-seed/gateway/DATABASE_URL; unset value
    ```

    You can also write each file with an editor. Never type a value into a
    command line: it stays in your shell history.

    The files Kionga needs, under the seed folder:

    ```text
    gateway/DATABASE_URL
    gateway/OIDC_CLIENT_SECRET
    features/REDIS_URL
    storage/S3_ACCESS_KEY
    storage/S3_SECRET_KEY
    tracing/TRACE_PROXY_KEYS
    ```

    Then write them, and let the script generate the internal token and the
    credential key:

    ```bash
    bash deploy/scripts/openbao-bootstrap.sh seed --kube-context CONTEXT \
      --key-file /secure/kionga-openbao-init.json --from-dir /secure/kionga-seed \
      --generate shared/KIONGA_INTERNAL_TOKEN=hex:24 \
      --generate gateway/KIONGA_CREDENTIAL_KEY=base64:32
    ```

    Values travel to OpenBao on standard input and never appear in output or
    command arguments. `--generate` writes a value only when the key is absent,
    and `--from-dir` keeps keys that already exist unless you add
    `--overwrite`. Delete the seed folder afterwards.

5. **Point the chart at OpenBao.** Copy `deploy/helm/production.example.yaml` to
   your values file, as in
   [Deploy on Kubernetes](../managed-kubernetes.md#install-the-chart). Its
   secret settings already use OpenBao:

    ```yaml
    secretStore:
      openbao:
        enabled: true
        server: https://openbao.openbao.svc:8200
        path: kionga
        workspace:
          enabled: true
    externalSecrets:
      enabled: true
      storeName: kionga-store
      refreshInterval: 1h
      targets:
        kionga-gateway:
          - {secretKey: DATABASE_URL, remoteRef: {key: gateway, property: DATABASE_URL}}
          # ... one entry per key, as in the example
    ```

    `remoteRef.key` is the path under `kionga/` and `remoteRef.property` is the
    field. `secretStore.openbao.workspace.enabled` adds a second store in the
    workload namespace, for [workload secrets](workload-secrets.md) and the
    model storage reader.

6. **Give the chart the CA certificate.** `deploy-kubernetes.sh` takes values
   files only, so turn the certificate into a small overlay:

    ```bash
    { printf 'secretStore:\n  openbao:\n    caBundle: |\n'; sed 's/^/      /' openbao-ca.crt; } \
      > /secure/openbao-ca.yaml
    ```

    With plain Helm, `--set-file secretStore.openbao.caBundle=openbao-ca.crt`
    does the same.

7. **Check and install the chart** with the overlay after your values file:

    ```bash
    bash deploy/scripts/deploy-kubernetes.sh CONTEXT kionga-system /secure/production.yaml /secure/openbao-ca.yaml
    bash deploy/scripts/deploy-kubernetes.sh CONTEXT kionga-system /secure/production.yaml /secure/openbao-ca.yaml --apply
    ```

    On a live install, the chart's preflight checks that the SecretStore exists
    and is `Ready` before it changes anything. A sealed OpenBao makes the store
    not ready, and the preflight then prints the unseal command.

## Network paths

The chart's network policies cover the release namespace. If you also enforce
policies in the `openbao` or `external-secrets` namespaces, allow these paths:

| From | To | Why |
| --- | --- | --- |
| ESO controller (`external-secrets`) | `openbao.openbao.svc`, port 8200 | Reads the secrets |
| OpenBao servers | The Kubernetes API server | Reviews the service account tokens ESO and the gateway log in with |
| OpenBao servers | Each other, ports 8200 and 8201 | Raft replication and request forwarding |
| Gateway (with transit) | `openbao-active.openbao.svc`, port 8200 | Encrypts and decrypts the credential key. The chart creates this egress rule. |

## Verify

1. Check that every OpenBao server is initialized and unsealed:

    ```bash
    bash deploy/scripts/openbao-bootstrap.sh status --kube-context CONTEXT
    ```

    Each line reads `openbao-<n> initialized=true sealed=false`.

2. Check the store and the synced Secrets:

    ```bash
    kubectl --context CONTEXT -n kionga-system get secretstore kionga-store
    kubectl --context CONTEXT -n kionga-system get externalsecrets
    ```

    The store and every ExternalSecret show `Ready` as `True`. Never print a
    Secret's values to check it.

3. Check that the gateway is ready, as in
   [Verify](../managed-kubernetes.md#verify).

## Troubleshooting

Messages from the bootstrap script start with `openbao-bootstrap:`. For a
sealed OpenBao, an ExternalSecret that is not ready and preflight refusals, see
[Troubleshooting](../troubleshooting.md#secrets-and-openbao).

| Symptom | Cause | Fix |
| --- | --- | --- |
| `no OpenBao server pods in namespace openbao; run helm/prerequisites/install.sh first` | The prerequisites did not install OpenBao, or you skipped it | Run step 1 without `--skip openbao`, or pass `--addr` for your own OpenBao |
| `<n> of 3 OpenBao servers are running; check: kubectl -n openbao get pods` | A server pod is pending, for example on storage or scheduling | Read the pod events, fix the cause and run the command again |
| `<path> exists; refusing to overwrite key material` | The key file already exists | Keep that file. Use it with `unseal`, or pick another path for a new cluster |
| `already initialized and there is no key file at <path>` | OpenBao was initialized before, and the key file is not at that path | Pass the key file you received at initialization. Without three shares the data cannot be opened |
| `<pod> stayed sealed after 6 attempts` | A server did not accept the shares or did not join the cluster | Read `kubectl -n openbao logs <pod>`, then run `unseal` again |
| `set BAO_TOKEN or pass --key-file` | The script has no token | Export `BAO_TOKEN`, or pass the key file while the root token is still valid |
| `kionga/ is KV version 1; Kionga needs KV v2` | A KV version 1 engine already uses the `kionga/` path | Move that engine, or use a separate OpenBao for Kionga |
| `transit key kionga-credential exists but is not a derived aes256-gcm96 key` | A transit key with that name was created without `derived=true` | Keep it, create a key with another name, and set that name in `secretStore.openbao.transit.key` |

## Related pages

- [Unseal OpenBao](unseal.md)
- [Seed and rotate secrets](rotate.md)
- [Back up and restore OpenBao](backup.md)
- [Secrets reference](../../reference/secrets.md)
- [Deploy on Kubernetes](../managed-kubernetes.md)
- [Secrets management](../../concepts/secrets-management.md)
- [OpenBao Kubernetes auth](https://openbao.org/docs/auth/kubernetes/)
- [External Secrets Operator](https://external-secrets.io/)
