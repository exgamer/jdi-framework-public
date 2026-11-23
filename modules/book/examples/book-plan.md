# Plan: SQL for analysts (training example of module book)

Reader: an analyst without SQL experience — after the course writes queries with grouping.
Kind: course
Prerequisites: a spreadsheet user; SQLite 3 installed
Environment: any OS with the `sqlite3` command line; Windows — the official sqlite-tools archive
Style: "you", short sentences, one new idea per paragraph

## Chapters

| # | chapter | file | words from | words to | goal | topics | status |
|---|---|---|---|---|---|---|---|
| 1 | The first query | `docs/book/01-first-query.md` | 30 | 140 | after the chapter the reader can select columns and filter rows | table, query, SELECT, WHERE | written |
| 2 | Grouping | `docs/book/02-grouping.md` | ~800 | | after the chapter the reader can count rows per group | GROUP BY, COUNT | planned |

## Glossary

| term | do not write | definition |
|---|---|---|
| query | request, qry | a command that asks the database for data |
| table | tbl | rows of records with named columns |
