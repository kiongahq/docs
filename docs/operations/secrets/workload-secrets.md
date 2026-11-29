---
description: Keep an application's or function's credentials in OpenBao and deliver them to the workload namespace with External Secrets Operator, so a rotation rolls the workload.
---

# Give workloads secrets from OpenBao

Applications and functions on Kubernetes load credentials from Kubernetes
Secrets in the workload namespace. This guide shows you how to keep those values
in OpenBao instead and let External Secrets Operator (ESO) create the Secrets.
When a value changes in OpenBao, ESO updates the Secret, and the operator rolls
the workload because it hashes the Secret's data into the pods.

!!! info "Available in a later release"
    The workload SecretStore (`secretStore.openbao.workspace`) and
    `deploy/helm/externalsecret-workload.example.yaml` are not in deploy v0.2.1
    or earlier.

Workload secrets live under `kionga/workloads/` in OpenBao. The store in the
workload namespace logs in with its own role, which reads only
`kionga/workloads/*` and `kionga/model-storage`, so a workload secret can never
reach a platform credential.

## Before you begin

- OpenBao installed and configured as in
  [Install and bootstrap OpenBao on Kubernetes](kubernetes.md).
- An administrator token for OpenBao (`BAO_TOKEN`), and `kubectl` access to the
  workload namespace (`kionga-workloads` by default).
- The application or function that will use the secret, or its name. See
  [Deploy applications](../../guides/applications.md#secrets).

## Deliver a workload secret

1. **Turn on the workload store.** In your values file:

    ```yaml
    secretStore:
      openbao:
        enabled: true
        workspace:
          enabled: true
    ```

    Upgrade the release. The chart creates a SecretStore named `kionga-store`
    and the `kionga-openbao-reader` service account in the workload namespace.

2. **Write the value into OpenBao** under a path for the workload, for example
   `workloads/billing`. Put the value in a file at
   `DIR/workloads/billing/API_TOKEN`, mode 600, then:

    ```bash
    bash deploy/scripts/openbao-bootstrap.sh seed --kube-context CONTEXT --from-dir DIR
    ```

    Delete `DIR` afterwards.

3. **Create the ExternalSecret.** Copy
   `deploy/helm/externalsecret-workload.example.yaml`, set the names, and apply
   it:

    ```yaml
    apiVersion: external-secrets.io/v1
    kind: ExternalSecret
    metadata:
      name: billing-api
      namespace: kionga-workloads
    spec:
      refreshInterval: 1h
      secretStoreRef: {name: kionga-store, kind: SecretStore}
      target:
        name: billing-api
        creationPolicy: Owner
        deletionPolicy: Retain
        template:
          metadata:
            labels:
              kionga.dev/workload-secret: "true"
      data:
        - {secretKey: API_TOKEN, remoteRef: {key: workloads/billing, property: API_TOKEN}}
    ```

    ```bash
    kubectl --context CONTEXT apply -f billing-api.yaml
    ```

    The label `kionga.dev/workload-secret=true` is required: Kionga mounts a
    Secret into a workload only when it carries it. Each `secretKey` becomes an
    environment variable of the workload.

4. **Reference the Secret** from the application or function by its name,
   `billing-api`: `secret_refs` in the API, `--secret` in the CLI, or
   `spec.secretRefs` on the resource.

    ```bash
    kionga apps update billing --secret billing-api --wait
    ```

To rotate the value later, write it again with `--overwrite` (see
[Seed and rotate secrets](rotate.md)). The workload rolls after ESO's next
refresh.

## Verify

1. Check the ExternalSecret and the Secret's label:

    ```bash
    kubectl --context CONTEXT -n kionga-workloads get externalsecret billing-api
    kubectl --context CONTEXT -n kionga-workloads get secret billing-api --show-labels
    ```

    The ExternalSecret is `Ready`, and the Secret shows
    `kionga.dev/workload-secret=true`.

2. Check that the application is ready, as in
   [Deploy applications](../../guides/applications.md).

## Troubleshooting

| Symptom | Cause | Fix |
| --- | --- | --- |
| The ExternalSecret is not `Ready` and its events mention permission denied | The path is outside `workloads/`, or the workload store is not on | Keep workload values under `kionga/workloads/`, and set `secretStore.openbao.workspace.enabled` |
| The application fails with the reason `SecretNotAllowed` | The Secret lacks the `kionga.dev/workload-secret=true` label | Set the label in `target.template.metadata.labels`, as in step 3 |
| The application fails with the reason `SecretNotFound` | ESO has not created the Secret yet, or the names differ | Check the ExternalSecret's status and `target.name` |
| The workload keeps the old value | ESO has not refreshed yet | Wait for `refreshInterval`, or annotate the ExternalSecret with `force-sync`, as in [Seed and rotate secrets](rotate.md) |

## Related pages

- [Deploy applications: secrets](../../guides/applications.md#secrets)
- [Run functions on Kubernetes](../../guides/functions.md)
- [Seed and rotate secrets](rotate.md)
- [Secrets reference](../../reference/secrets.md#kubernetes-kv-layout)
