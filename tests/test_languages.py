import pytest


def test_japanese_width_normalization():
    pytest.importorskip("fugashi")
    pytest.importorskip("jaconv")
    from misaki.cutlet import Cutlet

    cutlet = Cutlet.__new__(Cutlet)
    assert cutlet._normalize_text("\uff21\uff22\uff23 \uff76\uff9e") == "ABC \u30ac"


def test_japanese_openjtalk():
    pytest.importorskip("pyopenjtalk")
    from misaki.ja import JAG2P

    phonemes, tokens = JAG2P(version="pyopenjtalk")("\u3053\u3093\u306b\u3061\u306f\u3002")
    assert phonemes
    assert tokens


@pytest.mark.parametrize("version", [None, "1.1"])
def test_chinese_g2p(version):
    pytest.importorskip("jieba")
    pytest.importorskip("pypinyin")
    from misaki.zh import ZHG2P

    phonemes, _ = ZHG2P(version=version)("\u4f60\u597d\u4e16\u754c\u3002")
    assert phonemes


def test_korean_g2p():
    pytest.importorskip("jamo")
    pytest.importorskip("nltk")
    from misaki.ko import KOG2P

    phonemes, _ = KOG2P()("\uc548\ub155\ud558\uc138\uc694.")
    assert phonemes


def test_vietnamese_g2p():
    pytest.importorskip("underthesea")
    from misaki.vi import VIG2P

    phonemes, tokens = VIG2P(enable_en_g2p=False)("Xin ch\u00e0o.")
    assert phonemes
    assert tokens
