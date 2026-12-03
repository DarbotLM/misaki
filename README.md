# misaki

[Complete speech-stack wiki](https://darbotlm.github.io/kokoro-onnx/misaki/overview/) |
[Fork releases](https://github.com/DarbotLM/misaki/releases) |
[Misaki 0.9.5](https://github.com/DarbotLM/misaki/releases/tag/v0.9.5) |
[Installation and verification](https://darbotlm.github.io/misaki/)

Misaki is a G2P engine designed for [Kokoro](https://github.com/hexgrad/kokoro) models.

### Python 3.15.2 checkout

English uses upstream `phonemizer>=3.6.0` (with `numpy>=2.5.5`, `torch>=2.15.0`,
`transformers>=5.25.1`, `spacy>=3.8.20`, `thinc>=10.0.0`, and `pip>=26.3`), including its eSpeak
data-path API. This matches Kokoro ONNX and avoids installing two distributions
that overwrite the same `phonemizer` module. Existing environments can migrate
with `uv sync --locked --all-extras --reinstall-package phonemizer`.

This local fork is `misaki==0.9.5` and requires **CPython 3.15.x** (validated with 3.15.2)
(`>=3.15,<3.16`). Older runtimes are no longer supported. Place the native
CPython 3.15 Windows wheels from the paired [fonnx release](https://github.com/DarbotLM/fonnx/releases/tag/py315-2026.12.02)
in `../dist/wheels-cp315`; uv uses that shared wheelhouse for Thinc 10, spaCy 3.8.20,
and the curated-transformer dependencies. From this directory:

```powershell
uv sync --locked --extra trf --python 3.15.2
uv run --no-sync python -m pytest tests/test_compatibility.py
uv build
```

The default English out-of-vocabulary neural fallback also needs `kernels==0.19.1` with Transformers 5.25.1. After syncing, install it with `uv pip install kernels==0.19.1`. For eSpeak fallback, pass `espeak.EspeakFallback(british=False)` to `en.G2P`.

For English only, use `uv sync --locked --extra en`. Supported extras are `en`,
`trf`, `ja`, `ko`, `zh`, and `vi`. The sibling Kokoro project resolves this checkout through
its local uv source mapping. With pip, install from this checkout using
`python -m pip install --find-links ../dist/wheels-cp315 ".[en]"`.

On Windows x64, installing all language extras also builds native extensions for
Japanese and Vietnamese. Use an x64 Visual Studio developer shell with the
Windows SDK and Rust toolchain. The Japanese tokenizer needs the
[MeCab SDK used by fugashi](https://github.com/chezou/mecab/releases/tag/mecab-0.996-msvc-5).
Its upstream build looks for the headers, import library and DLL in `C:\mecab`.
Korean on CPython 3.15 also needs a separately built MeCab Python binding and the Korean dictionary. See the [optional Windows runtime notes](BUILDING.md#optional-windows-runtimes).
Then run `uv sync --locked --all-extras` and `uv run --no-sync python -m pytest`.

English uses **spaCy 3.8.20 compiled natively against Thinc 10.0.0** (`cp315`)
and the latest compatible PyTorch 2.15 / Transformers stack. **Both `trf=False`
(`en_core_web_sm`) and `trf=True` (`en_core_web_trf`) are supported and validated
on Python 3.15.2** via the `misaki[trf]` extra (`spacy-curated-transformers 0.3.1`,
`curated-transformers 0.1.1`, and `curated-tokenizers 0.0.9` `cp315` wheels from
[`DarbotLM/fonnx`](https://github.com/DarbotLM/fonnx/releases/tag/py315-2026.12.02)).


Language smoke tests may download the Open JTalk dictionary and NLTK CMU corpus.
Model and corpus downloads require network access on first use. Pure English
compatibility tests use local dictionary data and do not download neural models.
Upgrade the lockfile with `uv lock --upgrade`; a configured mirror may lag PyPI.

[Misaki 0.9.5](https://github.com/DarbotLM/misaki/releases/tag/v0.9.5)
provides a wheel, source distribution, build provenance and SHA-256 checksums.
See the [installation guide](https://darbotlm.github.io/misaki/) for the native wheels and English models.

Hosted demo: https://hf.co/spaces/hexgrad/Misaki-G2P

### English Usage
After installing this checkout in a Python 3.15.2 notebook:
```py
# Install this local checkout with its English extra before running the cell.

from misaki import en

g2p = en.G2P(trf=False, british=False, fallback=None) # no transformer, American English

text = '[Misaki](/misˈɑki/) is a G2P engine designed for [Kokoro](/kˈOkəɹO/) models.'

phonemes, tokens = g2p(text)

print(phonemes) # misˈɑki ɪz ə ʤˈitəpˈi ˈɛnʤən dəzˈInd fɔɹ kˈOkəɹO mˈɑdᵊlz.
```

To fallback to espeak:
```py
# Installing espeak varies across platforms, this silent install works on Colab:
!apt-get -qq -y install espeak-ng > /dev/null 2>&1

# The local English extra includes upstream phonemizer and espeakng-loader.

from misaki import en, espeak

fallback = espeak.EspeakFallback(british=False) # en-us

g2p = en.G2P(trf=False, british=False, fallback=fallback) # no transformer, American English

text = 'Now outofdictionary words are handled by espeak.'

phonemes, tokens = g2p(text)

print(phonemes) # nˈW Wɾɑfdˈɪkʃənˌɛɹi wˈɜɹdz ɑɹ hˈændəld bI ˈispik.
```

### English
- https://github.com/explosion/spaCy
- https://github.com/savoirfairelinux/num2words
- https://github.com/hexgrad/misaki/blob/main/EN_PHONES.md

### Japanese
The second gen Japanese tokenizer now uses pyopenjtalk with full unidic, enabling pitch accent marks and improved phrase merging. Deep gratitude to [@sophiefy](https://github.com/sophiefy) for invaluable recommendations and nuanced help with pitch accent.
- https://github.com/r9y9/pyopenjtalk
- https://github.com/polm/unidic-py

The first gen Japanese tokenizer mainly relies on cutlet => fugashi => mecab => unidic-lite, with each being a wrapper around the next. Deep gratitute to [@Respaired](https://github.com/Respaired) for helping me learn the ropes of Japanese tokenization before any Kokoro model had started training.
- https://github.com/polm/cutlet
- https://github.com/polm/fugashi
- https://github.com/ikegami-yukino/jaconv
- https://github.com/studio-ousia/mojimoji

### Korean
The Korean tokenizer is copied from 5Hyeons's g2pkc fork of Kyubyong's widely used g2pK library. Deep gratitute to [@5Hyeons](https://github.com/5Hyeons) for kindly helping with Korean and extending the original code by [@Kyubyong](https://github.com/Kyubyong).
- https://github.com/5Hyeons/StyleTTS2/tree/vocos/g2pK/g2pkc
- https://github.com/Kyubyong/g2pK

### Chinese
The second gen Chinese tokenizer adapts better logic from paddlespeech's frontend. Jieba now cuts and tags, and pinyin-to-ipa is no longer used.
- https://github.com/PaddlePaddle/PaddleSpeech/tree/develop/paddlespeech/t2s/frontend

The first gen Chinese tokenizer uses jieba to cut, pypinyin, and pinyin-to-ipa.
- https://github.com/fxsjy/jieba
- https://github.com/mozillazg/python-pinyin
- https://github.com/stefantaubert/pinyin-to-ipa

### Vietnamese
- https://github.com/v-nhandt21/Viphoneme

### TODO
- [ ] Data: Compress [data](https://github.com/hexgrad/misaki/tree/main/misaki/data) (no need for indented json) and eliminate redundancy between gold and silver dictionaries.
- [ ] Fallbacks: Train seq2seq fallback models on dictionaries using [this notebook](https://github.com/Kyubyong/nlp_made_easy/blob/master/PyTorch%20seq2seq%20template%20based%20on%20the%20g2p%20task.ipynb).
- [ ] Homographs: Escalate hard words like `axes bass bow lead tear wind` using BERT contextual word embeddings (CWEs) and logistic regression (LR) models (`nn.Linear` followed by sigmoid) as described in [this paper](https://assets.amazon.science/c3/db/23ca18d7450d8dbb5b80a11fcdd3/homograph-disambiguation-with-contextual-word-embeddings-for-tts-systems.pdf). Assuming `trf=True`, BERT CWEs can be accessed via `doc._.trf_data`, see [en.py#L479](https://github.com/hexgrad/misaki/blob/main/misaki/en.py#L479). Per-word LR models can be trained on [WikipediaHomographData](https://github.com/google-research-datasets/WikipediaHomographData), [llama-hd-dataset](https://github.com/facebookresearch/llama-hd-dataset), and LLM-generated data.
- [x] More languages: Add `ko.py`, `ja.py`, `zh.py`.
- [x] Per-language pip installs

### Acknowledgements
- 🛠️ Misaki builds on top of many excellent G2P projects linked above.
- 🌐 Thank you to all native speakers who advised and contributed G2P in many languages.
- 👾 Kokoro Discord server: https://discord.gg/QuGxSWBfQy
- 🌸 Misaki is a Japanese name and a [character in the Terminator franchise](https://terminator.fandom.com/wiki/Misaki) along with [Kokoro](https://github.com/hexgrad/kokoro?tab=readme-ov-file#acknowledgements).

<img src="https://static.wikia.nocookie.net/terminator/images/2/2e/Character_Misaki.png/revision/latest?cb=20240914020038" width="400" alt="misaki" />
