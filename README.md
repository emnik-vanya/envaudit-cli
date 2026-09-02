# envaudit-cli

Small stdlib-only checker that diffs a real `.env` against a required-key
schema (usually `.env.example`) and reports what drifted.

## Why

`.env.example` rots. A key gets added in one place and forgotten in
another, and the failure shows up later as an empty string in production
config. This tool makes the drift visible before deploy.

## What it checks

- keys present in the schema but missing from the target
- keys present but set to an empty value (mute with `--allow-empty`)
- keys in the target that the schema does not list (`--ignore-extra`)
- malformed lines: missing `=`, empty key, unreadable file

## Usage

```sh
python src/envaudit.py .env .env.example
```

One line per issue:

```
missing DATABASE_URL: key not present
empty   SMTP_HOST: value is empty
2 issue(s) across 9 required keys
```

`--json` prints the same report as JSON. Exit codes: 0 clean, 1 issues
found, 2 parse or read failure.

## Notes

- Parser handles `export FOO=bar`, single and double quotes, `#` comments.
- Quoted values keep `#`; unquoted values drop inline comments.
- Only the schema key set matters; schema values are ignored.
- No interpolation, no network, no writes to the target file.

## Tests

```sh
python -m unittest discover -s tests
```
