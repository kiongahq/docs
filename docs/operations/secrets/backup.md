---
description: Back up OpenBao with Raft snapshots and keep the unseal key file recoverable, on Kubernetes, a single server and Compose, and restore a snapshot with the bootstrap script.
---

# Back up and restore OpenBao

OpenBao holds every platform secret and, with transit, the key that protects
users' stored credentials. This guide shows you how to take a Raft snapshot,
where to keep it, and how to restore it. A snapshot is the supported backup:
do not copy the data volume of a running server.

!!! info "Available in a later release"
    The bundled OpenBao is not in deploy v0.2.1 or earlier, and neither are the
    `snapshot` and `restore` commands of `scripts/openbao-bootstrap.sh`.

A backup has two parts, and you need both to recover:

| Part | What it holds | Where to keep it |
| --- | --- | --- |
| Raft snapshot | OpenBao's storage, still encrypted with its root key | Your backup storage, encrypted, with the same retention as your database backups |
| Key file, or the key shares | The shares that decrypt the root key | Separate from the snapshots, with the share holders, so no single copy opens a snapshot |

A snapshot without the shares cannot be opened. Shares without a snapshot open
nothing after the storage is lost.

## Before you begin

- A checkout of the `deploy` repository. Run the commands from the folder that
  holds `deploy/`.
- A token that can read and restore Raft snapshots: export your administrator
  token as `BAO_TOKEN`, or pass the key file with `--key-file`, whose root
  token the script uses when `BAO_TOKEN` is not set.
- On Kubernetes, a `kubectl` context for the cluster. On a single server, a
  shell as the user that runs `vm/up.py`.
