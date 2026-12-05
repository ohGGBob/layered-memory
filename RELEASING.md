# Releasing (postponed)

Public push is **on hold** until the owner explicitly asks. This checklist is for that day.

## Pre-flight

On a fresh authoring box: `bash scripts/bootstrap_dev.sh` (and install `make` / `shellcheck` if desired).


```bash
bash scripts/check_morning.sh
bash scripts/check_types.sh
bash scripts/check_shell.sh
bash scripts/check_doc_counts.sh
VERIFY_SERVICE_SHA=1 ./scripts/ci.sh
```

Confirm:

- [ ] `upstream/` SHA still matches `scripts/baseline_hashes.sh`
- [ ] Live `service.py` SHA matches the pin (or pin updated intentionally)
- [ ] No secrets in the tree (`.env`, keys, production `*.db`)
- [ ] Version in `pyproject.toml` / `layered_memory.__version__` / CHANGELOG / CITATION.cff agree
- [ ] Test count in README / ACCEPTANCE / REVIEW-INDEX / PRINCIPLES matches the suite
- [ ] Optional: `make verify` (types + shellcheck + doc-counts + examples + packaging)

## Create the empty GitHub repo (owner device)

Repo name already pre-filled in `pyproject.toml` URLs: `ohGGBob/layered-memory`.

```bash
# on a machine with gh auth — do not do this from the agent without explicit ask
gh repo create ohGGBob/layered-memory --public --source=. --remote=origin --push
```

Or create empty on github.com, then:

```bash
git remote add origin git@github.com:ohGGBob/layered-memory.git
git push -u origin main
```

## After first push

- [ ] Confirm Actions CI is green on 3.10–3.13
- [ ] Confirm MIT LICENSE renders on the repo home
- [ ] Optional: enable private vulnerability reporting in GitHub settings

Do **not** attach production memory databases to releases.
