# Decomposition: CSV export (training example of module product)
Max size: 2d

| id | task | result | criterion | size | kind | depends on |
|---|---|---|---|---|---|---|
| T1 | Encoding of the accounting program | encoding chosen | file opens without broken letters | 4h | research: encoding unknown | — |
| T2 | Export button and file | accountant downloads CSV | month with sales → file | 2d | user | T1 |
| T3 | Empty month message | accountant sees why no file | empty month → message | 1d | user | T2 |
