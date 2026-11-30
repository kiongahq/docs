---
description: Keep the key that encrypts users' stored credentials inside OpenBao transit on Kubernetes, and move existing records to it with the gateway rewrap command run as a chart Job.
---

# Keep the credential key in OpenBao transit

The gateway encrypts the Hugging Face and GitHub tokens users connect. By
default it uses `KIONGA_CREDENTIAL_KEY`, a key delivered as a secret file, so
the key sits in the gateway's memory. This guide shows you how to keep the key
inside OpenBao's transit engine instead, so the gateway asks OpenBao to encrypt
and decrypt and never holds the key, and how to convert the records stored
before the switch.

!!! info "Added in deploy v0.2.2 and platform v0.2.3"
    The gateway's OpenBao key provider (`KIONGA_KEY_PROVIDER`, the `OPENBAO_*`
    variables and `KIONGA_SIGNING_KEY`) and the `gateway rewrap` command are not
    in platform v0.2.2 or earlier, and neither are its `--job-dir`,
    `--max-rows` and `--max-bytes` flags. The `secretStore.openbao.transit` and
    `credentialRewrap` chart values are not in deploy v0.2.1 or earlier. Turn
    `secretStore.openbao.transit.enabled` on only with gateway images from
    platform v0.2.3 or later.

Transit is available on Kubernetes only, where the gateway logs in to OpenBao
with its service account token. On Compose and a single server, the credential
key stays a file that the OpenBao Agent renders, the gateway uses it directly
(`KIONGA_KEY_PROVIDER` stays `static`), and there is nothing to rewrap.

How it works:

- The bootstrap creates the transit key `kionga-credential` as a derived
  `aes256-gcm96` key, and the role `kionga-gateway`, which can only encrypt
  and decrypt with that key and renew its own token (one hour, at most 24).
- The gateway sends each record's owner as the key derivation context, so a
  value sealed for one user cannot be opened as another. It refuses to start
  with a key that ignores the context.
- The gateway does not start unless OpenBao answers, the login works and the
  key binds the context. It never falls back to a local key.
- Application sign-in tickets were signed with a key derived from
  `KIONGA_CREDENTIAL_KEY`. With transit, the gateway signs them with
  `KIONGA_SIGNING_KEY` instead, which production requires.

## Before you begin

- OpenBao installed and configured as in
  [Install and bootstrap OpenBao on Kubernetes](kubernetes.md), with the chart
  connected through `secretStore.openbao`.
- A gateway image from a platform release that includes the key provider.
- A fresh, tested backup of PostgreSQL. The conversion changes stored records.
- An administrator token for OpenBao (`BAO_TOKEN`), and `kubectl` access to the
  release namespace.
- A storage class that can provision a 1 GiB `ReadWriteOnce` volume, or a
  PersistentVolumeClaim you created in the release namespace. The conversion
  keeps its files there.

## Switch to transit

1. **Generate the signing key** in OpenBao:

    ```bash
    bash deploy/scripts/openbao-bootstrap.sh seed --kube-context CONTEXT \
      --generate gateway/KIONGA_SIGNING_KEY=base64:32
    ```

2. **Turn on transit and deliver the signing key.** In your values file, add
   `KIONGA_SIGNING_KEY` to the gateway's secrets and its target, and keep
   `KIONGA_CREDENTIAL_KEY` for now. Lists replace the defaults, so repeat every
   key:

    ```yaml
    components:
      gateway:
        secrets: [DATABASE_URL, OIDC_CLIENT_SECRET, KIONGA_INTERNAL_TOKEN, KIONGA_CREDENTIAL_KEY, KIONGA_SIGNING_KEY]
    secretStore:
      openbao:
        transit:
          enabled: true
    externalSecrets:
      targets:
        kionga-gateway:
          - {secretKey: DATABASE_URL, remoteRef: {key: gateway, property: DATABASE_URL}}
          - {secretKey: OIDC_CLIENT_SECRET, remoteRef: {key: gateway, property: OIDC_CLIENT_SECRET}}
          - {secretKey: KIONGA_INTERNAL_TOKEN, remoteRef: {key: shared, property: KIONGA_INTERNAL_TOKEN}}
          - {secretKey: KIONGA_CREDENTIAL_KEY, remoteRef: {key: gateway, property: KIONGA_CREDENTIAL_KEY}}
          - {secretKey: KIONGA_SIGNING_KEY, remoteRef: {key: gateway, property: KIONGA_SIGNING_KEY}}
    ```

    The chart then sets `KIONGA_KEY_PROVIDER=openbao`, `OPENBAO_ADDR` (the
    active server, `https://openbao-active.openbao.svc:8200`),
    `OPENBAO_TRANSIT_KEY`, `OPENBAO_AUTH_ROLE` and, with a `caBundle`,
    `OPENBAO_CACERT_FILE` on the gateway, and adds a network policy that lets
    the gateway reach OpenBao on port 8200.

