## Summary

<!-- What and why -->

## Checklist

- [ ] `./scripts/ci.sh` passes locally
- [ ] Characterization test added/updated if behavior changed
- [ ] `upstream/` untouched
- [ ] Reserved defaults unchanged unless explicitly justified
- [ ] Docs / CHANGELOG updated when user-facing

## Test plan

```bash
./run_tests.sh
# optional:
# RUN_TYPES=1 RUN_SHELLCHECK=1 RUN_EXAMPLES=1 RUN_PACKAGING=1 ./scripts/ci.sh
```
