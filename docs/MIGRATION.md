# From single-file upstream to the package

## Layout

| Upstream (this repo) | Packaged |
| --- | --- |
| `upstream/layered_memory.py` | `src/layered_memory/service.py` (0.4.1+ may diverge) |
| `upstream/test_layered_memory.py` | `tests/test_layered_memory.py` (plus many characterization tests) |

## Import

```python
# before
from layered_memory import MemoryService, Access  # if the single file was on PYTHONPATH

# after (pip install -e .)
from layered_memory import MemoryService, Access, __version__
```

## Behavior notes since packaging

- **0.4.1**: `correct_summary` / `attest` honor summary `permission`; omitting `observed_at` preserves `observed`; `confirm` rejects expired fields; expired tickets are evicted on lookup.
- **0.4.2**: optional `forget(..., erase_text=True)`, `get_memory`, and `run_decay(..., project=, session=)`. Defaults unchanged.
- CLI: `layered-memory` console script / `python -m layered_memory`.

## Verify

```bash
./scripts/ci.sh
cmp upstream/layered_memory.py src/layered_memory/service.py || true  # expect diverge after 0.4.1
```

## Dev checks (optional)

```bash
pip install -e '.[dev]'   # mypy + build; or just: bash scripts/check_types.sh
bash scripts/check_types.sh
bash scripts/check_shell.sh
```

`service.py` stays lightly annotated on purpose (upstream heritage + SHA pin).

