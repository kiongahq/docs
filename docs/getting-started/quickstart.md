---
icon: material/play-circle-outline
description: Create a project, train and deploy a model, get a live prediction, and chat with an agent on your local Kionga stack.
---

# Quickstart

In this tutorial you use a running Kionga stack to create a project, train a
model with a real pipeline, deploy it to a live endpoint, request a prediction,
and chat with an agent. Each step shows the console, and most also show the
Python SDK and the REST API. All three call the same API, so you can mix them.

## Before you begin

- Install and start Kionga: follow [Install Kionga](installation.md). The
  console must open at <http://localhost:8080/console>.
- To use the SDK tabs, open **JupyterLab** from the console sidebar,
  create a notebook, and run the snippets in order. The SDK is installed there and
  already connected to your Kionga, so you do not need an API key.
- To use the curl tabs, sign in once from a terminal and keep the session cookie:

    ```bash
    export KIONGA_URL="${KIONGA_URL:-http://localhost:8080}"
    curl -fsS "$KIONGA_URL/api/v1/health"
    curl -fsS -o /dev/null -c kionga.cookies \
      --data-urlencode username=admin --data-urlencode password=kionga-local \
      "$KIONGA_URL/auth/local/login"
    curl -fsS -b kionga.cookies "$KIONGA_URL/api/v1/me"
    ```

    The health check returns `{"status":"ok",...}` and needs no sign-in. The last
    command returns your identity. If the stack started on a different port, set
    `KIONGA_URL` to the console URL that `make -C deploy local-up` printed.

