# Reproducible release build

Build releases from an exact Git tag or reviewed commit. The builder exports
the tracked source into isolated directories; local `.venv`, `.wheel-verify`,
`dist`, pytest caches, and untracked files cannot enter the package.

Requirements:

- Git
- `uv`
- CPython 3.15.2 for the current package line
- the normal network/cache required to resolve the locked build backend

From the repository root:

```powershell
python scripts\build_release.py `
  --repo . `
  --ref 7e69ac16cf444c734d5317d83aece627f4a74a1d `
  --tag py315-2026.12.02 `
  --python 3.15.2 `
  --output C:\releases\misaki-py315
```

The output path must not exist. The builder refuses a mismatched remote tag.
It builds twice from separate Git archives and requires byte-identical wheel
and source-distribution output. It verifies every tracked source file that is
included in the sdist, rejects local environments and caches, checks package
name/version/`Requires-Python`, and writes:

- the wheel
- the source distribution
- `provenance.json`
- `SHA256SUMS.txt`

Afterward, create clean virtual environments and install the wheel in one and
the sdist in another. Run the locked test suite in both. Download every
proposed release file back after upload and compare it with `SHA256SUMS.txt`.
Do not move a Git tag or overwrite the manifest to conceal an artifact
mismatch.
