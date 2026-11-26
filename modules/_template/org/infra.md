# Company infrastructure

The summary of the company's infrastructure for every project of the team (slot `org.infra`). No file — the summary of each machine (`tools/systems/systems.py infra-set`), none — roles go without it. Form — `approaches/process/systems.md#infra`: the sections below in this order, one fact per line, «none» for an empty one, no secrets; `python3 tools/systems/systems.py infra-write --check <this file>` checks the form without writing.

## Environments
- <environments and clusters: names, what runs where>

## CI/CD
- <pipelines, runners, how a release goes>

## Registries
- <image and package registries>

## Databases
- <managed databases, versions, who owns them>

## Brokers
- <message brokers and queues>

## Network and access
- <zones, ingress, VPN, who reaches what>

## Deploy standards
- <manifests, charts, required probes and resources>

## Monitoring
- <logs, metrics, traces, alerts>

## Constraints
- <what a project must respect>
