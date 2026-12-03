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
  --ref (git rev-parse v0.9.5) `
  --tag v0.9.5 `
  --python 3.15.2 `
  --output dist\0.9.5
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

## Optional Windows runtimes

English model inference on Windows x64 supports both spaCy 3.8 models with Thinc 10.0.0. For the default BART fallback with Transformers 5.25.1, install `kernels==0.19.1` in the same runtime. The eSpeak example in the README uses the eSpeak fallback directly.

CPython 3.15.2 on Windows x64 requires native builds for several optional language dependencies. Prepare each wheel in an x64 Visual Studio developer shell with the Windows SDK. Install the wheels into the same environment as Misaki.

- Japanese uses `fugashi==1.5.2` and `pyopenjtalk-plus==0.4.1.post10`. Build fugashi against the [upstream MeCab 0.996 Windows SDK](https://github.com/chezou/mecab/releases/tag/mecab-0.996-msvc-5). Build OpenJTalk separately, using its own bundled MeCab headers. Combining the two include directories can select the wrong header.
- Korean uses `mecab-python3==1.0.12` and `python-mecab-ko-dic==2.1.1.post2`. Install these explicitly on CPython 3.15. The binary wheels published upstream for MeCab 1.0.12 target older CPython versions. In the source distribution, regenerate `src/MeCab/MeCab_wrap.cpp` from `MeCab.i` using SWIG 4.5.1 with `-O -builtin -c++ -python` and the MeCab SDK include path. Set the Windows SDK directory in the upstream build configuration to the directory containing `mecab.h`, `libmecab.lib` and `libmecab.dll`. Compile the wrapper with `/DPyString_Check=PyBytes_Check /DPyString_AsString=PyBytes_AsString` to preserve its original Python 3 typemap. In the Python package initializer, use the generated static accessor `_MeCab.Tagger.version()` for `VERSION`. The Korean frontend also uses the NLTK `cmudict` corpus.
- Vietnamese uses `underthesea==9.5.0` with `underthesea-core==3.3.2`. Build the native module with Rust and the MSVC environment initialized. Set `PYO3_USE_ABI3_FORWARD_COMPATIBILITY=1` when building this dependency on CPython 3.15.

If MeCab is outside the normal DLL search path, retain the handle returned by `os.add_dll_directory(meCabSdkDirectory)` in the Python process before importing a MeCab-backed tokenizer.
