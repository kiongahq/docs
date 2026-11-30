---
description: Connect Kionga on Kubernetes to an OpenBao server you already operate instead of the bundled one, with the policies, roles and chart values it needs.
---

# Use an OpenBao you already run

If your organization already operates OpenBao, Kionga can use it instead of the
bundled servers. You keep initialization, unsealing, backups and upgrades in
your own procedures. Kionga's bootstrap script configures what Kionga needs in it:
the KV engine, the transit key, Kubernetes auth, and one policy and role per
consumer.

!!! info "Added in deploy v0.2.2"
    `scripts/openbao-bootstrap.sh`, the `--skip openbao` option and the
    `secretStore.openbao` chart values are not in deploy v0.2.1 or earlier.

## Before you begin

- An OpenBao server reachable over HTTPS from the cluster, and its CA
  certificate if a private CA signed its certificate.
- The OpenBao command-line tool, `bao`, on the machine you work from, and a
  token for your OpenBao that can enable mounts and write policies and auth
  roles, exported as `BAO_TOKEN`. Run the first `configure` with that token.
- If someone else runs later `configure` runs for you, give them a token with
  the narrow policy that `bash deploy/scripts/openbao-bootstrap.sh
  configure-policy` prints, with the same flags as `configure`. Your OpenBao
  administrator reviews it and applies it with their own token. See
  [The configure policy](../../reference/secrets.md#the-configure-policy).
- An address of the cluster's API server that OpenBao can reach, the API
  server's CA certificate, and the token of a service account bound to the
  `system:auth-delegator` ClusterRole. OpenBao uses that token to review the
  tokens Kionga logs in with. See
  [OpenBao Kubernetes auth](https://openbao.org/docs/auth/kubernetes/).
- The paths `kionga/` (a KV version 2 engine), `transit/` and the auth mount
  `kubernetes/` free in your OpenBao, or already used for Kionga.
- A checkout of the `deploy` repository. Run the commands from the folder that
  holds `deploy/`.

!!! info "Available in a later release"
    `configure-policy` is not in deploy v0.2.2 or earlier.

## Connect your OpenBao

1. **Install the prerequisites without OpenBao.**

    ```bash
    bash deploy/helm/prerequisites/install.sh --kube-context CONTEXT --skip openbao
    ```

    External Secrets Operator and Reloader are still installed.

2. **Configure your OpenBao for Kionga.**

    ```bash
    bash deploy/scripts/openbao-bootstrap.sh configure --addr https://bao.example.com:8200 \
      --kubernetes-host https://k8s-api.example.com:6443 \
      --kubernetes-ca-file cluster-ca.crt --token-reviewer-jwt-file reviewer.jwt
    ```

    With `--addr`, the script runs your local `bao` against that address. It
    writes the same policies and roles as for the bundled OpenBao (see
    [Roles and policies](../../reference/secrets.md#roles-and-policies)), and it
    never initializes or unseals your server. Run it again at any time: it
    changes only what differs.

3. **Seed the platform secrets** into your OpenBao, as in step 4 of
   [Install and bootstrap OpenBao on Kubernetes](kubernetes.md#install-and-bootstrap),
   with `--addr https://bao.example.com:8200` instead of `--kube-context`.

4. **Point the chart at your OpenBao.** In your values file:

    ```yaml
    secretStore:
      openbao:
        enabled: true
        server: https://bao.example.com:8200
        path: kionga
    externalSecrets:
      enabled: true
      storeName: kionga-store
    ```

    Pass your CA certificate as `secretStore.openbao.caBundle`, as in step 6 of
    [Install and bootstrap OpenBao on Kubernetes](kubernetes.md#install-and-bootstrap),
    or leave it empty when a public CA signed the certificate.

5. **For transit**, set `secretStore.openbao.transit.address` to your active
   server's address (the gateway does not follow redirects), and list your
   OpenBao's addresses in `secretStore.openbao.gatewayEgress.to`, so the
   chart's network policy lets the gateway reach it:

    ```yaml
    secretStore:
      openbao:
        transit:
          enabled: true
          address: https://bao-active.example.com:8200
        gatewayEgress:
          to:
            - ipBlock: {cidr: 192.0.2.10/32}
    ```

    See [Keep the credential key in OpenBao transit](credential-key.md) for the
    rest of the switch.

6. **Install or upgrade the chart** with `deploy-kubernetes.sh`, as in
   [Deploy on Kubernetes](../managed-kubernetes.md#install-the-chart).

To apply the store by hand instead of through the chart, edit
`deploy/helm/secretstore-openbao.example.yaml`. It creates the same reader
service account, CA ConfigMap and SecretStore.

## Verify

1. Check that your OpenBao answers:

    ```bash
    bash deploy/scripts/openbao-bootstrap.sh status --addr https://bao.example.com:8200
    ```

    It prints `initialized=true sealed=false`.

2. Check the store and the ExternalSecrets in `kionga-system`. Both show
   `Ready` as `True`.

## Troubleshooting

| Symptom | Cause | Fix |
| --- | --- | --- |
| `bao (the OpenBao CLI) is required with --addr` | The `bao` tool is not on your path | Install the OpenBao CLI |
| `--addr must be an https URL` | The address uses `http` or has a typo | Use the `https://` address of your OpenBao |
| `init manages the in-cluster servers; an OpenBao you run yourself is initialized by you` | You ran `all`, `init` or `unseal` with `--addr` | Use `configure` and `seed` only |
| `<path>/ is a <type> mount, not <type>; pick another path` | Another engine already uses `kionga/`, `transit/` or `kubernetes/` | Free the path, or use a separate OpenBao server for Kionga |
| The SecretStore is not `Ready` with a permission or login error | OpenBao cannot reach the API server, or the reviewer token lacks `system:auth-delegator` | Check `--kubernetes-host`, the CA file and the reviewer token's binding, then run `configure` again |

## Related pages

- [Install and bootstrap OpenBao on Kubernetes](kubernetes.md)
- [Secrets reference](../../reference/secrets.md)
- [Use a cloud secret store](cloud-stores.md)
- [OpenBao Kubernetes auth](https://openbao.org/docs/auth/kubernetes/)
