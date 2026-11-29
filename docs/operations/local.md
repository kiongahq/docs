---
icon: material/laptop
description: Start, check, update, back up and reset Kionga on Docker or Podman across Linux, macOS and Windows.
---

# Run Kionga locally

This guide shows you how to run the local Kionga stack with Docker or Podman
and how to operate it day to day: start and stop it, check its health, change
ports, back up its data and reset it. The local stack is for
evaluation and development by one person; to serve other people, see
[Choose a deployment](index.md).

## Before you begin

- Install Docker Engine or Docker Desktop with Compose v2, or use the Podman
  setup below. Install Bash, Make, Git, Python 3, and curl.
- Give the container engine about 8 GB of memory and 25 to 35 GB of free disk for the first
  build. Cached starts need much less.
- Clone the component repositories into one workspace folder, as described in
  [Install Kionga](../getting-started/installation.md). Run every command on
  this page from that folder (the one that holds `deploy/`).

## Choose an operating system and container engine

Docker is the default engine. Podman is an alternative; installing Podman or
Podman Desktop is not required for Docker users. Both run the same Linux
containers. Docker Hub is an image registry, not a container engine.

| Host | Docker setup | Podman setup |
| --- | --- | --- |
| Linux | Install Docker Engine and the Compose plugin. Start the daemon and ensure your account can run `docker info`. | Install Podman and a Docker Compose provider. Use the rootful setup below. A Podman VM is not required. |
| macOS | Install Docker Desktop and start it before running Kionga. | Install Podman using its official installer or Podman Desktop. Create and start a rootful Podman machine. |
| Windows | Use Docker Desktop with Linux containers and WSL 2 integration. Run Kionga commands inside the integrated Linux distribution. | Run Kionga inside a systemd-enabled WSL 2 Linux distribution, with Podman installed there, using the Linux setup below. |

