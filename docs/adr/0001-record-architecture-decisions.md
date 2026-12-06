# 0001. Record architecture decisions

- **Status:** Accepted
- **Date:** 2026-12-05

## Context

Several choices in this project are deliberate but look arbitrary without
their reasons: showing pandas and duckdb next to Polars, committing notebook
outputs and data, and storing times in UTC while showing New York time, among
others. Without a written record, contributors may undo these choices or
spend time re-arguing them.

The project already records methodological choices (thresholds, grouping rules,
derived metrics and their basis) in [METHODS.md](../../METHODS.md). Those need
no second record.

## Decision

Record project and engineering decisions as architecture decision records
(ADRs) in `docs/adr/`, following Michael Nygard's format (Context, Decision,
Consequences).

- Name each file `NNNN-short-title.md`, numbered in sequence. Never reuse or
  renumber a number.
- Start from [template.md](template.md).
- Don't edit an accepted ADR's decision. To change it, write a new ADR and
  mark the old one "Superseded by" the new one.
- Methodological choices stay in METHODS.md. An ADR that touches one links to
  its METHODS.md entry instead of restating it.

## Consequences

The reasons behind a decision stay with the repository, and later decisions
can be read against earlier ones. Writing an ADR takes a little effort, so
record only decisions that would be costly to undo or likely to be questioned
later.
