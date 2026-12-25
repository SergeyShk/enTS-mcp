import re
import unicodedata
from functools import cache
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from enmorph import Analyzer

MIN_LATIN_SHARE = 0.5
MIN_KNOWN_SHARE = 0.75
MIN_WORDS = 5
# Short words are alike in many languages: a, de, le, no and the letters of l' and d'
MIN_LETTERS = 3
# A negative contraction is one word: the stump of didn't is not in the dictionary
WORD = re.compile(rf"[^\W\d_]+n['’]t\b|[^\W\d_]{{{MIN_LETTERS},}}")
# Fenced code, HTML tags, addresses, rows of a table
MARKUP = re.compile(
    r"```(?s:.*?)```|<[A-Za-z/!][^<>\n]*>|(?:https?://|www\.)\S+|^[ \t]*\|[^\n]*\|[ \t]*$", re.M
)
MAX_MARKUP_SHARE = 0.05
NO_LETTERS = (
    "The text has no letters: enTS computes the statistics over words, and for a text of "
    "numbers and signs their values make no sense"
)


@cache
def morph_analyzer() -> "Analyzer":
    """Analyzer of enMorph: the analyses of a word without context and the tags of a document"""
    from enmorph import Analyzer

    return Analyzer()


def language_warnings(text: str) -> list[str]:
    """
    Warnings about a text not in English

    Description:
        enTS counts syllables and analyzes words by the rules of English, so for a
        text in another language and a text without letters its values make no
        sense. A warning comes for a text without letters, for a text where fewer
        than half of the letters are Latin, and for a text of five or more words of
        three or more letters in lower case of which fewer than 75% are word forms of
        the enMorph dictionary, as in a Spanish, French, German, Italian or Dutch
        text; words with a capital initial, mostly proper names, are not counted.
        The share in the message is rounded down

    Arguments:
        text (str): Text passed to a tool

    Returns:
        list[str]: Warnings for the model; an empty list for an English text

    Example:
        >>> language_warnings("The dog eats meat and the cat drinks milk")
        []
        >>> language_warnings("El gato miraba a los pájaros y el perro dormía")
        ['Word forms of the English dictionary - only 50% of the words of 3 or more letters in lower case: the text seems not to be in English, and enTS counts syllables and analyzes words by the rules of English, so the values may make no sense']
        >>> language_warnings("Мама мыла раму")
        ['Letters of the Latin alphabet - only 0%: enTS computes the statistics by the rules of English, for a text in another language the values make no sense']
    """
    letters = [char for char in text if char.isalpha()]
    if not letters:
        return [NO_LETTERS]
    latin = sum("LATIN" in unicodedata.name(char, "") for char in letters)
    if latin / len(letters) < MIN_LATIN_SHARE:
        return [
            f"Letters of the Latin alphabet - only {_percent(latin, len(letters))}: enTS computes "
            "the statistics by the rules of English, for a text in another language the values "
            "make no sense"
        ]
    words = [word.lower() for word in WORD.findall(text) if not word[0].isupper()]
    if len(words) < MIN_WORDS:
        return []
    analyzer = morph_analyzer()
    known = {word: analyzer.is_known(word) for word in set(words)}
    count = sum(known[word] for word in words)
    if count / len(words) < MIN_KNOWN_SHARE:
        return [
            f"Word forms of the English dictionary - only {_percent(count, len(words))} of the "
            f"words of {MIN_LETTERS} or more letters in lower case: the text seems not to be in "
            "English, and enTS counts syllables and analyzes words by the rules of English, so "
            "the values may make no sense"
        ]
    return []


def markup_warnings(text: str) -> list[str]:
    """
    Warning about a text with the markup of a page in it

    Arguments:
        text (str): Text passed to a tool

    Returns:
        list[str]: Warning if code, HTML tags, links and rows of tables take more than 5% of
            the characters, or an empty list

    Example:
        >>> markup_warnings("The dog eats meat.")
        []
        >>> markup_warnings("<p>The dog</p> eats meat.")
        ['Code, HTML tags, links and rows of tables take 28% of the characters, and enTS counts them as words and sentences: pass the text without them']
    """
    count = sum(map(len, MARKUP.findall(text)))
    if count <= MAX_MARKUP_SHARE * len(text):
        return []
    return [
        f"Code, HTML tags, links and rows of tables take {_percent(count, len(text))} of the "
        "characters, and enTS counts them as words and sentences: pass the text without them"
    ]


def _percent(count: int, total: int) -> str:
    """Share in percent rounded down, so that 74.9% does not look like the threshold 75%"""
    return f"{100 * count // total}%"