3. **Upgrade the release** with `deploy-kubernetes.sh ... --apply`. New
   credentials are now sealed by transit. Records stored before the switch
   still open with `KIONGA_CREDENTIAL_KEY`, and the gateway logs:

    ```text
    credential keyring: OpenBao transit seals new credentials; KIONGA_CREDENTIAL_KEY is present for records not yet rewrapped. Run 'gateway rewrap --apply', then remove it
    ```

    Application sign-in sessions signed with the old key end; users open the
    application again to sign in.

4. **Preview the conversion.** On Kubernetes, `gateway rewrap` runs as a
   one-off Job that the chart renders from `credentialRewrap`. The Job has the
   gateway's environment, Secret mounts, service account and network access,
   and writes its files to a PersistentVolumeClaim, so they outlive the pod.
   Do not run the command with `kubectl exec` in the gateway pod: the image has
   no shell or `tar`, so its files cannot be copied out and are lost with the
   pod.

    Create an extra values file, `/secure/rewrap.yaml`:

    ```yaml
    credentialRewrap:
      enabled: true
      mode: dry-run
      jobDir: 2026-11-29-plan
    ```

    Then upgrade with it after your other values files, and follow the Job's log:

    ```bash
    bash deploy/scripts/deploy-kubernetes.sh CONTEXT kionga-system /secure/production.yaml /secure/rewrap.yaml --apply
    kubectl --context CONTEXT -n kionga-system logs -f job/kionga-rewrap-dry-run-2026-11-29-plan
    ```

    The Job is named `<release>-rewrap-<mode>-<jobDir>`. A dry run changes
    no stored credential. It still creates its `jobDir` and writes
    `progress.log`, `report.md` and `before_after.csv` there. It ends with a
    line such as
    `credential rewrap: 12 records, 12 to convert, counts map[would-convert:12]`.
    Reports hold formats, counts and record IDs (one shortened ID per
    category in `report.md`, every ID in `before_after.csv`), never tokens or
    ciphertext.

    `jobDir` names the run's folder on the volume, mounted at
    `/var/lib/kionga/credential-rewrap/<jobDir>`: 1 to 32 lowercase letters,
    digits or inner hyphens. A dry run or apply run creates the folder and
    stops if it exists, so give every run a new `jobDir`. The first run creates
    the claim `kionga-credential-rewrap` (`storage.size`, default `1Gi`) unless
    `credentialRewrap.storage.existingClaim` names yours.

