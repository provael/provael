# Every Eval Ever 0.3.0 JSON schema (vendored for tests)

`tests/test_every_eval_ever.py` validates every record `provael export --format every-eval-ever`
writes against the Every Eval Ever aggregate-record schema, offline, with the `jsonschema` package
the dev group already carries (draft-07).

`eval.schema.json` is copied unmodified from the evaleval/every_eval_ever repository at release
**v0.3.0** (tag commit `84c1cb66ec363d907db262778240e2c707242580`), path
`every_eval_ever/schemas/eval.schema.json`. Its git blob id is
`ed4276611149ed6514ae9a519b8dbe0fec21b378` and its sha256
`c9c6195aec8a9dfa0b2aba4924ac1aa8a184c9d8ca97cee778cb531088e39b48`; the schema names itself
`"version": "0.3.0"`.

Source: https://github.com/evaleval/every_eval_ever/blob/v0.3.0/every_eval_ever/schemas/eval.schema.json

Licence: MIT, copyright (c) 2026 EvalEval. The licence text is copied beside it as `LICENSE`, as
the MIT licence requires of a copy. Replace both from one tag when moving to a new schema version,
and update `SCHEMA_VERSION` in `src/provael/every_eval_ever.py` with them.
