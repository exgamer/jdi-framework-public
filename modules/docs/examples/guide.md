# Deploy the service

Use this when you release a new version of the service (training example). Result: the new release runs on the production host and answers the health check.

## Before you start

- Reader — the on-call engineer. Read [rollback](#rollback) and the task list in `.jdi/tasks/` first.
- Access: deploy rights on the production host.
- Tools: `make`, `docker`, `curl`, bash on Linux or macOS.

Check that the release tag has the form `MAJOR.MINOR.PATCH` (the example value is `2.4.1`):

```bash run
echo "2.4.1" | grep -E '^[0-9]+\.[0-9]+\.[0-9]+$'
```

```text output
2.4.1
```

## Steps

1. Build the image:

   On the build machine, in the project directory:

   ```bash
   make build TAG=<TAG>
   ```

   `<TAG>` is the release tag, for example `2.4.1`; replace it wherever `<TAG>` appears below.

   Expected: the command ends without errors.

2. Check that the image is built, on the build machine:

   ```bash
   docker image ls service
   ```

   Expected: a line `service` with the tag you set in `<TAG>`.

3. Deploy the image, on the production host:

   ```bash
   make deploy TAG=<TAG>
   ```

   Expected: the line `deployed <TAG>`.

## Check the result

Ask the service for its health, from any machine with access to the status page <https://status.example.com/health>:

```bash
curl -s https://status.example.com/health
```

Expected: the answer `ok` and the version equal to your `<TAG>`.

## Rollback

On the production host, deploy the previous release again:

```bash
make deploy TAG=<PREVIOUS_TAG>
```

`<PREVIOUS_TAG>` is the tag of the release that ran before yours, for example `2.4.0`; use it only in this section.

Expected: the line `deployed <PREVIOUS_TAG>`. Then repeat the command from [Check the result](#check-the-result); Expected: the version equal to `<PREVIOUS_TAG>` in the answer.

## Troubleshooting

- `make deploy` fails with an unknown tag — the image was not built with that tag — repeat step 1 with the same `<TAG>`.
- The health answer shows the old version — the deploy did not reach the host — repeat step 3 and check again.
