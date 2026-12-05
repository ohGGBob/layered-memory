# Local convenience targets (no publish).
.PHONY: bootstrap test ci examples packaging morning types shellcheck doc-counts version-sync spdx refresh-snapshot verify

bootstrap:
	bash scripts/bootstrap_dev.sh

test:
	./run_tests.sh

ci:
	./scripts/ci.sh

examples:
	bash examples/run_all.sh

packaging:
	bash scripts/check_packaging.sh

morning:
	bash scripts/check_morning.sh

types:
	bash scripts/check_types.sh

shellcheck:
	bash scripts/check_shell.sh

doc-counts:
	bash scripts/check_doc_counts.sh

version-sync:
	bash scripts/check_version_sync.sh

refresh-snapshot:
	bash scripts/refresh_morning_snapshot.sh

spdx:
	bash scripts/check_spdx.sh

# Broader local gate (still no publish / no remotes).
verify: types shellcheck doc-counts version-sync spdx
	RUN_EXAMPLES=1 RUN_PACKAGING=1 ./scripts/ci.sh