5. **Convert the records.** Change the values file to `mode: apply` with a new
   `jobDir`, and upgrade again:

    ```yaml
    credentialRewrap:
      enabled: true
      mode: apply
      jobDir: 2026-11-29-apply
    ```

    ```bash
    bash deploy/scripts/deploy-kubernetes.sh CONTEXT kionga-system /secure/production.yaml /secure/rewrap.yaml --apply
    kubectl --context CONTEXT -n kionga-system logs -f job/kionga-rewrap-apply-2026-11-29-apply
    ```

    Before the first write, the run saves every row it will change to
    `snapshot.jsonl`. It then rewrites each record only if nobody changed it
    meanwhile, opens it again to check it, and records each change in
    `applied.jsonl`, which a restore reads. Both files hold ciphertext and have
    mode 0600. Every run, dry or not, also writes `progress.log`, `report.md`
    and `before_after.csv` to the folder.

    The run refuses to start when more than 100,000 records or 100 MB
    (104,857,600 bytes) would change. The log then names the size and the
    values to rerun with. To approve the larger run, set `maxRows` and
    `maxBytes` to those values with a new `jobDir`:

    ```yaml
    credentialRewrap:
      enabled: true
      mode: apply
      jobDir: 2026-11-29-apply-2
      maxRows: 150000
      maxBytes: 157286400
    ```

    The run exits with status 3 when a record could not be converted, and the
    Job shows as failed. Run it again with a new `jobDir`: records already in
    the new format are skipped. A record whose owner can't be found in the
    audit trail (`unresolved-subject`) or that no available key opens
    (`unreadable`) can't be converted. `report.md` counts them. An
    `unresolved-subject` record keeps opening only while
    `KIONGA_CREDENTIAL_KEY` stays in the gateway; after step 7 its owner
    reconnects the account.

6. **Read the report and keep a copy.** A `report` run prints the folder's
   listing and `report.md` from the claim. It uses a small image with a shell
   (default: the chart's pinned `applications.build.image`, or
   `credentialRewrap.reader.image`) that needs `/bin/sh`, `ls`, `cat`,
   `basename` and `sleep`, plus `tar` for `kubectl cp`. It mounts the claim
   read-only and nothing else: no database or OpenBao credentials. With
   `networkPolicy.enabled`, a deny-all NetworkPolicy also cuts its network. `reader.holdSeconds` keeps its pod running so you can copy the
   whole folder out:

    ```yaml
    credentialRewrap:
      enabled: true
      mode: report
      jobDir: 2026-11-29-apply
      reader:
        holdSeconds: 600
    ```

    ```bash
    bash deploy/scripts/deploy-kubernetes.sh CONTEXT kionga-system /secure/production.yaml /secure/rewrap.yaml --apply
    kubectl --context CONTEXT -n kionga-system logs -f job/kionga-rewrap-report-2026-11-29-apply
    kubectl --context CONTEXT -n kionga-system get pods -l job-name=kionga-rewrap-report-2026-11-29-apply
    kubectl --context CONTEXT -n kionga-system cp kionga-system/POD:/var/lib/kionga/credential-rewrap/2026-11-29-apply ./2026-11-29-apply
    ```

    Replace `POD` with the pod name. The copy includes the snapshot, which
    holds ciphertext: store it as you store database backups.

7. **Turn the Job off and remove the credential key from the gateway.** When
   a dry run shows nothing left to convert, or only records that can't be
   converted, set `credentialRewrap.enabled: false`, drop
   `KIONGA_CREDENTIAL_KEY` from `components.gateway.secrets` and from the
   `kionga-gateway` target, and upgrade again. The gateway logs
   `credential keyring: OpenBao transit; no credential key in the gateway`.

    Always turn `credentialRewrap` off before an upgrade that changes the
    gateway image or configuration. A Job's pod template cannot change, so
    such an upgrade fails with `field is immutable` while a rewrap Job is
    rendered. The claim stays when the feature is off or the release is
    uninstalled, so a snapshot is never deleted with its Job. Delete the claim
    yourself once no restore can be needed.

## Undo a conversion

A `restore` run puts back the ciphertext an apply run replaced, from that run's
`applied.jsonl` on the claim. It reads only that file. Rows that changed since
the apply run, for example because a user reconnected an account, are left
alone and counted. The old ciphertext opens only with `KIONGA_CREDENTIAL_KEY`,
so restore before step 7, or deliver the key to the gateway again first.

```yaml
credentialRewrap:
  enabled: true
  mode: restore
  jobDir: 2026-11-29-apply
```

```bash
bash deploy/scripts/deploy-kubernetes.sh CONTEXT kionga-system /secure/production.yaml /secure/rewrap.yaml --apply
kubectl --context CONTEXT -n kionga-system logs -f job/kionga-rewrap-restore-2026-11-29-apply
```

