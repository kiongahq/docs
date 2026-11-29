---
description: Keep the key that encrypts users' stored credentials inside OpenBao transit on Kubernetes, and move existing records to it with the gateway rewrap command.
---

# Keep the credential key in OpenBao transit

The gateway encrypts the Hugging Face and GitHub tokens users connect. By
default it uses `KIONGA_CREDENTIAL_KEY`, a key delivered as a secret file, so
the key sits in the gateway's memory. This guide shows you how to keep the key
inside OpenBao's transit engine instead, so the gateway asks OpenBao to encrypt
and decrypt and never holds the key, and how to convert the records stored
before the switch.

!!! info "Available in a later release"
    The gateway's OpenBao key provider (`KIONGA_KEY_PROVIDER`, the `OPENBAO_*`
    variables and `KIONGA_SIGNING_KEY`) and the `gateway rewrap` command are not
    in platform v0.2.2 or earlier. The `secretStore.openbao.transit` chart values
    are not in deploy v0.2.1 or earlier. Until a platform release includes the
    key provider, leave `secretStore.openbao.transit.enabled` off.

Transit is available on Kubernetes only, where the gateway logs in to OpenBao
with its service account token. On Compose and a single server, the credential
key stays a file that the OpenBao Agent renders.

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

4. **Preview the conversion.** `gateway rewrap` without `--apply` changes
   nothing and reports what it would convert:

    ```bash
    kubectl --context CONTEXT -n kionga-system exec deployment/kionga-gateway -- /service rewrap
    ```

    It ends with a line such as
    `credential rewrap: 12 records, 12 to convert, counts map[would-convert:12]`.
    Reports hold formats and counts only, never tokens.

5. **Convert the records.**

    ```bash
    kubectl --context CONTEXT -n kionga-system exec deployment/kionga-gateway -- /service rewrap --apply
    ```

    Before the first write, the command saves every row it will change to a
    job folder (default `/tmp/kionga-credential-rewrap-<time>` in the pod), then
    rewrites each record only if nobody changed it meanwhile, opens it again to
    check it, and ends with `report.md` and `before_after.csv` in the same
    folder. It refuses a run of more than 100,000 records or 100 MB.

    The job folder lives in the pod's temporary storage and goes away when the
    pod is replaced. `--restore <job folder>/applied.jsonl` puts the old
    ciphertext back, but only from the same pod; after that, your PostgreSQL
    backup is the way back.

    The command exits with status 3 when a record could not be converted. Run
    it again: records already in the new format are skipped. A record whose
    owner can't be found in the audit trail (`unresolved-subject`) or that no
    available key opens (`unreadable`) can't be converted. `report.md` counts
    them. An `unresolved-subject` record keeps opening only while
    `KIONGA_CREDENTIAL_KEY` stays in the gateway; after step 6 its owner
    reconnects the account.

6. **Remove the credential key from the gateway.** When the preview shows
   nothing left to convert, or only records that can't be converted, drop `KIONGA_CREDENTIAL_KEY` from
   `components.gateway.secrets` and from the `kionga-gateway` target, and
   upgrade again. The gateway logs
   `credential keyring: OpenBao transit; no credential key in the gateway`.

## Verify

1. Run the preview from step 4. It reports no records to convert, apart from any that step 5 could not convert.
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
| `rewrap: snapshot would exceed the backfill limits` | More than 100,000 records or 100 MB would change | The command has no setting to raise the limits. Report the size on the platform issue tracker before you convert |

## Related pages

- [Secrets reference: gateway variables](../../reference/secrets.md#gateway-key-provider-variables)
- [Install and bootstrap OpenBao on Kubernetes](kubernetes.md)
- [Import a Hugging Face model: set the credential key](../../guides/huggingface.md#set-the-credential-key)
- [Production readiness](../production-operations.md)
- [OpenBao transit engine](https://openbao.org/docs/secrets/transit/)
