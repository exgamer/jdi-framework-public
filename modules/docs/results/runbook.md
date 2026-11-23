# Template: runbook

Type `how-to`. Rules — slot `docs.guides` (`doc-ops`), «Runbook».

````markdown
# Runbook: <alert name or operation>

Owner: <team>. Last checked: <YYYY-MM-DD>, version <x.y>.

## What it means

<What fired, the threshold, the user impact.> Urgency: <page now | next business day>.

## Diagnose

1. <Check>:

   ```bash
   <command with <PLACEHOLDERS>>
   ```

   Normal: <output>. Bad: <output> — go to step <n> of «Mitigate».

2. Dashboard: [<name>](<https://…>) — look at <panel>.

## Mitigate

1. <Fastest safe action>. Check: <command and expected result>. Undo: <how>.
2. <Next action>. Check: <…>. Undo: <…>.

## Escalate

If not resolved in <n> min or <condition> — <rota or channel>.

## Related

- Postmortems: <links>. Dashboards: <links>. Service README: <link>.
````