- An unsealed OpenBao. See [Unseal OpenBao](unseal.md).
- For a restore on Compose or a single server, free space on the OpenBao data
  volume at least the size of the snapshot. See
  [Restore a snapshot](#restore-a-snapshot).

## Take a snapshot

1. **Save the snapshot** to a new file on the machine you run the command on.

    === "Kubernetes"

        ```bash
        bash deploy/scripts/openbao-bootstrap.sh snapshot --kube-context CONTEXT \
          --snapshot-file "/backups/kionga-openbao-$(date +%Y%m%d).snap"
        ```

        The script takes the snapshot from the active server, the pod
        labelled `openbao-active=true`.

    === "Single server"

        ```bash
        bash deploy/scripts/openbao-bootstrap.sh snapshot --compose kionga-public --key-file KEYS \
          --snapshot-file "/backups/kionga-openbao-$(date +%Y%m%d).snap"
        ```

    === "Local Compose"

        ```bash
        cd deploy && bash scripts/openbao-bootstrap.sh snapshot --compose kionga --key-file .local-state/openbao/init.json \
          --snapshot-file "/backups/kionga-openbao-$(date +%Y%m%d).snap"
        ```

    For an OpenBao you run yourself, use `--addr URL` instead, with a local
    `bao` command-line tool of the server's minor version.

    The snapshot streams from the server to the file through `kubectl exec`
    or `compose exec`. It never passes through the server's `/tmp`, so its size
    is not limited by it. The token travels on standard input, not in the
    command line. The script:

    - refuses to write to a path that exists, and needs the folder to exist;
    - creates the file with mode 600;
    - removes the file and stops if the server returned no snapshot, which it
      checks by the gzip header every snapshot starts with;
    - ends with
      `snapshot of <server> written to <file> (<size> bytes, mode 600); keep it off the server, with the key shares it unseals with`.

2. **Store the snapshot** in encrypted backup storage, then delete the local
   copy. Take snapshots on a schedule from a machine that holds a token, and
   before every OpenBao upgrade or seal change.

## Restore a snapshot

A restore replaces everything in OpenBao with the snapshot's contents: every
secret, policy, role and AppRole login, and the transit key. Secrets written
after the snapshot are lost, so write them again afterwards. Take a fresh
snapshot first, so you can go back.

On Compose and a single server, the server writes the snapshot to a temporary
file in `/openbao/data/.tmp`, on its data volume, before it applies it. That
volume needs free space at least the size of the snapshot. An OpenBao container
created before this change still uses its 16 MiB `/tmp` until it is recreated:
see [Troubleshooting](#troubleshooting).

1. **Restore into the active server.** The script refuses a file that does
   not exist, is empty, is readable by group or others, or is not a gzip
   archive. Without `--confirm-restore` it stops before it touches OpenBao.

    === "Kubernetes"

        ```bash
        bash deploy/scripts/openbao-bootstrap.sh restore --kube-context CONTEXT \
          --snapshot-file /backups/kionga-openbao-20261129.snap --confirm-restore
        ```

        The script sends the restore to the active server directly, because a
        restore does not follow a standby's redirect to the active server.

    === "Single server"

        ```bash
        bash deploy/scripts/openbao-bootstrap.sh restore --compose kionga-public --key-file KEYS \
          --snapshot-file /backups/kionga-openbao-20261129.snap --confirm-restore
        ```

    === "Local Compose"

        ```bash
        cd deploy && bash scripts/openbao-bootstrap.sh restore --compose kionga --key-file .local-state/openbao/init.json \
          --snapshot-file /backups/kionga-openbao-20261129.snap --confirm-restore
        ```

    Into a rebuilt OpenBao, one you initialized again after the old storage
    was lost, add `--from-other-cluster`. Afterwards OpenBao unseals with the
    key shares of the cluster the snapshot came from, and that cluster's root
    token applies. Keep that key file, not the one the new `init` wrote.

2. **Unseal** with the key file of the OpenBao that took the snapshot, if
   OpenBao asks for it. See [Unseal OpenBao](unseal.md).

3. **Sync Kionga again.** On Kubernetes, ESO picks up the restored values on its
   next refresh. On a single server, run `public-up.sh` again.

Practise a restore into a staging cluster before you rely on it, and record how
long it took.

## Verify

1. After a snapshot, check that the file is not empty and has mode 600:

    ```bash
    ls -l /backups/kionga-openbao-*.snap
    ```

2. After a restore, run `status` as in [Unseal OpenBao](unseal.md#verify), and
   check that the store and ExternalSecrets are `Ready`, or that `public-up.sh`
   reports Kionga ready.

## Troubleshooting

| Symptom | Cause | Fix |
| --- | --- | --- |
| `openbao-bootstrap: <file> exists; refusing to overwrite it. Pick a new path.` | A snapshot never replaces a file | Pass a new `--snapshot-file` path |
| `openbao-bootstrap: the server returned no snapshot; removed <file>` | OpenBao answered with nothing, for example because the token was not accepted | Check `BAO_TOKEN` or the key file, and run the command again |
| `openbao-bootstrap: ... is not initialized and unsealed (...); run init or unseal first` | OpenBao is sealed | [Unseal OpenBao](unseal.md), then run the command again |
| `openbao-bootstrap: no active OpenBao server in namespace openbao (label openbao-active=true); unseal first` | On Kubernetes, no server is active, usually because all are sealed | Unseal OpenBao |
| `openbao-bootstrap: restore replaces every secret, policy, role and key OpenBao holds with the snapshot's. Take a snapshot first, then rerun with --confirm-restore` | `--confirm-restore` is missing | Take a snapshot of the current state, then add `--confirm-restore` |
| `openbao-bootstrap: <file> is readable by group or others; chmod 600 it` | The snapshot file's mode is too open | `chmod 600 <file>` |
| `openbao-bootstrap: <file> is not an OpenBao snapshot (gzip)` | The file is not a Raft snapshot, or it is damaged | Use another snapshot |
| `openbao-bootstrap: restore failed; OpenBao keeps its current data` | OpenBao rejected the snapshot. Without `--from-other-cluster`, a snapshot of another cluster is refused | For a rebuilt OpenBao, add `--from-other-cluster`. Otherwise read the server's log |
| A restore on Compose or a single server fails, and the server log reports `no space left on device` | The data volume has less free space than the snapshot, or the `openbao` container was created before the server spooled restores to its data volume, and still uses its 16 MiB `/tmp` | Free space on the volume. For an older container, recreate it, as below, then unseal it and run the restore again |

To recreate the `openbao` container, so it starts with the current entrypoint:

=== "Single server"

    ```bash
    docker rm -f kionga-public-openbao-1
    ./public-up.sh
    ```

    The data stays on the `openbao-data` volume. `public-up.sh` creates the
    container again and stops because OpenBao is sealed: unseal it, then run
    `public-up.sh` again. `kionga-public-openbao-1` is the container Compose
    creates for the `openbao` service of the `kionga-public` project; check the
    name with `docker ps`.

=== "Local Compose"

    ```bash
    cd deploy && bash scripts/container.sh compose -f compose.yaml up -d --force-recreate openbao
    ```

    Then unseal it as in [Unseal OpenBao](unseal.md).

## Related pages

- [Unseal OpenBao](unseal.md)
- [Production readiness: backups and recovery](../production-operations.md#backups-and-recovery)
- [Secrets reference: bootstrap commands](../../reference/secrets.md#bootstrap-commands)
- [OpenBao raft commands](https://openbao.org/docs/commands/operator/raft/)