The startup scripts require Bash, Make, Git, Python 3, and curl in the same
shell as the engine CLI. Native PowerShell and Command Prompt do not run these
scripts. On Windows, keep the repositories in the WSL Linux filesystem, such as
`~/kionga`, rather than `/mnt/c`, for bind-mount performance. See
[Docker's WSL guidance](https://docs.docker.com/desktop/features/wsl/best-practices/).

### Docker: default setup

In the shell where you run Kionga, check the engine and Compose:

```bash
docker info
docker compose version
KIONGA_ENGINE=docker make -C deploy local-up
```

A fresh checkout uses Docker even without `KIONGA_ENGINE=docker`. The explicit
setting overrides any engine choice saved locally for that checkout.
`docker` uses the endpoint selected by its context or `DOCKER_HOST`; check
`docker context show` and `docker version` if you have configured more than one
engine. Selecting `docker` does not change that endpoint. To persist Docker
after using Podman, run `bash deploy/scripts/select-engine.sh docker`. If you previously
configured Podman-specific `COMPOSE_FILE` or `KIONGA_ENGINE_SOCKET` values in
`.env`, remove those overrides when returning to Docker.

### Podman: macOS

Install Podman and a Compose provider using the
[Podman installation instructions](https://podman.io/docs/installation).
Kionga's wrapper uses `docker-compose` as its Compose provider by default.
Podman Desktop can help configure the CLI tools, but the desktop application is
not required.

Create the machine once, then start it:

```bash
podman machine init --cpus 4 --memory 8192 --disk-size 64 --rootful
podman machine start
podman info
bash deploy/scripts/select-engine.sh podman
make -C deploy local-up
```

For an existing machine, inspect its configuration before creating another.
Changing from rootless to rootful switches container storage; it does not move
existing images or volumes.

### Podman: Linux and Windows with WSL 2

Install Podman and `docker-compose` in the Linux environment. This local
configuration uses the rootful engine socket, `/run/podman/podman.sock`, for
pipeline jobs and model serving. On a systemd-based distribution:

```bash
sudo systemctl enable --now podman.socket
sudo podman info
bash deploy/scripts/select-engine.sh podman
sudo make -C deploy local-up
```

Run subsequent local Make targets and direct container commands with `sudo` on
this rootful Linux setup. The saved per-checkout engine choice selects Podman.
Mixing rootful and rootless commands selects different containers and
volumes. Builds can create root-owned files in the checkout’s local build cache.
Windows users should run these commands inside WSL, not in PowerShell.

Using Podman Desktop's separate Windows machine from another WSL distribution
requires additional socket, permissions, and source-path configuration. See
[Podman's WSL connection guide](https://podman-desktop.io/docs/podman/accessing-podman-from-another-wsl-instance).
That remote arrangement is not covered by the commands above.

### Podman builds and Docker-compatible commands

Use `make -C deploy local-up` after saving the Podman choice above, or
`KIONGA_ENGINE=podman make -C deploy local-up` for a one-off command. This
pulls and builds only images that are missing. To also rebuild images whose
sources changed, run `make -C deploy local-build-up`. The wrapper selects `compose.podman.yaml`,
mounts the engine socket, and uses Podman's native builder for images with
additional source directories.
Plain `docker compose build` does not handle those Podman builds.

For Docker-compatible inspection and runtime commands, first configure your
Docker CLI to use Podman's API as described in
[Podman's compatibility guide](https://podman-desktop.io/docs/migrating-from-docker/managing-docker-compatibility).
Then, from the `deploy` directory, use both Compose files:

```bash
KIONGA_ENGINE_SOCKET=/run/podman/podman.sock \
  docker compose -f compose.yaml -f compose.podman.yaml ps
```

Use the same files for `logs`, `stop`, and `up --no-build` after images have been
built. The Podman override disables SELinux label confinement only for the two
trusted services that control the engine: the pipeline runner and serving
manager. Ordinary application and job containers retain their confinement.
Do not add this override to the Docker setup.

Engine preferences, Docker contexts, socket paths, and `.env` files are local
configuration. Do not commit settings from one developer's machine as defaults
for everyone. Switching engines does not migrate images, containers, or volumes;
back up and restore data before removing the old engine.

The Podman migration has been exercised on macOS. The Linux and WSL instructions
follow the engine setup documented above; they have not yet been validated by
Kionga's full end-to-end smoke test on those hosts.

## Start the stack

1. Start every service:

    ```bash
    make -C deploy local-up
    ```

    The command downloads upstream images and builds source images that are
    not cached yet, starts the stack, waits for the gateway, and creates Kafka
    topics. Images that are already cached are reused even when their sources
    have changed. `make -C deploy local` is an alias, and
    `make -C deploy local-start` starts cached images only, without downloads
    or builds.

    It also recovers from common local problems:

    - If the Podman machine is running but not answering (for example after
      its port forwarder was stopped), it restarts the machine. Containers and
      volumes are kept. On macOS it starts Docker Desktop when it is closed.
    - A busy port moves to a free one (see [Change ports](#changing-ports)).
    - Before a build, it counts the host's free space plus space the Podman
      machine already holds but does not use. If that is less than 15 GiB, it
      removes dangling images (untagged and unused by any container). Tagged
      images, containers and volumes are never removed.

    Set `KIONGA_AUTO_RECOVER_ENGINE=0` or `KIONGA_AUTO_PRUNE=0` to turn either
    behaviour off.

    The stack generates its secrets into the `.local-state` folder of the
    deploy repository. To keep the secrets the gateway, Dex and the runners can
    read as files in the bundled OpenBao instead, run
    `make -C deploy local-up SECRETS=openbao`; see
    [OpenBao on Compose and a single server](secrets/compose-and-single-server.md#use-openbao-with-the-local-stack).

    !!! info "Available in a later release"
        `SECRETS=openbao` is not in deploy v0.2.1 or earlier.

    To also rebuild images whose sources changed, run
    `make -C deploy local-build-up`. Image downloads, `apt-get`, and
    `pip install` lines in that terminal are output from Dockerfile steps
    inside the container engine. They don't install packages into macOS,
    Linux, or Windows directly. The host still stores image layers; on macOS,
    Podman's Linux machine uses a disk file on the Mac. Builds require about
    15 GiB and new downloads require 5 GiB free. An operator with a separate
    storage arrangement can override these checks with
    `KIONGA_MIN_PULL_FREE_GB=0` or `KIONGA_MIN_BUILD_FREE_GB=0`.

    When it finishes, it prints the console address and the local sign-in:

    ```text
    Kionga is ready.
      Console:  http://127.0.0.1:8080
      Login:    admin / kionga-local
    ```

2. Open the console address and sign in as `admin` with password
   `kionga-local`.

## Verify

Check service state and the gateway health endpoint:

```bash
make -C deploy local-status
export GATEWAY="${GATEWAY:-http://localhost:8080}"
curl -s "$GATEWAY/api/v1/health"   # {"service":"kionga-gateway","status":"ok",...}
curl -s "$GATEWAY/api/v1/ready"    # {"status":"ready"} once PostgreSQL answers
```

Every long-running service shows `Up` (and `healthy` where it has a health
check). One-shot jobs such as `objectstore-init` and `feature-materializer`
show `Exited (0)`. In the console, the **Platform** page shows the state of
every connected component.

Run the end-to-end smoke test against the running stack:

```bash
make -C deploy smoke
```

Set `GATEWAY` first if the console is not on port 8080. The number of passed
and skipped checks depends on which optional services you configured; the stack
is healthy when there are zero failures. OpenFaaS checks are skipped unless you
[connect OpenFaaS](#connect-openfaas-functions).

## Stop, restart and inspect

| Task | Command |
| --- | --- |
| Stop the stack (data volumes are kept) | `make -C deploy local-down` |
| Start, pulling and building only what is missing | `make -C deploy local-up` |
| Also rebuild images whose sources changed, then start | `make -C deploy local-build-up` |
| Start cached images only, without downloads or builds | `make -C deploy local-start` |
| Show running, unhealthy and completed services | `make -C deploy local-status` |
| Print the most recent logs of every service | `make -C deploy local-logs` |
| Follow one service's logs | `bash deploy/scripts/container.sh compose -f deploy/compose.yaml logs -f gateway` |
| Start the optional browser IDE | `make -C deploy ide-up` |
| Stop the browser IDE (its workspace is kept) | `make -C deploy ide-down` |
| Rebuild every image, then start | `make -C deploy local-rebuild` |

Long-running services use the Compose restart policy `unless-stopped`: after a
crash, the selected engine restarts them. After a host reboot, start the engine
and run `make -C deploy local-up` to check that every service is ready. One-shot
jobs do not restart. To keep the stack down, stop it with
`make -C deploy local-down`.

Durable state lives in the named volumes `postgres-data`, `objectstore-data`,
`redis-data`, `prefect-data` and `jupyter-data`. Stopping or restarting the
stack keeps them.

### Rebuild one service

After you change the source of one service, rebuild and restart only that
service:

```bash
bash deploy/scripts/container.sh compose -f deploy/compose.yaml up -d --build gateway
```

The console is part of the gateway image, so console changes also need a
gateway rebuild.

### Re-run a one-shot job

```bash
bash deploy/scripts/container.sh compose -f deploy/compose.yaml up feature-materializer   # materialize features again
bash deploy/scripts/container.sh compose -f deploy/compose.yaml up objectstore-init       # create missing buckets
```

## Update

1. Pull the latest changes into every clean checkout:

    ```bash
    make -C deploy workspace-pull
    ```

2. Rebuild the images whose sources changed and start the stack again.
   `make -C deploy local-up` reuses cached images even when their sources
   changed:

    ```bash
    make -C deploy local-build-up
    ```

MLflow upgrades its database schema with `mlflow db upgrade` before it starts,
so an existing tracking database keeps working after an MLflow version change.

## Change ports {#changing-ports}

Every published port has a `*_PORT` variable. Set it in `deploy/.env` (or export
it) and run `make -C deploy local-up` again. For example, to move the console
to port 8090:

```bash
echo "GATEWAY_PORT=8090" >> deploy/.env
make -C deploy local-up
export GATEWAY=http://localhost:8090
```

When a port is already in use (a native PostgreSQL on 5432, another project's
database on 15432, another app on 8080), `make -C deploy local-up` moves only
that service. It tries default + 10000 to default + 10004, then the next few
ports after the configured one, and prints the change, for example:

```text
Port 15432 is in use; postgres uses 15433 instead (POSTGRES_PORT=15433, remembered in .local-state/ports.env).
```

This applies to defaults and to ports set in `deploy/.env`. The choice is
remembered in a `ports.env` file in the deploy repository's `.local-state`
folder, so addresses stay the same on the next start; delete that file to
start over. A port set in the shell for
one command (`POSTGRES_PORT=25432 make -C deploy local-up`) is never moved:
if it is busy, the command stops and names the variable. A running stack keeps
the ports it already holds.

!!! warning
    Don't free a port with `kill -9 $(lsof -t -i:PORT)` while Podman runs.
    Podman publishes every container port through one process (`gvproxy`), so
    that command cuts the host off from all containers and from Podman itself.
    Stop the container that owns the port instead, for example
    `podman stop <container>`. If it already happened, `make -C deploy local-up`
    restarts the Podman machine. See
[Services and ports](../reference/services.md) for every port and variable.

## Network exposure

The local stack ships well-known development credentials (PostgreSQL, the object
store, Langfuse, the internal service token). Every port it publishes therefore
binds to `127.0.0.1` by default: only this machine can reach the console, the
API and the data services.

`KIONGA_BIND_ADDRESS` sets the host address for those ports. To reach the stack
from other machines on a trusted network, bind to all interfaces (or to one
interface's address) and start the stack again:

```bash
echo "KIONGA_BIND_ADDRESS=0.0.0.0" >> deploy/.env
make -C deploy local-up
```

!!! warning
    This exposes PostgreSQL, Redis, Kafka, the object store, MLflow, Langfuse
    and the other published services with their development credentials, not
    only the console. Use it only on a network you trust, and change the
    credentials first if anyone else shares that network.

To confirm what other machines can reach, run `nc -vz -w 3 <this machine's address> 5432`
from another machine on the network. It is refused with the default binding and
succeeds after you widen it.

Some ports stay on `127.0.0.1` regardless: Jupyter (`JUPYTER_PORT`), the log
exporter and the `log-export-es` and `log-export-os` test clusters. The browser
IDE publishes no port; open Jupyter and the IDE through the console.

Single sign-on redirects the browser to `KIONGA_GATEWAY_URL` (default
`http://localhost:<GATEWAY_PORT>`) and `DEX_ISSUER` (default
`http://localhost:5556/dex`). For sign-in from another machine, set both to an
address that machine can reach, for example
`KIONGA_GATEWAY_URL=http://192.168.1.20:8080` and
`DEX_ISSUER=http://192.168.1.20:5556/dex`, then run `make -C deploy local-up`.
The local `admin` account works without these changes.

MLflow accepts only the host names in `MLFLOW_SERVER_ALLOWED_HOSTS`
(`localhost` and `127.0.0.1` on any port, and `mlflow` inside the stack). To
open MLflow by another address, add it to that list in `deploy/compose.yaml`;
see [Troubleshooting](troubleshooting.md#mlflow-returns-403-invalid-host-header).

## Preview the console as another role

The local `admin` account takes its role from `KIONGA_LOCAL_ROLE` (default
`admin`). To see the console as a viewer:

```bash
KIONGA_LOCAL_ROLE=viewer bash deploy/scripts/container.sh compose -f deploy/compose.yaml up -d gateway
# ... then restore the default:
bash deploy/scripts/container.sh compose -f deploy/compose.yaml up -d gateway
```

Recreating the gateway ends existing local sessions; sign in again to get the
new role. An access profile for the `admin` subject under **Access**
takes precedence over this role.

## Connect OpenFaaS functions

Functions are optional. On a Linux host, install faasd (OpenFaaS's single-node
mode) on the host, not in Compose. These commands need `sudo`:

```bash
git clone https://github.com/openfaas/faasd --depth=1 && cd faasd
sudo ./hack/install.sh
sudo cat /var/lib/faasd/secrets/basic-auth-password
```

Add the faasd gateway to `deploy/.env` and start the stack again:

```text
OPENFAAS_URL=http://<host-private-ip>:8080
OPENFAAS_USER=admin
OPENFAAS_PASSWORD=<the printed password>
```

faasd listens on port 8080. If the console's port is then busy,
`make -C deploy local-up` moves it to another port and prints it. The console's
**Functions** view then lists project-owned functions, and
`POST /api/v1/functions` deploys OCI images with limits and trigger
annotations. Connectors and scale to zero stay in OpenFaaS's own configuration.

## Back up local data

The local stack keeps its state in these named volumes. The Compose project is
`kionga`, so the engine shows each volume as `kionga_<name>`.

| Volume | Contents | Backup |
| --- | --- | --- |
| `postgres-data` | Control plane, MLflow tracking, Langfuse, agent memory and checkpoints | `pg_dumpall` while PostgreSQL runs |
| `objectstore-data` | RustFS buckets: artifacts, models, datasets, media | Archive with the stack stopped |
| `jupyter-data` | Notebooks and project source in `/workspace` | Archive with the stack stopped |
| `prefect-data` | Prefect server database: flow run history | Archive with the stack stopped |
| `redis-data` | Online feature values | Archive with the stack stopped |
| `workspace-codex`, `workspace-claude` | Coding-agent settings and sign-ins in the workbench and IDE | Archive with the stack stopped |
| `langflow-data` | Langflow flows (optional `langflow` profile) | Archive with the stack stopped, if you use Langflow |
| `openbao-data` | OpenBao storage, with `make -C deploy local-up SECRETS=openbao` only | Archive with the stack stopped, and keep a copy of `.local-state/openbao` in the deploy repository: it holds the key file that opens this data |
| `openbao-secrets-gateway`, `openbao-secrets-dex`, `openbao-secrets-sandbox-manager`, `openbao-secrets-agent-designer-runner` | Excluded: in-memory files the OpenBao Agent writes again at every start | None |
| `sso-providers` | Excluded: Dex regenerates it from your settings at every start | None |

PostgreSQL is backed up with `pg_dumpall`, which produces a consistent dump of
every database while the server runs. Never archive the `postgres-data` volume
of a running server: the copy can be inconsistent and fail to restore. The
other volumes hold ordinary files, so archive them after the stack stops.

Run these commands from the workspace folder. Record the project count first,
so you can check the restore:

```bash
GATEWAY=http://localhost:8080   # the console URL that local-up printed
curl -fsS -o /dev/null -c kionga.cookies \
  --data-urlencode username=admin --data-urlencode password=kionga-local \
  "$GATEWAY/auth/local/login"
curl -fsS -b kionga.cookies "$GATEWAY/api/v1/projects" | python3 -c 'import json,sys; print(len(json.load(sys.stdin)), "projects")'
```

Dump PostgreSQL, stop the stack, archive the file volumes and start again:

```bash
mkdir -p kionga-backup
bash deploy/scripts/container.sh compose -f deploy/compose.yaml exec -T postgres \
  pg_dumpall -U kionga --clean --if-exists > kionga-backup/postgres.sql
make -C deploy local-down
for volume in objectstore-data jupyter-data prefect-data redis-data workspace-codex workspace-claude langflow-data openbao-data; do
  bash deploy/scripts/container.sh run --rm -v "kionga_$volume:/data:ro" -v "$PWD/kionga-backup:/backup" alpine \
    tar czf "/backup/$volume.tgz" -C /data .
done
make -C deploy local-up
```

Check that `kionga-backup/postgres.sql` ends with `PostgreSQL database cluster dump complete`
and that every archive exists before you rely on the backup. Keep the folder
somewhere other than this machine.

## Restore a backup

Restore into a stack whose volumes are empty: a new machine, or after a
[reset](#reset-the-stack). Restore the file volumes and PostgreSQL before the
rest of the stack starts, so the gateway's migrations run against your data:

```bash
for volume in objectstore-data jupyter-data prefect-data redis-data workspace-codex workspace-claude langflow-data openbao-data; do
  bash deploy/scripts/container.sh run --rm -v "kionga_$volume:/data" -v "$PWD/kionga-backup:/backup:ro" alpine \
    tar xzf "/backup/$volume.tgz" -C /data
done
bash deploy/scripts/container.sh compose -f deploy/compose.yaml up -d --wait postgres
bash deploy/scripts/container.sh compose -f deploy/compose.yaml exec -T postgres \
  psql -q -U kionga -d postgres < kionga-backup/postgres.sql
make -C deploy local-up
```

The restore prints two expected errors, `current user cannot be dropped` and
`role "kionga" already exists`, because the restoring user already exists. Any
other error means the restore is incomplete. Compose may also warn that volumes
it did not create already exist; it uses them as they are.

Sign in again and compare the project count with the one you recorded:

```bash
curl -fsS -o /dev/null -c kionga.cookies \
  --data-urlencode username=admin --data-urlencode password=kionga-local \
  "$GATEWAY/auth/local/login"
curl -fsS -b kionga.cookies "$GATEWAY/api/v1/projects" | python3 -c 'import json,sys; print(len(json.load(sys.stdin)), "projects")'
```

## Reset the stack

A reset deletes every volume in the stack. Try the recovery steps in
[The stack is broken after an update](troubleshooting.md#the-stack-is-broken-after-an-update)
first: most problems after an update need a rebuild, not a reset.

!!! danger "A reset permanently deletes all local data"
    `down -v` deletes the platform database, artifacts, models, notebooks, flow
    history and workbench settings. Nothing can be recovered afterwards. Never
    add `-v` to a routine restart.

    1. [Back up local data](#back-up-local-data) and check the backup.
    2. Delete the stack and its volumes:

        ```bash
        bash deploy/scripts/container.sh compose -f deploy/compose.yaml down -v   # deletes every named volume
        ```

    3. Start clean with `make -C deploy local-up`, or bring your data back with
       [Restore a backup](#restore-a-backup), which starts the stack itself.

## Troubleshooting

`make -C deploy local-up` prefixes its own failures with
`Kionga startup failed:`. After a failed start, it also prints the state of the
services and their recent logs. The full catalog is in
[Troubleshooting](troubleshooting.md#local-stack).

| Symptom | Cause | Fix |
| --- | --- | --- |
| `<service> port <port> is in use and <VARIABLE>=<port> was set for this command` | You set the port yourself, so the command does not move it | Choose a free port, or unset the variable to let `local-up` pick one. See [Change ports](#changing-ports) |
| `<service> port <port> and every fallback are occupied; set <VARIABLE> to a free port.` | The default port and all fallback ports are taken | Set the variable in `deploy/.env` to a free port |
| `Image downloads require at least 5 GiB free on the host` | The host disk is nearly full | Free space, use `make -C deploy local-start` for images that are already cached, or set `KIONGA_MIN_PULL_FREE_GB=0` to skip the check |
| `Container builds need about 15 GiB` | Free space, including space the engine holds but does not use, is below the minimum, even after `local-up` removed dangling images | Free disk space, or set `KIONGA_MIN_BUILD_FREE_GB` lower if you know the build fits |
| `image downloads still failed after <n> attempts` | A registry or CDN ended a transfer early, often on a slow connection | Run `make -C deploy local-up` again. Completed layers stay cached. To raise the retries, set `KIONGA_START_RETRIES` |
| `a required image is not cached or the stack could not start` | You ran `make -C deploy local-start`, which never downloads or builds | Run `make -C deploy local-up` |
| `the gateway did not become ready within <n>s.` | The gateway failed to start, or it started slowly. The default wait is 240 seconds | Read the gateway log with `make -C deploy local-logs`, then run `make -C deploy local-up` again |
| `Existing PostgreSQL data needs credential migration.` | A PostgreSQL volume exists, but no strong password is stored for it | Follow the message: start the existing database and run `deploy/scripts/rotate-local-postgres.py`. Do not delete the volume |
| A service stays `unhealthy` or `Exited` | A dependency failed, or an image is stale after an update | Follow [The stack is broken after an update](troubleshooting.md#the-stack-is-broken-after-an-update). None of its steps deletes data |

## Related pages

- [Troubleshooting](troubleshooting.md#local-stack): startup, port and
  connectivity problems.
- [Single sign-on](single-sign-on.md): add OAuth providers or your own LDAP
  directory.
- [Single server](public-vm.md) or [Deploy on Kubernetes](managed-kubernetes.md):
  when other people need access.
- [Install Kionga](../getting-started/installation.md)
- The [engineering handbook](https://kiongahq.github.io/docs/engineering-access/)
  covers the platform test suites and the local Kubernetes (kind) cluster.
