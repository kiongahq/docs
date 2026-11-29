---
icon: material/kubernetes
description: Install Kionga on a managed Kubernetes cluster with the Helm chart, external dependencies, private images and secrets from OpenBao or a cloud secret store.
---

# Deploy on Kubernetes

This guide shows you how to install Kionga on a managed Kubernetes cluster with
the Helm chart in `deploy/helm/kionga`. It is the deployment for teams: it runs
the control plane with multiple replicas and provisions per-user notebooks,
IDE workspaces, agents, applications, functions and model endpoints in a separate
namespace.

The chart installs Kionga's own components:

| Component | Replicas | Role |
| --- | --- | --- |
| Gateway | 3, autoscaled up to 10 | Console, API and workspace routing |
| Operator | 2, with leader election | Creates workspace, agent, application, function and model endpoint workloads, and scales them |
| Integration worker | 2 | Consumes platform events from Kafka |
| Feature gateway | 2 | Online feature lookups |
| Storage proxy | 2 | Object storage access for workspaces |
| Trace proxy | 2 | Agent and LLM tracing |

Every component has a disruption budget, a rolling update that keeps all
replicas available, and topology spread constraints. These help availability
but do not replace redundant dependencies.

For provider-specific steps, see [Amazon EKS](providers/aws-eks.md),
[Google GKE](providers/gcp-gke.md) or [Azure AKS](providers/azure-aks.md).

## Before you begin

**Cluster**

- Managed Kubernetes 1.29 or later, still supported by your provider, with at
  least three Ready nodes across two or more zones. Use node architectures your
  images support.
- A CNI that enforces NetworkPolicy, cluster DNS, metrics-server and an ingress
  controller.
- An encrypted StorageClass that allows volume expansion, and tested volume
  snapshots.
