# The first query

A training chapter. Data lives in a table: rows are records, columns are fields. A query tells the database which columns and rows to return.

```sql
SELECT name, city FROM clients WHERE city = 'Almaty';
```

This query returns the names and cities of clients from Almaty.

## Exercise

Return the names of clients from Astana.
Expected result: a list of names, one per row.

## Summary

A query names columns after SELECT and filters rows with WHERE. In the next chapter we add grouping and count clients by city.
