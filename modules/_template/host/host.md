# <Name> operations

Hosting operations for `/jdi-review --mr`, `/jdi-mr` and the MR at the end of a route. What to do with the result — in the core: `approaches/process/review.md` (`--mr`) and `approaches/process/mr-threads.md`; here only how to get and send data. No CLI or not authorized — no operation: the role follows the "no slot" column of slot `host.*` (`core/modules.md`, «Slots»).

## <a id="mr"></a>MR

Number from the link: <link pattern → number>. Command: <command>.

| core field | <Name> |
|---|---|
| source branch | |
| target branch | |
| author | |
| last commit | |
| link | |
| title | |

## <a id="threads"></a>Threads

Command: <command fetching all MR threads, paginated>.

| core field | <Name> |
|---|---|
| thread id (needed to reply) | |
| system note — discard | |
| root and replies | |
| author, text, time | |
| file and line | |
| resolvable | |
| resolved | |

## <a id="reply"></a>Thread reply

Command: <command replying in a thread by thread id>. From the response — the note id.

Review findings into the MR (`/jdi-review --mr`, `approaches/process/review.md#mr-post`): <command or script: plan without writing; with the post flag — a thread on a diff line with the level prefix, the rest — one general comment; own earlier threads are not duplicated>. Writing — only after the user's «yes» on the plan.

## <a id="open"></a>Open the MR

Command: <command opening a draft MR from the task branch into the base with a literal title and description>. From the output — the MR link. The task's MR at the end of a route (`approaches/process/git.md`, «MR») — only on the user's «yes».
