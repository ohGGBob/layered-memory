# shellcheck shell=bash
# Shared identity pins for CI / morning gates. Source from other scripts.
# upstream/ must remain this baseline; live service.py may diverge after 0.4.1.
# Exported so shellcheck (and sourced callers) treat them as intentional.
export UPSTREAM_SHA="9be6b577160eea93c81e575ce1316dbec7a9be92204cb9890b40a9eb8ac306bb"
# Authoring-box pin for the 0.4.2 service.py tree (update when intentionally editing service).
export SERVICE_SHA="bb1306a9c29a333ef9719a9de2963ac8df760a09e91a469b6cd4256b6989a4af"
