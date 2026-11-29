---
description: Use AWS Secrets Manager, Google Secret Manager or Azure Key Vault instead of OpenBao as the store External Secrets Operator reads Kionga's platform secrets from.
---

# Use a cloud secret store

OpenBao is Kionga's default secret store. If your team already keeps secrets in
AWS Secrets Manager, Google Secret Manager or Azure Key Vault, Kionga on
Kubernetes can read its platform secrets from there instead, through External
Secrets Operator (ESO). The pods still read files; only the store behind ESO
changes.

A cloud store is a hosted service, not open-source software that Kionga ships.
The transit option for the [credential key](credential-key.md) needs OpenBao,
so with a cloud store the gateway keeps `KIONGA_CREDENTIAL_KEY` as a secret
file. An existing install that already uses a cloud store keeps it:
`secretStore.openbao.enabled` is off unless your values turn it on.

!!! info "Available in a later release"
    The `secretStore.openbao` values and `install.sh --skip openbao` are not in
    deploy v0.2.1 or earlier. With that release, a cloud store works without
    them.

## Before you begin

- A cluster prepared as in [Deploy on Kubernetes](../managed-kubernetes.md#before-you-begin),
  with External Secrets Operator installed. `deploy/helm/prerequisites/install.sh --skip openbao`
  installs it without OpenBao.
- Workload identity set up for your cloud, as in your provider guide:
  [Amazon EKS](../providers/aws-eks.md), [Google GKE](../providers/gcp-gke.md) or
  [Azure AKS](../providers/azure-aks.md).
- The Kionga secrets created in your cloud store, with the keys listed in
  [Deploy on Kubernetes](../managed-kubernetes.md#before-you-begin).

## Connect the cloud store

1. **Create a read-only identity** for the Kubernetes service account
   `kionga-secret-reader` in `kionga-system`, allowed to read only the Kionga
   secrets. Your provider guide lists the exact permissions.

2. **Edit the store example for your cloud** and replace its placeholders:

    | Cloud | Example | Placeholders |
    | --- | --- | --- |
    | AWS Secrets Manager | `deploy/helm/secretstore-aws.example.yaml` | The IAM role ARN and the region |
    | Google Secret Manager | `deploy/helm/secretstore-gcp.example.yaml` | The project, the cluster name and its location |
    | Azure Key Vault | `deploy/helm/secretstore-azure.example.yaml` | The managed identity's client ID and the vault name |

    Each example creates the `kionga-secret-reader` service account and a
    SecretStore named `kionga-store`. They do not create cloud IAM bindings.

3. **Apply the store:**

    ```bash
    kubectl --context CONTEXT apply -f deploy/helm/secretstore-aws.example.yaml
    ```

4. **Set the chart values.** Leave `secretStore.openbao.enabled` off, keep
   `externalSecrets.enabled: true` and `storeName: kionga-store`, and map each
   key to your cloud secret in `externalSecrets.targets`:

    ```yaml
    secretStore:
      openbao:
        enabled: false
    externalSecrets:
      enabled: true
      storeName: kionga-store
      targets:
        kionga-gateway:
          - {secretKey: DATABASE_URL, remoteRef: {key: kionga/gateway, property: DATABASE_URL}}
    ```

    Here `remoteRef.key` is the name of the secret in your cloud store and
    `property` is the field inside it, when the secret holds JSON.

5. **Check and install the chart** with `deploy-kubernetes.sh`, as in
   [Deploy on Kubernetes](../managed-kubernetes.md#install-the-chart), adding
   your provider overlay after your values file.

## Verify

1. Check the store and the ExternalSecrets:

    ```bash
    kubectl --context CONTEXT -n kionga-system get secretstore kionga-store
    kubectl --context CONTEXT -n kionga-system get externalsecrets
    ```

    The store and every ExternalSecret show `Ready` as `True`.

2. Run the production verifier, as in [Verify](../managed-kubernetes.md#verify).

## Troubleshooting

| Symptom | Cause | Fix |
| --- | --- | --- |
| `preflight: externalSecrets names SecretStore kionga-store, which does not exist in kionga-system` | The store was not applied, and `secretStore.openbao.enabled` is off | Apply the store, as in step 3 |
| The store is not `Ready` | The service account cannot assume the cloud identity | Check the identity binding in your provider guide |
| An ExternalSecret is not `Ready` | The identity cannot read that secret, or `remoteRef` names a secret or field that does not exist | Check the permissions and the names in `externalSecrets.targets` |

## Related pages

- [Amazon EKS](../providers/aws-eks.md), [Google GKE](../providers/gcp-gke.md)
  and [Azure AKS](../providers/azure-aks.md)
- [Secrets management](../../concepts/secrets-management.md)
- [External Secrets Operator providers](https://external-secrets.io/latest/provider/aws-secrets-manager/)
