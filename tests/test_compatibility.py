from importlib import resources
from importlib.metadata import requires, version

from packaging.requirements import Requirement
from packaging.version import Version
import pytest
import spacy

from misaki import data, en, espeak
from misaki.token import MToken


def test_upstream_phonemizer_dependency():
    dependencies = {Requirement(item).name for item in requires("misaki")}
    assert "phonemizer" in dependencies
    assert "phonemizer-fork" not in dependencies
    assert Version(version("phonemizer")) >= Version("3.4.0")


@pytest.mark.parametrize("british", [False, True])
def test_lexicon_resources(british):
    lexicon = en.Lexicon(british=british)
    assert lexicon.golds["hello"]
    assert lexicon.silvers
    assert resources.files(data).joinpath("ja_words.txt").read_text(encoding="utf-8")


@pytest.mark.parametrize("british", [False, True])
def test_english_g2p_without_model_download(monkeypatch, british):
    monkeypatch.setattr(spacy.util, "is_package", lambda name: True)
    monkeypatch.setattr(spacy, "load", lambda name, enable: spacy.blank("en"))
    g2p = en.G2P(british=british, fallback=lambda token: ("", 0))
    phonemes, tokens = g2p("Hello world.")
    assert phonemes
    assert tokens
    assert all(token.phonemes is not None for token in tokens)
    assert "".join(token.text + token.whitespace for token in tokens) == "Hello world."


def test_espeak_fallback():
    fallback = espeak.EspeakFallback(british=False)
    phonemes, rating = fallback(MToken(text="compatibility", tag="NN", whitespace=""))
    assert phonemes
    assert rating == 2


def test_transformer_g2p_fails_before_downloading(monkeypatch):
    def unexpected_download(*args, **kwargs):
        pytest.fail("Unsupported G2P must fail before downloading a model")

    monkeypatch.setattr(spacy.cli, "download", unexpected_download)
    with pytest.raises(RuntimeError, match="trf=False"):
        en.G2P(trf=True)