It ends with `credential rewrap restore: N rows restored, M skipped because
they changed since`. If the claim is gone, your PostgreSQL backup is the way
back.

## Verify

1. Run a dry run as in step 4, with a new `jobDir`. It reports no records to convert, apart from any that step 5 could not convert.
2. In the console, open **Settings > Hugging Face account** for a user who had
   connected an account. It still shows the account as connected.
3. Connect a new account, then read the gateway log. No
   `credential keyring:` error appears.

## Troubleshooting

| Symptom | Cause | Fix |
| --- | --- | --- |
| Helm fails with `secretStore.openbao.transit needs KIONGA_SIGNING_KEY in components.gateway.secrets` | Transit is on, and the gateway's secrets do not list the signing key | Add it, as in step 2 |
| The gateway exits with `production KIONGA_KEY_PROVIDER=openbao requires KIONGA_SIGNING_KEY` | The Secret has no signing key | Seed it (step 1) and add its target (step 2) |
| The gateway exits with `production KIONGA_SIGNING_KEY must be at least 32 characters and not a development default` | The signing key is short, or contains `local` or `change-me` | Rotate it with `--rotate gateway/KIONGA_SIGNING_KEY=base64:32` |
| The gateway exits with `credential keyring: KIONGA_KEY_PROVIDER=openbao: openbao login failed: ...` | OpenBao is sealed or unreachable, or the role does not match the gateway's service account | See [Troubleshooting](../troubleshooting.md#the-gateway-cannot-reach-openbao-transit) |
| The gateway exits with `openbao transit key "<name>" ignores the derivation context` | The transit key was not created with `derived=true` | Create a derived key with another name, and set it in `secretStore.openbao.transit.key` |
| Users see `Credential encryption is temporarily unavailable. Please retry` | OpenBao stopped answering after the gateway started | Unseal OpenBao, or restore the network path to it |
| The apply Job fails with `rewrap: snapshot would exceed the backfill limits: N rows, about B bytes (limits ...); ask the operator to approve the larger run, then rerun gateway rewrap --apply with --max-rows R --max-bytes S` | More than `maxRows` records (default 100,000) or `maxBytes` bytes (default 104,857,600) would change. Nothing was written | Once the larger run is approved, set `credentialRewrap.maxRows` to `R` and `maxBytes` to `S` with a new `jobDir`, as in step 5 |
| A rewrap Job fails with `create job directory /var/lib/kionga/credential-rewrap/<jobDir> ...: file exists` | An earlier run used that `jobDir` | Set a new `jobDir` |
| An upgrade fails with `field is immutable` on a `<release>-rewrap-...` Job | A rewrap Job is still rendered, and the upgrade changes the gateway image or configuration, or the same `mode` and `jobDir` with other values | Set `credentialRewrap.enabled: false`, upgrade, then make the change. To rerun a step, use a new `jobDir` |
| Helm fails with `preflight: credentialRewrap.mode=restore reads PersistentVolumeClaim kionga-credential-rewrap, which does not exist in kionga-system. Run dry-run or apply first; they create it.` | `restore` and `report` read the claim that `dry-run` and `apply` create, and it is missing | Run `dry-run` or `apply` first, or name your claim in `credentialRewrap.storage.existingClaim` |
| `rewrap restore: open .../applied.jsonl: no such file or directory` | That `jobDir` was a dry run, or an apply run that changed nothing | Use the `jobDir` of the apply run that changed records |

## Related pages

- [Secrets reference: gateway variables](../../reference/secrets.md#gateway-key-provider-variables)
- [Secrets reference: credential rewrap](../../reference/secrets.md#credential-rewrap)
- [Install and bootstrap OpenBao on Kubernetes](kubernetes.md)
- [Import a Hugging Face model: set the credential key](../../guides/huggingface.md#set-the-credential-key)
- [Production readiness](../production-operations.md)
- [OpenBao transit engine](https://openbao.org/docs/secrets/transit/)
