---
name: Feature request
about: Propose an API, CLI, or docs change
title: ""
labels: enhancement
---

## Problem

<!-- What is hard or missing today? -->

## Proposal

<!-- Concrete API/CLI/docs change -->

## Defaults

Does this flip a reserved default?

- [ ] No
- [ ] Yes (explain why, and how callers opt in/out)

Reserved defaults: retention from `started`; default `forget` leaves point text; `expires` beats permanent; default `run_decay` owner-global; default non-WAL; L1 `Hit.summary` may be `None`.

## Tests / docs

<!-- Characterization test plan; which docs need updates -->
