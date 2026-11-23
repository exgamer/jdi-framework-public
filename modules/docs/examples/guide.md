# Service deployment (training example)

Reader — the on-call engineer. Before starting, read [rollback](#rollback) and the task list in `docs/tasks/`.

## Steps

1. Build the image:

```bash
make build
```

2. Check that the service responds: <https://status.example.com/health>.

3. Count the sections of this guide (the documentation check runs this example):

```bash run
grep -c "^## " guide.md
```

```text output
2
```

## Rollback

Restore the previous version — [steps](#steps), with the previous release tag.
