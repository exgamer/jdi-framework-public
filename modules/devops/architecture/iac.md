# Infrastructure as code

Cloud resources, clusters, DNS, buckets, queues — described in code and changed by a reviewed plan. Tools — Terraform/OpenTofu, Pulumi, CloudFormation, Ansible for hosts; workloads in the cluster — `patterns/kubernetes.md`. A tag's finding level — `review-tags.md`.

---

## <a id="code"></a>Everything in code

- Every resource the service needs is in code: network, cluster, database, bucket, DNS record, IAM role, alert channel (`infra-not-in-code`).
- A manual change in a cloud console (an incident fix) — repeated in code the same day or reverted; a drift check (`terraform plan` on a schedule, the GitOps tool's sync status) shows the rest.
- An existing hand-made resource — imported into state (`terraform import`, `import` blocks), not created a second time.

## <a id="layout"></a>Layout

- Reusable **modules** (network, database, service) with typed inputs and outputs; **environments** — thin roots calling the modules with their values (`envs/staging`, `envs/prod`), one state per environment.
- Provider and module versions pinned (`required_providers` with a version, the lock file `.terraform.lock.hcl` committed).
- Names and tags of resources: `service`, `env`, `owner`, `cost-center` — cost and ownership are found by tag (`patterns/cost.md`).
- Secrets are not inputs in plain files: read from the secret store in code, outputs with secrets marked `sensitive`.

## <a id="plan"></a>Plan and apply

- State — remote (an encrypted bucket with versioning, Terraform Cloud, the GitLab state backend), with a lock; never local for a shared environment (`iac-plan-unreviewed`, `security.md#iac`).
- Flow: MR → CI runs `fmt -check`, `validate`, a linter (tflint), a policy check (Checkov, tfsec/Trivy config) and `plan` → the plan output is posted to the MR → review → `apply` of **that saved plan** after merge, by CI.
- A plan that destroys or replaces a stateful resource (DB, bucket, volume) — stops for the user's decision; such resources have `prevent_destroy` / deletion protection.
- Production apply — only by CI with an environment approval, not from a laptop.

## <a id="hosts"></a>Hosts without a cluster

- Host config — Ansible (or cloud-init) from git, idempotent: a second run changes nothing.
- No manual SSH changes: a fix goes into the playbook and is applied; a host is replaceable from code (a fresh host from the image and the playbook).
- OS and package updates on a schedule; SSH by key only, no root login, access through a bastion or SSM.
