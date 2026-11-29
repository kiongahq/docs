---
description: Back up OpenBao with Raft snapshots and keep the unseal key file recoverable, on Kubernetes and on a single server, and restore a snapshot.
---

# Back up and restore OpenBao

OpenBao holds every platform secret and, with transit, the key that protects
users' stored credentials. This guide shows you how to take a Raft snapshot,
where to keep it, and how to restore it. A snapshot is the supported backup:
do not copy the data volume of a running server.

!!! info "Available in a later release"
    The bundled OpenBao is not in deploy v0.2.1 or earlier.

A backup has two parts, and you need both to recover:

| Part | What it holds | Where to keep it |
| --- | --- | --- |
| Raft snapshot | OpenBao's storage, still encrypted with its root key | Your backup storage, encrypted, with the same retention as your database backups |
| Key file, or the key shares | The shares that decrypt the root key | Separate from the snapshots, with the share holders, so no single copy opens a snapshot |

A snapshot without the shares cannot be opened. Shares without a snapshot open
nothing after the storage is lost.

## Before you begin

- The `bao` command-line tool on the machine you work from, for Kubernetes.
  Use the same minor version as the server (2.7).
- A token whose policy can read the Raft snapshot endpoint, exported as
  `BAO_TOKEN`. Your administrator token works.
- On Kubernetes, the CA certificate the bootstrap wrote (`openbao-ca.crt`). On
  a single server, a shell as the user that runs `vm/up.py`.
- An unsealed OpenBao. See [Unseal OpenBao](unseal.md).

## Take a snapshot

1. **Open a connection to the active server.**

    === "Kubernetes"

        In a separate terminal, forward a local port to the active server:

        ```bash
        kubectl --context CONTEXT -n openbao port-forward svc/openbao-active 8200:8200
        ```

        The server certificate names `127.0.0.1`, so TLS verification works
        through the forward.

    === "Single server"

        Nothing to open: the next step runs the command inside the `openbao`
        container, which publishes no port.

2. **Save the snapshot.**

    === "Kubernetes"

        ```bash
        export BAO_ADDR=https://127.0.0.1:8200 BAO_CACERT=openbao-ca.crt
        bao operator raft snapshot save "kionga-openbao-$(date +%Y%m%d).snap"
        ```

    === "Single server"

        ```bash
        printf '%s\n' "$BAO_TOKEN" | docker exec -i kionga-public-openbao-1 sh -c \
          'IFS= read -r BAO_TOKEN; export BAO_TOKEN; bao operator raft snapshot save /tmp/kionga.snap >/dev/null && cat /tmp/kionga.snap; rm -f /tmp/kionga.snap' \
          > "kionga-openbao-$(date +%Y%m%d).snap"
        ```

        `kionga-public-openbao-1` is the container Compose creates for the
        `openbao` service of the `kionga-public` project; check the name with
        `docker ps`. The token travels on standard input, not in the command
        line. The snapshot passes through the container's `/tmp`, which holds
        16 MiB, so this works only while the snapshot is smaller than that.
        Check the size of each snapshot file.

3. **Store the snapshot** in encrypted backup storage, then delete the local
   copy. Take snapshots on a schedule from a machine that holds a token, and
   before every OpenBao upgrade or seal change.

## Restore a snapshot

A restore replaces everything in OpenBao with the snapshot's contents. Secrets
written after the snapshot are lost, so write them again afterwards.

1. **Restore into the active server.**

    === "Kubernetes"

        Open the port forward as in step 1 above, then:

        ```bash
        bao operator raft snapshot restore kionga-openbao-20261129.snap
        ```

        The restore must reach the active server directly; the
        `openbao-active` Service makes sure of that.

    === "Single server"

        Send the token, then the snapshot, on standard input:

        ```bash
        { printf '%s\n' "$BAO_TOKEN"; cat kionga-openbao-20261129.snap; } | docker exec -i kionga-public-openbao-1 sh -c \
          'IFS= read -r BAO_TOKEN; export BAO_TOKEN; cat > /tmp/kionga.snap && bao operator raft snapshot restore /tmp/kionga.snap; rm -f /tmp/kionga.snap'
        ```

        The same 16 MiB `/tmp` limit applies.

2. **Unseal** with the key file of the OpenBao that took the snapshot, if
   OpenBao asks for it. See [Unseal OpenBao](unseal.md).

3. **Sync Kionga again.** On Kubernetes, ESO picks up the restored values on its
   next refresh. On a single server, run `public-up.sh` again.

Practise a restore into a staging cluster before you rely on it, and record how
long it took.

## Verify

1. After a snapshot, check that the file is not empty:

    ```bash
    ls -l kionga-openbao-*.snap
    ```

2. After a restore, run `status` as in [Unseal OpenBao](unseal.md#verify), and
   check that the store and ExternalSecrets are `Ready`, or that `public-up.sh`
   reports Kionga ready.

## Troubleshooting

| Symptom | Cause | Fix |
| --- | --- | --- |
| `bao` reports a certificate error | `BAO_CACERT` does not point at the OpenBao CA, or you connected to another name | Use `openbao-ca.crt` and `https://127.0.0.1:8200` through the port forward |
| `permission denied` | The token's policy cannot read the snapshot endpoint | Use your administrator token |
| The snapshot file on the single server is empty | OpenBao is sealed, or the token was not accepted | Unseal OpenBao, check `BAO_TOKEN`, and run the command again |
| The restore fails on a standby server | The command did not reach the active server | Forward to `svc/openbao-active`, not to a pod |

## Related pages

- [Unseal OpenBao](unseal.md)
- [Production readiness: backups and recovery](../production-operations.md#backups-and-recovery)
- [OpenBao raft commands](https://openbao.org/docs/commands/operator/raft/)
