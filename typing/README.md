# File structure

This table is meant to allow pipelines to programmatically determine
whether or not they can run nextclade on their genome and which nextclade
dataset to use when doing so.

## Rows

Although this table is intended to be a lookup table based on the first
column (the NCBI tax ID), it is also intended to be an *ordered* table.
Specifically: earlier rows take precedence over later rows. If your taxon
of interest is equal to or taxonomically below (more specific) than the ID
in column 1, you can use the information in that row to run nextclade--however,
if your taxon of interest matches more than one row, use the earliest match.
In other words: when adding new rows to this table, if your new taxid
falls under or over any existing rows, put the most specific taxid earlier
in the table.

## Columns

The columns in the table are:

1. NCBI Tax ID -- any taxon at or below (more specific) than this taxid can use Nextclade.
2. Nextclade dataset name -- use this to run `nextclade dataset get --name=` to retrieve the correct dataset
3. Nextclade dataset names, `|`-delimited -- for segmented viruses that need more than
   one dataset (e.g. influenza HA and NA, or the S/M/L segments of a bunyavirus). May be blank.

## Which dataset column to read

Column 3 was added after column 2, so that consumers of either vintage keep working
against the same table. Read the columns **by header name**, not by position:

- If you do not know about column 3, read column 2 and ignore any further columns.
  Every row has a column 2 value, so this always yields a usable dataset.
- If you do know about column 3: when it is non-blank it **supersedes** column 2 --
  use its list and do not consult column 2. When it is blank, or the column is absent
  from an older copy of the table, fall back to column 2.

Two rules follow from that, and CI enforces both:

- A non-blank column 3 **must contain the column 2 value** as one of its elements.
  Otherwise an older and a newer consumer would type the same taxon against different
  datasets, with nothing to signal the disagreement.
- Elements may not be empty, so no leading, trailing or doubled `|`, and no element may
  be repeated within a row.

The order of column 3 is meaningful: it sets the order of each dataset's results in the
consumer's outputs. It is not required to start with the column 2 value, only to contain it.