!!! note "Personal API keys"
    Scripts and tools that run outside Kionga authenticate with a personal API key
    from **Settings > Personal API keys**, exported as `KIONGA_TOKEN`. A key acts
    as a normal `user`, limited to the services and projects it names and to its
    creator's provisioned access profile. The local `admin` account has no access
    profile until an administrator provisions one, so its keys cannot create
    projects. This tutorial uses the console session instead. See
    [Personal API keys](../reference/rbac.md#personal-api-keys).

!!! warning "Local credentials"
    The local stack uses development credentials such as `admin` /
    `kionga-local` and listens only on `127.0.0.1`. Keep it that way unless you
    change the credentials. See
    [Local credentials and network access](installation.md#local-credentials-and-network-access).

## Step 1: Sign in

1. Open <http://localhost:8080/console>. If the stack started on a different
   port, open the console URL that `make -C deploy local-up` printed.
2. Sign in with the local account `admin` and password `kionga-local`.

The console opens on **Overview**.

## Step 2: Create a project

A project owns everything you build in this tutorial.

=== "Console"

    1. Open **Projects** and click **New project**.
    2. Under **Starting point**, choose the **Production ML system** template.
    3. Enter the **Project name** `churn`, choose the `scikit-learn`
       **Framework**, and leave the **Accelerator** on `cpu`.
    4. Click **Create project**.

=== "SDK"

    ```python
    from kionga import KiongaClient

    client = KiongaClient()
    project = client.create_project(
        "churn",
        template="production-ml",
        framework="scikit-learn",
        accelerator="cpu",
    )
    print(project.id, project.template_version)
    ```

=== "curl"

    ```bash
    curl -s -b kionga.cookies -X POST "$KIONGA_URL/api/v1/projects" \
      -H 'Content-Type: application/json' \
      -d '{"name":"churn","template":"production-ml","framework":"scikit-learn","accelerator":"cpu"}'
    ```

The project appears in **Projects**. The response includes its `id`, the pinned
template version, and a `scaffold_command` that generates starter code for the
project. To compare templates, see [Project templates](../guides/project-templates.md).

## Step 3: Train a model with a pipeline

The built-in training pipeline validates a dataset, trains a scikit-learn model,
evaluates it, and registers it in your project as `churn-classifier`. It logs
the model with its signature and an input example of 3 rows of synthetic
features, which the model's **Test** dialog offers in step 5.

!!! info "Available in a later release"
    The signature and the input example are not in pipeline-runner v0.2.0 or
    earlier. With that release, the **Test** dialog has no sample for
    `churn-classifier`; enter the payload from step 5.

=== "Console"

    1. Open **Pipelines** and click **Run pipeline**.
    2. Select the `churn` project, enter a **Run name** such as
       `training-pipeline`, and keep **Built-in training pipeline** as the **Flow
       definition**.
    3. Click **Check run**, then **Submit run**.
    4. Follow each step in the run dialog that opens. To return to it later, click
       **Open run** in the run's row under **Run history**.

=== "SDK"

    ```python
    import time

    run = client.submit_pipeline(project.id)
    while run.status not in ("succeeded", "failed", "cancelled"):
        time.sleep(3)
        run = client.get_pipeline_run(run.id)
    print(run.id, run.status)
    ```

=== "curl"

    ```bash
    curl -s -b kionga.cookies -X POST "$KIONGA_URL/api/v1/pipelines/submit" \
      -H 'Content-Type: application/json' \
      -d '{"project_id":"<project-id>","name":"training-pipeline"}'
    curl -s -b kionga.cookies "$KIONGA_URL/api/v1/pipelines/runs/<run-id>"
    ```

The run moves through `validate-data`, `train-model`, `evaluate`, and
`register-model`, then reports `succeeded`. The trained model and its metrics are
also in MLflow at <http://localhost:15000>. If a step fails, select its node in the
run dialog and read **Node logs** to see the error.

Keep the run ID returned by this submission. The standalone development
gateway can show a successful sample named `run-demo` without executing any
work. A sample cannot verify training. Filter logs by the new run ID.
With pipeline-runner v0.2.0 you may see only step transitions. In the
fresh project, find the new version in **Models**, compare its metrics and
artifact with MLflow and copy its ID. Stop if you cannot identify the
version created by your run.

!!! info "Development preview of training logs"
    Runners with detailed step output report the fitted estimator under
    `train-model`, accuracy and AUC under `evaluate`, and the version and
    `model_id` under `register-model`. Match the ID to your registry entry.
    Log delivery is best effort. Check the runner version, log permissions
    and gateway connectivity if output is missing.

## Step 4: Deploy the model

!!! warning "Check the model name"
    On Compose, deploying replaces any running server with the same name,
    including one from another project. Use a dedicated test stack.

=== "Console"

    1. Open **Models** and find the `churn-classifier` row for your project in
       the **Registry** table. Its **Quality gate** shows `passed`.
    2. Click **Promote** to move it to the `production` stage.
    3. Click **Deploy**. Leave any canary weight at `0`. Check for a
       same-name server even if the console shows no warning, then confirm.

=== "SDK"

    ```python
    model_id = "<model-id-from-registry>"
    model = next(m for m in client.list_models()
                 if m.id == model_id and m.project_id == project.id)
    client.promote_model(model.id, stage="production")
    model = client.deploy_model(model.id)
    print(model.deployment_status, model.endpoint_url)
    ```

=== "curl"

    ```bash
    curl -s -b kionga.cookies "$KIONGA_URL/api/v1/models"
    curl -s -b kionga.cookies -X POST "$KIONGA_URL/api/v1/models/<model-id>/promote" \
      -H 'Content-Type: application/json' -d '{"stage":"production"}'
    curl -s -b kionga.cookies -X POST "$KIONGA_URL/api/v1/models/<model-id>/deploy" \
      -H 'Content-Type: application/json' -d '{"canary_weight":0}'
    ```

Kionga starts a model server for this version. The model's deployment status
becomes `serving` in the **Deployment** column, and the row shows a **Test**
button.
Kionga deploys only models whose quality gate passed.

## Step 5: Request a prediction

The model expects rows of 12 numeric features.

=== "Console"

    Click **Test** in the model's row. Click **Use example** to fill the
    **Request payload** with the model's saved input example, or enter the
    JSON below, replacing any text in the field. Then click **Predict**.

    ```json
    {"inputs": [[0.1,-1.2,0.5,2.0,0.3,-0.7,1.1,0.0,-0.4,0.9,-1.5,0.2]]}
    ```

=== "curl"

    ```bash
    curl -s -b kionga.cookies -X POST "$KIONGA_URL/api/v1/models/<model-id>/predict" \
      -H 'Content-Type: application/json' \
      -d '{"inputs": [[0.1,-1.2,0.5,2.0,0.3,-0.7,1.1,0.0,-0.4,0.9,-1.5,0.2]]}'
    ```

For the payload above, the response has this shape; the predicted class
depends on the model. The saved input example has 3 rows, so its response has
3 predictions:

```json
{"predictions": [1]}
```

The model server needs a short time to start after you deploy. If the first
request fails, wait a few seconds and send it again.

## Step 6: Chat with an agent {#talk-to-an-agent}

The local stack includes a customer-support agent built with LangGraph. Register
it in your project, then talk to it.

=== "Console"

    1. Open **Agents** and click **Deploy agent**.
    2. Select the `churn` project, set the **Name** to `customer-support`, and
       enter `kionga/agent-runtime:latest` as the **Image**. The local stack sets
       no default image, so the field starts empty.
    3. Keep the **Graph factory** `agents.customer_support.graph:build` and the
       **Model backend** `mock`.
    4. Click **Deploy agent**.
    5. When the agent's **Status** shows `ready`, click **Chat** in its row and ask
       `When are invoices issued?`.

=== "SDK"

    ```python
    agent = client.deploy_agent(
        project.id, "customer-support", "1.0",
        image="kionga/agent-runtime:latest",
        graph_module="agents.customer_support.graph:build",
    )
    reply = client.invoke_agent(agent.id, "When are invoices issued?")
    print(reply["reply"], reply["session_id"])
    ```

The agent answers, and the **Sessions** table records the conversation with its
turns and token usage. The local stack uses the `mock` language model, so the
reply starts with `[mock]` and needs no provider key. To use a real provider,
see [Using a real LLM](../guides/agents.md#using-a-real-llm).

!!! note "One shared agent runtime"
    On the local stack, every agent runs on one shared runtime that serves
    `agents.customer_support.graph:build` with the language model set by
    `KIONGA_LLM_BACKEND`. Kionga records the image and backend you choose, but uses
    them only on Kubernetes, where each agent gets its own runtime.

## What you built

You created a project, trained and registered a model with a real pipeline,
deployed it to a live endpoint, requested a prediction, and held a traced
conversation with an agent. Every action is in the audit log, and the
**Overview** page summarizes your work.

## Next steps

- Build your own flows: [Pipelines](../guides/pipelines.md).
- Work in notebooks: [Jupyter workbench](../guides/workbench.md).
- Serve your own models: [Models and serving](../guides/models-serving.md).
- Write your own agent: [Agents](../guides/agents.md).
- Explore online features and real-time scoring: [Features](../guides/features.md)
  and [Real-time processing](../guides/realtime.md).
- Automate Kionga: [Python SDK](../reference/python-sdk.md),
  [REST API](../reference/api.md), and [CLI](../reference/cli.md).
