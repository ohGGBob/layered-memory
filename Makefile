# Local convenience targets (no publish).
.PHONY: test ci examples packaging morning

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
