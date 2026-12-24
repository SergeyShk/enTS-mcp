import pytest

from ents_mcp.language import NO_LETTERS, language_warnings

KNOWN = "Word forms of the English dictionary - only {} of the words of 3 or more letters in lower case: "


@pytest.mark.parametrize(
    ("text", "start"),
    [
        ("El gato miraba a los pájaros y el perro dormía", KNOWN.format("50%")),
        ("Le chat est sur la table et il ne veut pas descendre", KNOWN.format("57%")),
        ("Der Hund frisst Fleisch und die Katze trinkt ihre Milch gerne", KNOWN.format("33%")),
        ("Мама мыла раму", "Letters of the Latin alphabet - only 0%: "),
        ("Ελλάδα Hiya", "Letters of the Latin alphabet - only 40%: "),
    ],
    ids=["spanish", "french", "german", "cyrillic", "greek"],
)
def test_language_warnings(text, start):
    (warning,) = language_warnings(text)
    assert warning.startswith(start)


@pytest.mark.parametrize(
    "text",
    [
        "Every cloud has a silver lining. The dog eats meat — and the cat, milk.",
        "I don't think he'll come, and she isn't sure they've left.",
        "It isn't cold and it doesn't rain.",
        "He didn’t know what she wasn’t telling him, and it doesn’t matter.",
        "Mary and John live in London with Peter and Lucy Smith.",
        "El gato duerme",
        "Ελλάδα Greece",
        "Tired Nature's sweet restorer, balmy Sleep! He, like the world, his ready visit pays",
    ],
    ids=[
        "english",
        "contractions",
        "negations",
        "curly-apostrophe",
        "names",
        "few-words",
        "half-latin",
        "verse",
    ],
)
def test_no_language_warnings(text):
    assert language_warnings(text) == []


def test_no_letters():
    assert language_warnings("123 456 7.89 2024") == [NO_LETTERS]


def test_threshold():
    """Three of four words of the dictionary, 75%, are not below the threshold"""
    assert language_warnings("dog cat house vbnmq " * 2) == []
    assert language_warnings("dog cat vbnmq grblx " * 2)
