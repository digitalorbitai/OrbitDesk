"""Latin spelling for names given in Devanagari (Hindi, Marathi, Nepali, Sanskrit).

The mapping of letters is done by the `indic-transliteration` library. It writes the "a" that
Hindi does not pronounce ("rāhula" for राहुल) and uses diacritics, so two steps are added:

1. Before: silent "a" sounds are removed (राहुल → Rahul, not Rahula) and a few characters the
   library does not know (ऑ, ॉ, ॐ) are replaced.
2. After: diacritics are turned into plain ASCII letters (ś → sh, ā → a, ṃ → n or m ...).

Any spelling produced this way is a best guess: a name can be written in Latin in several valid
ways (Ram / Rama, Deepak / Dipak) and software cannot know which one the person uses. That is why
callers keep the original text next to the Latin one. This module never raises: if a name cannot
be converted it is returned unchanged.
"""

from __future__ import annotations

import logging
import re
import unicodedata
from dataclasses import dataclass

from indic_transliteration import sanscript
from indic_transliteration.sanscript import transliterate

logger = logging.getLogger(__name__)

_HAS_DEVANAGARI = re.compile("[ऀ-ॿ]")
# A run of Devanagari letters. The two dandas (U+0964, U+0965) are punctuation, handled apart.
_DEVANAGARI_RUN = re.compile("[ऀ-ॣ०-ॿ‌‍]+")
_JOINERS = re.compile("[‌‍]")  # zero-width (non-)joiners inserted by some keyboards

_VIRAMA = "्"
_NUKTA = "़"

# Characters the library does not support, replaced by the vowel they stand for.
_REPLACEMENTS = {
    "ऑ": "ओ", "ऒ": "ओ", "ॉ": "ो", "ॊ": "ो",   # "o" as in "doctor"
    "ऍ": "ए", "ऎ": "ए", "ॅ": "े", "ॆ": "े",   # "e"
    "ॲ": "अ",
    "ॐ": "ओम्",
    "।": ".", "॥": ".",
}

# Name endings with a well-known Latin spelling that the general rules would not give
# (हरप्रीत → Harpreet, not Harprit). The part before the ending is converted normally.
_NAME_ENDINGS = {
    "प्रीत": "preet",
    "दीप": "deep",
    "जीत": "jeet",
    "वीर": "veer",
    "वाल": "wal",    # अग्रवाल → Agrawal, धालीवाल → Dhaliwal
    "वारी": "wari",  # तिवारी → Tiwari
    "वाड़": "wad",   # गायकवाड़ → Gayakwad
}


# ------------------------------------------------------------ character classes --

def _is_consonant(ch: str) -> bool:
    code = ord(ch)
    return 0x0915 <= code <= 0x0939 or 0x0958 <= code <= 0x095F or 0x0978 <= code <= 0x097F


def _is_dependent_vowel(ch: str) -> bool:
    code = ord(ch)
    return 0x093A <= code <= 0x094C or code in (0x0955, 0x0956, 0x0957, 0x0962, 0x0963)


def _is_independent_vowel(ch: str) -> bool:
    code = ord(ch)
    return 0x0904 <= code <= 0x0914 or code in (0x0960, 0x0961) or 0x0972 <= code <= 0x0977


def _is_modifier(ch: str) -> bool:
    """Candrabindu, anusvara and visarga: sounds that follow the vowel."""
    return 0x0900 <= ord(ch) <= 0x0903


# ----------------------------------------------------------- silent "a" removal --

@dataclass
class _Syllable:
    cluster: tuple[str, ...]   # consonants joined together (empty for a standalone vowel)
    vowel: str                 # "explicit" (has its own vowel), "inherent" (the default "a") or "none"
    coda: bool                 # followed by anusvara, chandrabindu or visarga
    silence_at: int | None     # index in the word where a virama silences the inherent "a"


def _parse(word: str) -> list[_Syllable]:
    syllables: list[_Syllable] = []
    i, size = 0, len(word)
    while i < size:
        ch = word[i]
        if _is_consonant(ch):
            cluster: list[str] = []
            while True:
                cluster.append(ch)
                i += 1
                if i < size and word[i] == _NUKTA:
                    i += 1
                silence_at = i
                if i < size and word[i] == _VIRAMA:
                    i += 1
                    if i < size and _is_consonant(word[i]):
                        ch = word[i]
                        continue  # the cluster goes on: क्ष, श्र, ...
                    vowel = "none"
                elif i < size and _is_dependent_vowel(word[i]):
                    i += 1
                    vowel = "explicit"
                else:
                    vowel = "inherent"
                break
            coda = False
            while i < size and _is_modifier(word[i]):
                coda = True
                i += 1
            syllables.append(_Syllable(tuple(cluster), vowel, coda, silence_at))
        elif _is_independent_vowel(ch):
            i += 1
            coda = False
            while i < size and _is_modifier(word[i]):
                coda = True
                i += 1
            syllables.append(_Syllable((), "explicit", coda, None))
        else:
            i += 1  # digits, signs and anything else take no part in the rule
    return syllables


