---
icon: material/shield-account-outline
description: Provision users, create groups, write and attach access policies, and check why a request was allowed or denied.
---

# Manage users, groups and policies

Kionga decides on every request whether a principal may perform an action on a
resource. Roles and assigned services open whole areas of the platform; policies
then allow or deny specific actions on specific resources. This guide covers
provisioning users, creating groups, writing and attaching policies, and checking
decisions. The [policy reference](#policy-reference) at the end lists every
action, resource format and condition.

## Before you begin

- **To provision users and review access requests:** the `admin` or `operator`
  role (`user:Manage`).
- **To create policies and groups:** the `admin` or `operator` role
  (`policy:Write`).
- **To attach policies:** `policy:Attach` on the policy, and every grant the
  policy gives (see [Safety rules](#safety-rules)).
- **To explain your own access:** any signed-in user.

## How access is decided

Every request goes through these steps in order. The first step that refuses
decides.

1. **Authentication.** No valid identity, no access (`401`).
2. **Suspension.** A suspended profile is denied everything.
3. **Coarse gate (role and services).** The role and, for normal users, the
   assigned services decide whether the API surface is open at all. A normal
   user without the `pipelines` service never reaches pipeline handlers, and
   only administrators and operators reach `/api/v1/admin/*`.
4. **Policy evaluation** for the specific action and resource:
    1. **Explicit deny wins.** If any applicable statement denies, the request
       is denied, whatever else allows it.
    2. **Allow.** Otherwise, if any applicable statement allows (from the role
       baseline or an attached policy), the request is allowed.
    3. **Default deny.** Otherwise it is denied.
5. **Quotas and admission.** Allowed requests must still fit the compute,
   storage and count limits of the caller's grant.

Applicable policies are the caller's role baseline, every policy attached to
the caller, and every policy attached to a group the caller belongs to.

!!! note "Nothing changes until you attach a policy"
    Each role has a built-in baseline policy, so a deployment with no
    attachments behaves exactly as the roles describe. Normal users are
    limited to the projects assigned to them plus the projects they own;
    engineers and viewers are limited the same way when their access profile
    lists project IDs, and see every project otherwise.

## Provision a user

1. Open **Access**. On the **Users** tab, click **Provision user**, or choose
   **Review and provision** on a request under **Access requests**.
2. Enter the **Account subject** (the identity provider's `sub` claim, or the
   local username), an optional **Email**, and choose a **Role**: `user`, `viewer`,
   `engineer`, `operator` or `admin`. The list shows a short description of each
   role. The console never offers `service`, because it is the machine identity
   of Kionga's own services and not a role for people.
3. Under **Assigned services**, select only the services the person needs, and
   enter the **Assigned project IDs**.
4. Choose a **Resource profile**, or **Custom allocation** to set each limit, and
   enter any **Granted buckets**.
5. Click **Save access**.

!!! info "Added in platform v0.2.2"
    The **Role** list in platform v0.2.1 and earlier offers only `user`,
    `viewer`, `operator` and `admin`. To give the `engineer` role with those
    versions, call `PUT /api/v1/admin/users/{subject}`.

For the resource profiles, see
[Provision a teammate's workspace](distributed-workspaces.md#provision-a-teammates-workspace).

**Verify:** the user appears in the **Users and resource grants** table with the
role, services and capacity you chose.

## Create a group

1. On the **Groups** tab, click **New group**.
2. Enter a **Name**, a **Group ID**, a **Description** and the **Members**
   (subjects, separated by commas or new lines).
3. Click **Save**.

Members receive every policy attached to the group on their next request.

**Verify:** the group lists its members and attached policies.

## Write a policy

1. On the **Policies** tab, click **New policy**.
2. Enter a **Name** and **Policy ID**, then click **Add statement** for each
   statement: an **Effect** (**Allow** or **Deny**), **Actions**, **Resources**
   and optional **Conditions**. Or switch from **Form** to **JSON** and paste a
   policy (see
   [Examples](#examples)).
3. Click **Save policy**. Validation errors point at the exact field, such as
   `statements[1].actions[0]`.

Every save creates an immutable revision; **History** shows them. Built-in role
baselines are listed here but cannot be edited or attached.

**Verify:** the policy appears with version 1 and its statements.

## Attach a policy

1. On the **Attachments** tab, under **Policy attachments**, choose the **Policy**,
   the **Principal type** (`user` or `group`) and enter the **Subject or group ID**.
2. Click **Attach policy**.

To remove a grant, click **Detach** on the policy in the **Attachments** list. Detach a policy
before you delete it.

**Verify:** the attachment appears in the **Attachments** list.

## Check why a request was allowed or denied

1. On the **Simulator** tab, choose the **Action**, enter the **Resource**, and
   optionally enter an **Account subject**, a **Source IP address** and a
   **Resource profile**. An empty **Account subject** evaluates you.
2. Click **Explain access**.

The result shows **Allowed** or **Denied** under **Decision**, the statement that
decided, every matched statement, and the principal's effective policies.

From the API, `GET /api/v1/iam/explain?principal=&action=&resource=` returns the
decision; anyone may explain themselves.

**Verify:** the simulator's decision matches what the user sees.

## Policy reference

### The building blocks

| Concept | What it is | Where it lives | Who manages it |
| --- | --- | --- | --- |
| **Identity** | Who is calling: an OIDC subject (`sub` claim), a local username, a personal API key, or the internal service token. | Identity provider, local accounts, API keys | The identity provider or an administrator |
| **User** | An identity with an administrator-provisioned *access profile*: role, assigned services, assigned projects, storage buckets and compute grant. Unprovisioned identities can sign in but only request access. | `PUT /api/v1/admin/users/{subject}` | Administrators and operators |
| **Group** | A named set of subjects. Policies attached to a group apply to every member. | `/api/v1/admin/iam/groups` | Administrators and operators |
| **Role** | A coarse job function: `admin`, `operator`, `engineer`, `viewer`, `user` (normal user) or `service` (in-platform machine identity). Each role has a built-in *role baseline* policy. | The user's access profile (or OIDC claims for unprovisioned identities) | Administrators |
| **Permission** | One action from the [action catalog](#action-catalog), such as `pipeline:Run`, on a resource such as `kionga:project/prj-a/pipeline/train`. | Policy statements | Policy authors |
| **Service assignment** | Which console services (`projects`, `pipelines`, `features`, `workbench`, `ide` and so on) a normal user may use at all. It is the outer boundary for normal users. | The access profile's `services` | Administrators |
| **Policy** | A named, versioned document of statements that allow or deny actions on resources, optionally under conditions. Every save creates an immutable revision. | `/api/v1/admin/iam/policies` | Administrators and operators |
| **Attachment** | Binds a policy to a user or a group. | `/api/v1/admin/iam/attachments` | Holders of `policy:Attach` (anti-escalation applies) |
| **Quota** | Capacity limits from the compute grant: projects, concurrent runs, functions, CPU, memory, GPUs, storage. Quotas are checked after authorization and are never granted by policies. | The access profile's `compute` and `storage` | Administrators |

### Role baselines

Baselines are built-in managed policies (`kionga-admin`, `kionga-operator`,
`kionga-engineer`, `kionga-viewer`, `kionga-user`, `kionga-service`). They are
listed in the console's **Policies** tab, cannot be edited or attached, and are
scoped per principal at evaluation time.

| Role | Baseline |
| --- | --- |
| `admin`, `operator` | Every action on every resource. |
| `engineer` | Read projects; create projects; every pipeline action and logs; read and write features; open workspaces. Project-scoped when the profile lists projects. |
| `viewer` | Read projects, pipelines, logs and features. Project-scoped when the profile lists projects. Never writes or opens workspaces. |
| `user` | Only statements for assigned services: `projects` (read in scope, create), `pipelines` (every pipeline action and logs in scope), `features` (read and write), `workbench`/`ide` (open that workspace in scope). |
| `service` | Every action; the coarse gate limits it to reporting paths. |

### Action catalog

`GET /api/v1/iam/catalog` returns this catalog. Actions are case-insensitive;
`*` matches every action and `pipeline:*` every action in a namespace.

| Action | Grants | Enforced at |
| --- | --- | --- |
| `project:Read` | See a project | project list and detail |
| `project:Create` | Create a project (quotas still apply) | `POST /api/v1/projects` |
| `pipeline:Read` | See definitions, revisions and runs | definition and run reads, the `/api/v1/events` digest |
| `pipeline:Write` | Create or change definitions, schedules, rollbacks; report run steps | definition saves, rollback, trigger pause/resume, step reports |
| `pipeline:Run` | Submit, cancel, retry runs | submit, cancel, retry; scheduled runs check the schedule owner |
| `pipeline:OverrideParameters` | Override parameters for one run | submit with `overrides.parameters` |
| `pipeline:OverrideResources` | Override node CPU, memory or GPU | submit with `overrides.nodes.*.resources` |
| `pipeline:OverrideImage` | Override a node's image | submit with `overrides.nodes.*.image` |
| `logs:Read` | Read run logs | logs are removed from run reads when denied |
| `workspace:Open` | Launch JupyterLab or the IDE | `POST /api/v1/workspaces/{kind}/launch` |
| `feature:Read` | See feature views | feature list and the events digest |
| `feature:Write` | Apply feature views, report materializations | `POST /api/v1/features` |
| `secret:Read` | Reserved; the gateway never returns secrets today | not yet enforced |
| `infra:Provision` | Create, edit, test and activate connections | connection writes |
| `blog:Write` | Reserved | not enforced; the engineering blog uses [editorial roles](engineering-blog.md#roles) |
| `blog:Publish` | Reserved | not enforced; the engineering blog uses editorial roles |
| `policy:Read` | Read IAM objects; explain another principal | `/api/v1/admin/iam/*` reads, `explain`/`effective` for others |
| `policy:Write` | Create, edit and delete policies and groups | policy and group writes |
| `policy:Attach` | Attach or detach a policy | attachments |
| `user:Manage` | Provision, change, suspend or revoke users; set local passwords; review access requests | `/api/v1/admin/users/*`, access request review |

Review wildcard denies before you upgrade. An existing `*` action also
matches any new actions that the gateway supports.

!!! info "Development preview of the upgrade check"
    `kionga-cli iam upgrade-check` is not in any tagged platform release,
    and gateway images do not contain it. Build it from a platform checkout
    with
    `cd go && go build -o kionga-cli ./cmd/cli`, then run it with
    `KIONGA_URL` and an administrator `KIONGA_TOKEN` against the
    installation you plan to upgrade. It reads policies and attachments
    through the admin API, which v0.2.6 also serves. It lists each deny
    statement that will match a model, agent, function, storage or catalog
    action, and each `feature:Read` denial, which now also hides features
    from catalog discovery. Exit code 3 means a statement needs a decision.
    To check a saved `GET /api/v1/admin/iam/policies` response, pass its
    file path. Confirm the result for real accounts with the effective
    policy view after the upgrade.

### Limit individual resource actions

!!! warning "Development preview of resource policies"
    Platform v0.2.6 lacks the actions below. On that version, use existing
    role, service and assignment controls. Before using any example in this
    section, check that `GET /api/v1/iam/catalog` on the installed gateway
    lists each required action. If an action is missing, do not rely on
    a policy for that action to restrict access.

| Actions | Resource pattern | Scope |
| --- | --- | --- |
| `model:Read`, `model:Promote`, `model:Deploy`, `model:Predict` | `kionga:project/<project>/model/<id>` | Registry and examples, stage, deployment and rollback, inference |
| `model:Register` | `kionga:project/<project>/model/*` | Register or import a new version |
| `agent:Read`, `agent:Traffic`, `agent:Invoke` | `kionga:project/<project>/agent/<id>` | Deployed agents, operational data, traffic and invocation |
| `agent:Deploy` | `kionga:project/<project>/agent/*` | Create a deployed agent |
| `function:Read`, `function:Deploy`, `function:Invoke`, `function:Delete` | `kionga:project/<project>/function/<name>` | List, create or replace, invoke and remove functions |
| `storage:List`, `storage:Read` | `kionga:storage/bucket/<bucket>` | Discover buckets and keys, or read content in the explorer and registered storage browser |
| `catalog:Read` | `kionga:catalog/<kind>/<name>` | Discover a model, agent, tool or feature by name across projects |

These actions extend the role baselines above. Engineers keep write access,
viewers keep read access, and users need the corresponding service.
Existing service, ownership, project and bucket checks remain in force.
For new models and agents, use the literal wildcard resource because the ID
does not exist yet. Bucket rules match that name across connections.
Catalog discovery has its own action. An explicit read denial on a model,
agent or feature also hides it from discovery.

For example, attach the following statement to prevent deployments and
predictions for one version while keeping it visible in the registry.

```json
{
  "sid": "HoldVersion",
  "effect": "deny",
  "actions": ["model:Deploy", "model:Predict"],
  "resources": ["kionga:project/prj-churn/model/mdl-123"]
}
```

Simulate both the target version and an adjacent version. Test again with
the intended account. A read denial filters lists, while a denied action
on an assigned item returns HTTP 403 with the deciding statement. A hidden
item in another project can return HTTP 404. Read, deploy and invoke actions
are independent. Deny each action you want to block.

Function invocation denials also apply to signed-in function hosts,
function pipeline submissions, retries and scheduled runs. In the same
development preview, function pipelines run only functions their own
project owns, and every attempt checks that again. A flow that calls a
function outside the registry or one registered in another project fails
preflight. Deploy a missing function in the flow's project. Function names
are global, so if another project already owns the name, a deploy returns
HTTP 409; update the flow to call a function of its own. The same preview
limits Storage Explorer to valid S3 bucket names. v0.2.6 also browses
buckets with uppercase letters or underscores, or names shorter than three
characters; those still appear in the bucket list after the change but
cannot be browsed. For Kubernetes
predictions, both the requested version and the version chosen by the router
must allow prediction. A denied target can therefore reject some requests
during a rollout. A training runner registers models under its own service
identity. Restrict who can submit the flow in addition to registry writes.

These checks apply at the gateway. They do not secure direct access to
a serving container, a public function host or an object store. Agent
designs, teams and administrative storage settings have separate checks.
Keep internal endpoints private and test any independent execution paths.

!!! info "Added in platform v0.2.2"
    Editing a connection, which `infra:Provision` also governs, is not in
    platform v0.2.1 or earlier.

### Resources

Resource names start with `kionga:` and use `/`-separated segments. IDs are
URL-escaped inside a segment.

| Resource | Example |
| --- | --- |
| `kionga:project/<project>` | `kionga:project/prj-churn` |
| `kionga:project/<project>/pipeline/<pipeline>` | `kionga:project/prj-churn/pipeline/pipe-123` |
| `kionga:project/<project>/workspace/<kind>` | `kionga:project/prj-churn/workspace/workbench` |
| `kionga:workspace/<kind>` | `kionga:workspace/ide` (launch without a project) |
| `kionga:feature/<name>` | `kionga:feature/customer_profile` |
| `kionga:user/<subject>`, `kionga:group/<id>`, `kionga:policy/<id>` | `kionga:user/alice` |
| `kionga:connection/<id>` | `kionga:connection/conn-1` |

Pipelines are named by their definition ID; one-off runs without a definition
use the run name. Creating a new definition is checked against
`kionga:project/<project>/pipeline/*`, and creating a project against
`kionga:project/*`.

Pattern rules:

- `*` alone matches any resource.
- A `*` segment matches exactly one segment: `kionga:project/*/pipeline/train`.
- A final `*` segment matches one or more remaining segments:
  `kionga:project/prj-a/*` covers every pipeline and workspace in `prj-a`, but
  not the project itself. Use both `kionga:project/prj-a` and
  `kionga:project/prj-a/*` to cover a project and its contents.

### Conditions

A statement applies only when every condition it sets holds. Inside one
condition, listed values are alternatives. A deny whose condition does not
hold does not apply.

| Condition | Meaning |
| --- | --- |
| `ip_cidr` | The source address is inside one of these networks. The source is the TCP peer; `X-Forwarded-For` is used only with `KIONGA_TRUSTED_PROXY=true`. |
| `utc_hours` | `{"start": 9, "end": 17}` UTC, end exclusive; `start > end` wraps midnight. |
| `resource_tags` | Project tags must equal these values. Tags come from project metadata: `template`, `framework`, `accelerator`, `profile`, `owner`. |
| `resource_profile` | `request.resource_profile` must be one of these profiles. It is the requested profile when creating a project and the caller's provisioned profile otherwise. |

Conditions with unknown inputs (no source address, no time) fail closed.

### Examples

Let an analysts group read one project and its pipelines:

```json
{
  "name": "Read churn project",
  "statements": [{
    "sid": "ReadChurn",
    "effect": "allow",
    "actions": ["project:Read", "pipeline:Read", "logs:Read"],
    "resources": ["kionga:project/prj-churn", "kionga:project/prj-churn/*"]
  }]
}
```

Freeze production runs outside office hours, for everyone the policy is
attached to, including administrators:

```json
{
  "name": "Production change window",
  "statements": [{
    "sid": "NoRunsAfterHours",
    "effect": "deny",
    "actions": ["pipeline:Run"],
    "resources": ["kionga:project/prj-prod/*"],
    "conditions": {"utc_hours": {"start": 18, "end": 7}}
  }]
}
```

Forbid one-off image overrides everywhere, and let an agent team run pipelines
in any project created from the production agent template:

```json
{
  "name": "Agent team pipelines",
  "statements": [
    {"sid": "NoImageOverrides", "effect": "deny", "actions": ["pipeline:OverrideImage"], "resources": ["*"]},
    {"sid": "RunAgentProjects", "effect": "allow", "actions": ["project:Read", "pipeline:Read", "pipeline:Run"],
     "resources": ["kionga:project/*"], "conditions": {"resource_tags": {"template": "production-agent"}}}
  ]
}
```

### API

| Method and path | Purpose |
| --- | --- |
| `GET /api/v1/iam/catalog` | Actions, resource formats, condition keys, profiles |
| `GET /api/v1/iam/explain?principal=&action=&resource=&ip=&at=&resource_profile=` | Decision and trace. Anyone may explain themselves; explaining another principal needs `policy:Read` on `kionga:user/<subject>` |
| `GET /api/v1/iam/effective?principal=` | Every applicable policy and, per action, allowed and denied resource patterns |
| `GET/POST /api/v1/admin/iam/groups`, `GET/PUT/DELETE /api/v1/admin/iam/groups/{id}` | Groups |
| `GET/POST /api/v1/admin/iam/policies`, `GET/PUT/DELETE /api/v1/admin/iam/policies/{id}` | Policies; `PUT` bumps the version and accepts `version` for optimistic concurrency (`409` when stale) |
| `GET /api/v1/admin/iam/policies/{id}/revisions[/{version}]` | Immutable revisions |
| `GET/POST /api/v1/admin/iam/attachments`, `DELETE /api/v1/admin/iam/attachments/{id}` | Attachments (`policy_id`, `principal_type` (`user` or `group`), `principal_id`) |

Validation failures return `422` with `details: [{field, message}]`. Denials
return `403` with a `decision` object:

```json
{
  "error": "access_denied",
  "message": "Explicit deny: statement NoRunsAfterHours in policy \"Production change window\" (group:ml-team) denies pipeline:Run on kionga:project/prj-prod/pipeline/train. An explicit deny overrides every allow.",
  "decision": {
    "allowed": false,
    "action": "pipeline:Run",
    "resource": "kionga:project/prj-prod/pipeline/train",
    "decided_by": "production-change-window@v1#NoRunsAfterHours",
    "matched_statements": [...],
    "evaluated_policies": [...]
  }
}
```

`decided_by` is `<policy>@v<version>#<statement>`, `default-deny`,
`coarse-gate` (role or service assignment), or `account-suspended`. Reads of
resources you cannot read return `404`, so their existence is not disclosed.

### Safety rules

- **Anti-escalation.** Attaching a policy requires `policy:Attach` on it *and*
  that you already hold every action it allows on every resource it names
  (wildcards are expanded through the catalog; conditions are ignored, so the
  check is conservative). The same rule applies to editing an attached policy
  and to adding members to a group that has attachments. Refusals return `403`
  `privilege_escalation` listing each grant you lack.
- **Self-lockout.** You cannot attach to yourself (directly or through a group)
  a deny that removes your own `policy:Attach` on that policy.
- **Last administrator.** Demoting, suspending or deleting the last enabled
  administrator returns `409 last_admin`. The acting administrator and, in
  local sign-in mode, the bootstrap administrator count.
- **Built-ins are immutable.** IDs starting with `kionga-` are reserved.
- **Deletion order.** Detach a policy before deleting it; detach a group's
  policies before deleting the group. Revisions are kept after deletion.
- **Audit.** Every group, policy, revision and attachment change writes an
  audit event (`iam.*`) in the same transaction.
- **Live streams.** The `/api/v1/events` digest only counts runs, agents,
  sessions, models and features the caller can read, and is re-evaluated on
  every tick, so policy changes apply to open streams.

## Verify

Confirm that a user has the access you intended by asking Kionga to explain a
decision for that user. Replace `alice`, the action and the resource with your own.

1. Request an explanation as an administrator:

    ```bash
    curl -s -H "Authorization: Bearer $KIONGA_TOKEN" \
      "$KIONGA_URL/api/v1/iam/explain?principal=alice&action=project:Read&resource=kionga:project/prj-demo"
    ```

2. Read the response. It has a `principal` object (`subject`, `roles`, `groups`,
   `services`, `project_scope`, `disabled`, `provisioned`, `source`) and a `decision`
   object. `decision.allowed` is `true` or `false`, and `decision.decided_by` names
   what decided: `<policy>@v<version>#<statement>`, `default-deny`, `coarse-gate` or
   `account-suspended`.
3. Compare `decision.decided_by` with the policy you wrote or attached. If it
   names a different statement, a deny or another policy applies first.

Explaining another principal needs `policy:Read` on `kionga:user/<subject>`. The
**Simulator** tab runs the same request.

## Troubleshooting

- *"Your role and service assignments do not open ..."*: the coarse gate refused.
  Assign the service or role; policies cannot open an area that the role and
  services keep closed.
- *Default deny*: no statement allowed the action. Check the resource name in the
  simulator; a final `*` does not match the parent.
- *A grant does not apply*: check the statement's conditions with the simulator's
  source IP and resource profile fields.
- *Explaining another user shows fewer roles than expected*: explain uses the
  user's access profile. Roles that come only from identity-provider claims show
  when the user explains themselves.
- *`403` with `error` set to `privilege_escalation`*: you tried to attach or edit a
  policy that grants actions you do not hold. The response lists each missing
  grant. Ask someone who holds them, or remove those grants from the policy.
- *`409` with `error` set to `last_admin`*: the change would demote, suspend or
  delete the last enabled administrator. Provision a second administrator first.
- *`409` with `error` set to `self_lockout`*: the attachment would deny you
  `policy:Attach` on that policy. Ask another administrator to attach it.

## Related pages

- [Set up single sign-on](../operations/single-sign-on.md)
- [Set up team workspaces](distributed-workspaces.md)