- For secrets: OpenBao, [External Secrets Operator](https://external-secrets.io/)
  with the `external-secrets.io/v1` API, and Reloader.
  `deploy/helm/prerequisites/install.sh` installs all three; see
  [Install and bootstrap OpenBao on Kubernetes](secrets/kubernetes.md). A cloud
  secret store can replace OpenBao; see
  [Use a cloud secret store](secrets/cloud-stores.md).
- For `monitoring.enabled`: the Prometheus Operator and kube-state-metrics.
- For applications, functions, request-based autoscaling and model endpoints:
  cert-manager, KEDA with its HTTP add-on, KServe and wildcard DNS. See
  [Kubernetes prerequisites](kubernetes-prerequisites.md).

**Dependencies you operate**

- PostgreSQL (with TLS) and Redis, both redundant and private.
- S3-compatible object storage.
- Kafka and Kafka REST.
- The engines you offer, such as MLflow and Prefect. Functions, applications and
  pipelines on Kubernetes need no separate engine: Kionga runs functions and
  applications itself, and container pipeline steps run as Kubernetes Jobs.

The chart does not install databases or engines, and it does not install GPU
drivers, GPU node pools or cloud IAM.

**DNS and TLS**

- A console hostname, for example `console.example.com`, with a TLS Secret or
  certificate automation.
- For browser workspaces: a wildcard name such as `*.workspaces.example.com`
  pointing at the ingress, and a wildcard certificate. The console and
  workspace hosts must share a registrable domain so that workspace cookies
  stay first-party while each workspace has its own origin.

**Identity**

- An OIDC identity provider with HTTPS endpoints that issues RS256-signed
  tokens. Register a client with the callback
  `https://<console-host>/auth/callback`.

**Access**

- A cluster-administrator identity for the one-time bootstrap, and a narrower
  deploy identity afterwards.
- `kubectl`, Helm and Python 3 on the machine you deploy from, and a checkout
  of the `deploy` repository. Run commands from the folder that holds `deploy/`.
- A GitHub token with only the `read:packages` scope for the private
  `ghcr.io/kiongahq` images, and the image digests of the release you deploy.

**Secrets**

Store these in OpenBao, the default secret store, or in your cloud secret
store, never in Helm values or command arguments. External Secrets Operator
creates the Kubernetes Secrets from them:

| Kubernetes Secret | Keys | OpenBao paths in the example values |
| --- | --- | --- |
| `kionga-gateway` | `DATABASE_URL`, `OIDC_CLIENT_SECRET`, `KIONGA_INTERNAL_TOKEN`, `KIONGA_CREDENTIAL_KEY` | `gateway`, and `shared` for the internal token |
| `kionga-features` | `REDIS_URL`, `KIONGA_INTERNAL_TOKEN` | `features`, `shared` |
| `kionga-storage` | `S3_ACCESS_KEY`, `S3_SECRET_KEY`, `KIONGA_INTERNAL_TOKEN` | `storage`, `shared` |
| `kionga-tracing` | `TRACE_PROXY_KEYS` | `tracing` |

!!! info "Available in a later release"
    OpenBao as the default store, with `secretStore.openbao` in the chart and
    the OpenBao steps of `install.sh`, is not in deploy v0.2.1 or earlier. With
    deploy v0.2.1, use a cloud secret store or create the Secrets yourself.

`DATABASE_URL` must use `sslmode=verify-full`. `OIDC_CLIENT_SECRET` and
`KIONGA_INTERNAL_TOKEN` need at least 24 characters. `KIONGA_CREDENTIAL_KEY`
is the base64 encoding of exactly 32 bytes (`openssl rand -base64 32`); keep it
stable across replicas and restarts, because it encrypts users' stored personal
credentials.

## Install the chart

1. **Bootstrap the namespace and custom resources.** With the
   cluster-administrator identity:

    ```bash
    kubectl --context CONTEXT create namespace kionga-system
    kubectl --context CONTEXT label namespace kionga-system pod-security.kubernetes.io/enforce=restricted
    kubectl --context CONTEXT apply -f deploy/config/crd/
    ```

    The chart creates the workload namespace (`kionga-workloads` by default)
    with restricted pod security and a resource quota. Do not create it
    yourself, and do not share it between releases. Helm keeps it when you
    uninstall, so user workloads are never deleted silently; keeping it is not a
    backup.

    The base files in `deploy/config/crd/` cover workspaces and agents. Applications,
    functions and model deployments also need their resource definitions, which each
    platform release ships in its `config/crd` folder.
    A later chart release installs them for you. Source builds for applications
    can't run in a namespace that enforces the `restricted` level; see
    [Pod Security for builds](kubernetes-prerequisites.md#pod-security-for-builds).

2. **Create the registry pull Secret** in the release namespace (platform pods)
   and in the workload namespace (workspace and agent pods):

    ```bash
    for ns in kionga-system kionga-workloads; do
      kubectl --context CONTEXT -n "$ns" create secret docker-registry ghcr-pull \
        --docker-server=ghcr.io --docker-username=<github-user> --docker-password="$GHCR_TOKEN"
    done
    ```

    If the workload namespace does not exist yet, create this Secret there right
    after the first install. If you manage secrets with External Secrets, create
    the same `kubernetes.io/dockerconfigjson` Secret in both namespaces that way
    instead.

3. **Set up the secret store.** By default, install, bootstrap and seed
   OpenBao as in steps 1 to 4 and 6 of
   [Install and bootstrap OpenBao on Kubernetes](secrets/kubernetes.md#install-and-bootstrap).
   You end with the platform secrets in OpenBao and a values overlay that holds
   its CA certificate, `/secure/openbao-ca.yaml`.

    To use AWS Secrets Manager, Google Secret Manager or Azure Key Vault
    instead, follow [Use a cloud secret store](secrets/cloud-stores.md).

    Without External Secrets, create the Secrets in the table above yourself,
    with one key per value.

4. **Write the values overlay.** Copy `deploy/helm/production.example.yaml` to
   a protected location such as `/secure/production.yaml` and replace every
   placeholder:

    - `images`: every image as `repository@sha256:<digest>`, including
      `jupyter` and `ide`.
    - `imagePullSecrets: [{name: ghcr-pull}]`. The chart adds it to every
      platform pod and passes the name to the operator in
      `KIONGA_IMAGE_PULL_SECRETS`, which adds it to every workspace and agent
      pod.
    - `storageClass`, `ingress.className`, `ingress.host`,
      `ingress.tlsSecretName` and `ingress.controllerNamespace`.
    - `workspaceIngress.baseDomain` and `config.KIONGA_WORKSPACE_BASE_DOMAIN`:
      the same wildcard base, for example `workspaces.example.com`.
    - `config`: your OIDC endpoints, `KIONGA_ALLOWED_ORIGIN`
      (`https://<console-host>`), `OIDC_REDIRECT_URL`
      (`https://<console-host>/auth/callback`) and the engine and storage
      addresses. The example's internal URLs assume release `kionga` in
      namespace `kionga-system`.
    - `secretStore.openbao` and `externalSecrets`: the example reads every
      Secret from OpenBao, with `externalSecrets.targets` mapping each key to
      a path and field. For a cloud store, turn `secretStore.openbao.enabled`
      off and map the keys to your cloud secrets.
    - `networkPolicy.externalEgress`: explicit destinations and ports for the
      Kubernetes API server, PostgreSQL, Redis, the identity provider, Kafka
      REST, object storage and engines. Replace the example CIDR. With an empty
      list, all external traffic except DNS is denied.
    - Resource requests, limits and `workspaceQuota`, sized from measured
      workloads.

    Optional settings:

    - **Authenticated Kafka REST:** add `KAFKA_REST_TOKEN` to the `secrets`
      list of both `components.gateway` and `components.integration-worker`,
      and add the key to their Secrets. Lists in an overlay replace the
      defaults, so repeat the default keys.
    - **Break-glass administrator:** set `config.KIONGA_LOCAL_LOGIN: "true"`,
      add `KIONGA_LOCAL_PASSWORD` to the gateway's `secrets` list and Secret.
      The gateway refuses to start unless that password has at least 16
      characters and contains none of `local`, `change-me` or `password`.
    - **Workspace storage classes:** set
      `config.WORKSPACE_ALLOWED_STORAGE_CLASSES` to a comma-separated
      allowlist. See [Tenant storage](external-storage.md#tenant-storage-on-kubernetes).
    - **Monitoring:** `monitoring.enabled: true` creates ServiceMonitors for the
      gateway (port 9090), operator (port 8080) and integration worker
      (`/metrics` on port 8086), and alerts for fewer than two available
      gateway replicas and stale Kafka polling. Scraping is allowed only from
      `monitoring.namespace`. Make `monitoring.selectorLabels` match your
      Prometheus selectors.

    Create the Kafka topics your installation needs through your Kafka
    administration process; `deploy/scripts/local-topics.sh` lists them.

5. **Check the release without installing it.**

    ```bash
    bash deploy/scripts/deploy-kubernetes.sh CONTEXT kionga-system /secure/production.yaml
    ```

    The script lints and renders the chart, then checks that the namespace,
    the Kionga custom resource definitions and, when your values need them,
    the External Secrets and Prometheus Operator definitions exist. It prints
    `Inputs rendered and cluster prerequisites checked.` To layer an overlay,
    such as `/secure/openbao-ca.yaml` or a provider overlay, add it after the
    base file; later files take precedence.

6. **Install.**

    ```bash
    bash deploy/scripts/deploy-kubernetes.sh CONTEXT kionga-system /secure/production.yaml --apply
    ```

    Add the same overlays as in step 5. The script runs
    `helm upgrade --install` with `--atomic --wait` and a 15-minute timeout,
    then waits for the gateway rollout. If the install fails, Helm rolls it
    back. With external secrets on, the chart first checks that the
    SecretStore is ready; a sealed OpenBao stops the install there.

## Verify

1. Check the resources:

    ```bash
    kubectl --context CONTEXT -n kionga-system get pods,services,ingress,hpa,pdb
    kubectl --context CONTEXT -n kionga-system get externalsecrets
    ```

    Every pod is `Running` and ready, and every ExternalSecret has the
    `Ready` condition set to `True`. The gateway is ready only when it can reach PostgreSQL; the
    integration worker is ready only after a recent successful poll.

2. Run the production verifier. It needs an ID token for an administrator and
   for a provisioned normal user (bearer tokens from your identity provider,
   not Kionga API keys) in protected files, a project the user cannot access,
   and the hostname of a provisioned workspace:

    ```bash
    python3 deploy/scripts/verify-production.py \
      --context CONTEXT --namespace kionga-system \
      --origin https://console.example.com \
      --workspace-host https://workbench-0123456789abcdef0123456789abcdef.workspaces.example.com \
      --admin-token-file /secure/admin-id-token \
      --user-token-file /secure/user-id-token \
      --forbidden-project PROJECT_ID --expect-monitoring
    ```

    It checks replicas, image digests, probes, autoscaling, ingress TLS,
    namespace policies, multi-zone nodes, HTTPS, anonymous denial,
    administrator and user access, cross-project denial and workspace host
    isolation. By default it changes nothing. Add `--test-workspace-handoff` to
    create a short-lived workspace session, check its cookie and API access,
    and revoke it.

3. Complete the [production readiness checklist](production-operations.md#acceptance-checklist)
   with real identities and data. Replica counts alone do not prove failover
   works.

## How workspace access works

Each workspace gets its own hostname under the wildcard domain. The name
contains an opaque 32-character hash, so OIDC subjects never appear in DNS or
certificate logs. When a user opens a workspace, the console submits a
single-use ticket (valid for 45 seconds) in a form POST body, and the gateway
exchanges it for a 30-minute, host-only, HttpOnly cookie for that workspace.
Every request checks the user's current grant and the workspace owner.
Suspending a grant denies access, and signing out of the console revokes the
user's workspace sessions. Do not log POST bodies at the ingress. Test Host
header forwarding, the wildcard certificate and browser cookies in staging.

## Enable the Agent Designer runner

The playground and evaluations in the [Agent Designer](../guides/agent-designer.md)
need the designer runner, which is off by default. Deploying a published
version needs only `images.agent-runtime`.

1. Create the token Secret in the release namespace, or deliver it through
   `externalSecrets.targets`:

    ```bash
    kubectl -n kionga-system create secret generic kionga-agent-designer \
      --from-literal=KIONGA_DESIGNER_RUNNER_TOKEN="$(openssl rand -hex 32)"
    ```

2. Set these values and upgrade the release:

    ```yaml
    images:
      agent-runtime: ghcr.io/kiongahq/agent-runtime@sha256:<digest>
    agentDesigner:
      enabled: true
      replicas: 2          # at least 2
      maxRuns: 8           # concurrent runs per pod before it returns 429
      secretName: kionga-agent-designer
      llm: {backend: openai-compatible, model: <model served by your LLM upstream>}
    ```

The runner pods run as a non-root user on a read-only root filesystem, with no
capabilities and no service account token. Their NetworkPolicy admits only the
gateway, and lets them reach only DNS, the gateway's internal listener (8087)
and the trace-proxy (8081). Model calls use the trace-proxy's upstream
credential, so the runner holds no provider key. If you run without the
chart's NetworkPolicies, enforce the same fence yourself.

## Upgrade and roll back

**Upgrade.** Update the image digests in your overlay and run step 5 and step 6
again. Promote the same digests through staging first. Gateway replicas apply
database migrations one at a time under a PostgreSQL lock; check migration
compatibility before you upgrade.

**Rotate secrets.** Kionga reads secret files at startup. Write the new value
into the store; External Secrets Operator updates the Secret within
`externalSecrets.refreshInterval`, and Reloader rolls the Deployments that mount
it. See [Seed and rotate secrets](secrets/rotate.md). Without Reloader, restart
the components that use the Secret:

```bash
kubectl --context CONTEXT -n kionga-system rollout restart deployment/kionga-gateway
```

**Roll back.**

```bash
helm history kionga --kube-context CONTEXT -n kionga-system
helm rollback kionga REVISION --kube-context CONTEXT -n kionga-system --wait --timeout 15m
```

Rollback restores Kubernetes manifests only. It does not restore databases,
custom resource definitions, external secrets or user data. Never delete
PersistentVolumeClaims as a recovery step.

In CI, deploy with short-lived cloud credentials (OIDC federation) or a GitOps
controller rather than long-lived `kubeconfig` files or cloud keys. Never pass
secret values with `helm --set`: Helm stores release values.

## Troubleshooting

Helm renders the chart before it installs anything, so a value the chart
refuses stops `deploy-kubernetes.sh` at the lint step with the message below.
The full catalog is in [Troubleshooting](troubleshooting.md#kubernetes).

| Symptom | Cause | Fix |
| --- | --- | --- |
| `images.<name> must be an immutable repository@sha256:digest` | An image uses a tag | Pin every image, including `jupyter` and `ide`, by digest |
| `storageClass must be explicitly configured` | `storageClass` is empty | Set `storageClass` |
| `production mode is required` | `config.KIONGA_ENVIRONMENT` is not `production` | Keep `config.KIONGA_ENVIRONMENT: production` |
| `components.<name>.replicas must be at least 2` | A component has fewer than two replicas | Use two or more replicas |
| `workspaceIngress.baseDomain must match config.KIONGA_WORKSPACE_BASE_DOMAIN` | The two base domains differ | Set both to the same base domain |
| `workspaceIngress must be enabled when KIONGA_WORKSPACE_BASE_DOMAIN is configured` | A base domain is set without the workspace ingress | Enable `workspaceIngress`, or clear the base domain |
| `isolated workspace ingress requires the trusted same-origin proxy disabled` | `config.KIONGA_TRUSTED_WORKSPACE_PROXY` is `"true"` | Set it to `"false"` |
| `workspaceNamespace must differ from the control-plane namespace` | Both names are the same | Use a separate workload namespace |
| `agentDesigner.replicas must be at least 2` or `agentDesigner.secretName is required` | The designer runner is enabled with one replica or without its token Secret | Set `replicas` to 2 or more and name the Secret, as in [Enable the Agent Designer runner](#enable-the-agent-designer-runner) |
| The script stops at the namespace check or at a `NotFound` error for a custom resource definition | `deploy-kubernetes.sh` checks that the namespace, the Kionga custom resource definitions and, when your values need them, the External Secrets and Prometheus Operator definitions exist | Complete step 1 with a cluster-administrator identity, and install External Secrets Operator or the Prometheus Operator if your values need them. Then run the script again |
| `helm upgrade --install` fails and Helm rolls the release back | `--atomic --wait` with a 15-minute timeout: a pod did not become ready in time, or a hook failed | Read the events and pod logs in the release namespace, fix the cause and run step 6 again |
| Pods stay in `ImagePullBackOff` or `ErrImagePull` | The pull Secret is missing from the release namespace, the workload namespace or `imagePullSecrets` | Create `ghcr-pull` in both namespaces, as in step 2, and set `imagePullSecrets` |
| Gateway pods are not ready | The gateway reports ready only when it can reach PostgreSQL, and the network policy denies external traffic that `networkPolicy.externalEgress` does not allow | Read the gateway log, check the ExternalSecrets and add the database address and port to `networkPolicy.externalEgress` |
| The verifier prints `Acceptance failed: ExternalSecret <name> is not ready` | External Secrets Operator cannot read the value: OpenBao is sealed, or the store's identity cannot read it | See [An ExternalSecret is not Ready](troubleshooting.md#an-externalsecret-is-not-ready) |
| `preflight: SecretStore kionga-store in kionga-system is not Ready` | OpenBao is sealed, or the store cannot log in | See [Unseal OpenBao](secrets/unseal.md) and [The chart preflight refuses the SecretStore](troubleshooting.md#the-chart-preflight-refuses-the-secretstore) |
| The verifier prints `Acceptance failed: <component> replicas are not ready` or `fewer than three ready nodes` | A component has fewer ready replicas than desired, or the cluster has fewer than three Ready nodes | Read the pod events, and add capacity |
| The verifier prints `Acceptance failed: ... ingress has no TLS` or `TLS Secret <name> is incomplete` | The ingress or its certificate Secret has no `tls.crt` and `tls.key` | Create or issue the certificate Secret named in `ingress.tlsSecretName` and the workspace ingress |

## Related pages

- [Kubernetes prerequisites](kubernetes-prerequisites.md): applications,
  functions and model endpoints.
- [Secrets management](secrets/index.md): OpenBao, unsealing, rotation and
  backups.
- [Deploy applications](../guides/applications.md)
- [Managed operations](managed-operations.md): let Kionga's team run the
  install for you (Enterprise plan).
- [Production readiness](production-operations.md): monitoring, backups,
  release controls and the acceptance checklist.
- [Single sign-on](single-sign-on.md) and [Permissions](../reference/rbac.md):
  map identity provider groups to roles and provision users by OIDC subject.
- [External object storage](external-storage.md) and
  [Log export](log-export.md)
- [Troubleshooting](troubleshooting.md#kubernetes)
- [Kubernetes Secret good practices](https://kubernetes.io/docs/concepts/security/secrets-good-practices/)
- [Network policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/)
- [Pod security standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/)
- [Helm upgrade](https://helm.sh/docs/helm/helm_upgrade/)