def _drop_silent_a(word: str) -> str:
    """Silence the "a" Hindi does not pronounce, by adding a virama after its consonant.

    - At the end of a word: राम → Ram, but a word ending in a joined cluster keeps it
      (कृष्ण → Krishna, सत्य → Satya) because the cluster cannot be said without a vowel.
    - Inside a word: सलमान → Salman, राजकुमार → Rajkumar, कमलेश → Kamlesh. This is only done when
      the next syllable is not the last one (so अंजलि → Anjali, कमला → Kamala, शकुंतला → Shakuntala),
      never in the first syllable, and not before a syllable whose vowel is itself dropped
      (समझ → Samajh), a doubled cluster (मोहम्मद → Mohammad) or a cluster opening with र
      (कुलकर्णी → Kulkarni, where the र closes the syllable before it).
    """
    syllables = _parse(word)
    count = len(syllables)
    if count < 2:
        return word

    def can_be_silent(s: _Syllable) -> bool:
        return s.vowel == "inherent" and not s.coda and len(s.cluster) == 1

    silent: set[int] = set()
    if can_be_silent(syllables[-1]):
        silent.add(count - 1)

    for i in range(count - 2, 0, -1):
        current, before, after = syllables[i], syllables[i - 1], syllables[i + 1]
        if not can_be_silent(current):
            continue
        if before.vowel == "none":
            continue
        if i + 1 == count - 1:
            continue  # the next syllable is the last: keep the vowel (Anjali, Kamala)
        if not after.cluster or after.vowel == "none" or (i + 1) in silent:
            continue  # the next syllable must keep a vowel of its own to lean on
        if len(after.cluster) > 1 and (after.cluster[0] == after.cluster[1] or after.cluster[0] == "र"):
            continue  # doubled consonant (म्म) or a repha (र्ण) closing this syllable
        silent.add(i)

    if not silent:
        return word
    marks = sorted((syllables[i].silence_at for i in silent), reverse=True)  # type: ignore[type-var]
    for position in marks:
        word = word[:position] + _VIRAMA + word[position:]
    return word


# -------------------------------------------------------------- Latin spelling --

def _to_plain_latin(iast: str) -> str:
    """Turn the library's IAST output (with diacritics) into plain ASCII letters."""
    text = unicodedata.normalize("NFC", iast.lower())
    text = re.sub("r\u0324$", "d", text)                                        # द्रविड़ → Dravid
    for source, target in (
        ("k͟h", "kh"), ("ġ", "gh"), ("r̤h", "rh"), ("r̤", "r"),  # nukta letters ख़ ग़ ड़ ढ़
        ("jñ", "gy"),                                                           # ज्ञ
        ("ṝ", "ri"), ("ṛ", "ri"), ("ḷ", "li"), ("ḻ", "l"),
        ("ś", "sh"), ("ṣ", "sh"), ("ḥ", "h"),
        ("'", ""), ("|", "."),
    ):
        text = text.replace(source, target)
    text = re.sub(r"c(h?)", lambda m: "chh" if m.group(1) else "ch", text)      # च → ch, छ → chh
    text = re.sub(r"(?<=[sdtjkh])v", "w", text)                                 # श्व स्व द्व → shw sw dw
    text = re.sub(r"[ṃ~]h", "ngh", text)                                        # सिंह → Singh
    text = re.sub(r"[ṃ~](?=[pbm])", "m", text)                                  # nasal before p/b/m
    text = re.sub(r"[ṃ~]", "n", text)
    text = text.translate(str.maketrans("āīūṅñṭḍṇ", "aiunntdn"))
    text = unicodedata.normalize("NFKD", text)
    return text.encode("ascii", "ignore").decode("ascii")


def _spell_word(word: str) -> str:
    word = _drop_silent_a(word)
    latin = _to_plain_latin(transliterate(word, sanscript.DEVANAGARI, sanscript.IAST))
    return latin[:1].upper() + latin[1:]


def _convert_run(run: str) -> str:
    run = _JOINERS.sub("", run)
    if not _HAS_DEVANAGARI.search(run):
        return run
    for source, target in _REPLACEMENTS.items():
        run = run.replace(source, target)
    for ending, latin_ending in _NAME_ENDINGS.items():
        if run.endswith(ending):
            stem = run[: -len(ending)]
            return _spell_word(stem) + latin_ending if stem else latin_ending.capitalize()
    return _spell_word(run)


def devanagari_to_latin(text: str) -> str:
    """Spell the Devanagari parts of `text` in Latin letters; other text is left as it is.

    राहुल शर्मा → Rahul Sharma. May raise on unexpected input: use `to_latin_name` when saving.
    """
    for source in ("।", "॥"):
        text = text.replace(source, ".")
    converted = _DEVANAGARI_RUN.sub(lambda match: _convert_run(match.group()), text)
    return " ".join(converted.split())


@dataclass(frozen=True)
class LatinName:
    name: str | None       # what to store and show: Latin if the input was Devanagari
    original: str | None   # the text as received, only when it was converted; otherwise None


def to_latin_name(name: str | None) -> LatinName:
    """Latin spelling of a name for storage, keeping the original script alongside.

    Names without Devanagari are returned unchanged (`original` is None). If conversion fails or
    gives nothing usable, the name is kept as received so a call report is never lost.
    """
    if name is None or not _HAS_DEVANAGARI.search(name):
        return LatinName(name, None)
    try:
        latin = devanagari_to_latin(name)
    except Exception:  # noqa: BLE001 - a name must never make the webhook fail
        logger.warning("Could not convert a Devanagari name to Latin; keeping it as received")
        return LatinName(name, None)
    if not latin or _HAS_DEVANAGARI.search(latin):
        return LatinName(name, None)
    return LatinName(latin, name.strip())
