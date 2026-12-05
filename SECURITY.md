# Security notes

## Threat model (local operator tool)

- This library is a **local SQLite** memory store plus a trusted-operator CLI.
- `Access` (owner/session/project/permissions) must be constructed by a trusted side.
  Never deserialize client-supplied permission objects into `Access`.
- Process-local detail tickets are **not** a cross-process capability; treat CLI
  one-shot `open-details` as unsafe across process boundaries (use `read-fields`
  or `session`).
- `audit` is an owner-level raw SQLite view: it bypasses `--perm` / scope filters
  and can show hidden point text and forgotten rows. Restrict who can run it.
- Default `forget` leaves point `question`/`answer` text in the file; use
  `--erase-text` / `erase_point_text` when content scrubbing is required.
- Do not commit secrets, API keys, or production database files. `.gitignore`
  already drops `.env`, keys, and `*.db`.

## Reporting

Prefer opening a private report to the repository owner (`ohGGBob`) rather than
filing a public issue that includes production data.

If/when the public GitHub repository exists, GitHub private vulnerability
reports are also acceptable. Still avoid attaching production databases or
raw conversation dumps.

