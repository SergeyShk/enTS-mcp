from pathlib import Path

import pytest

from ents_mcp.prompts import (
    COMPARE_FROM_CONVERSATION,
    COMPARE_ONE_FROM_CONVERSATION,
    COMPARE_PATHS,
    COMPARE_SOURCE,
    FROM_CONVERSATION,
    LIKE_FILE,
    QUOTES,
    READ_WARNINGS,
    SOURCE,
    TRUNCATED,
    compare_review,
    officialese_review,
    readability_review,
    verse_review,
)

TEXT = "The dog eats meat."
TEXT_PROMPTS = [readability_review, officialese_review, verse_review]


@pytest.mark.parametrize(
    ("prompt", "calls"),
    [
        (
            readability_review,
            [
                "analyze_text with the groups basic, readability and syntax",
                "reader_grade",
                "norms_genre: fiction or informational",
                "ents://scales/readability",
            ],
        ),
        (
            officialese_review,
            ["analyze_text with the groups style and syntax", "kwic", "ents://scales/style"],
        ),
        (
            verse_review,
            ["analyze_text with the groups verse and phon", "visualize with chart = rhythm"],
        ),
    ],
)
def test_text_prompts(prompt, calls):
    message = prompt(TEXT)
    assert message.endswith(f"Text:\n\n{TEXT}")
    assert READ_WARNINGS in message
    for call in calls:
        assert call in message


def test_compare_review():
    message = compare_review("The first text.", "The second text.")
    assert "compare_texts with a = [text A] and b = [text B]: the window size is chosen" in message
    assert "keyness with the text A and reference = the text B" in message
    assert "fewer than two windows (a text of fewer than 200 words)" in message
    assert message.endswith("Text A:\n\nThe first text.\n\nText B:\n\nThe second text.")
    assert "suggests a window, call compare_texts once more with this window" in message


@pytest.mark.parametrize("prompt", TEXT_PROMPTS)
def test_text_from_conversation(prompt):
    """Without a text the prompt takes it from the conversation: Claude Code splits the arguments by spaces"""
    assert prompt().endswith(FROM_CONVERSATION)
    assert prompt("  ") == prompt()
    assert "Text:" not in prompt()


@pytest.mark.parametrize("prompt", TEXT_PROMPTS)
def test_truncated_argument(prompt):
    """Claude Code splits the arguments by spaces: of a text in quotes the first word comes"""
    message = prompt(' "My ')
    assert message.endswith(TRUNCATED.format(arguments='"My', from_conversation=FROM_CONVERSATION))
    assert "Text:" not in message


@pytest.mark.parametrize(
    ("arguments", "truncated"),
    [((), None), (('"text', 'A"'), '"text, A"')],
    ids=["empty", "truncated"],
)
def test_compare_from_conversation(arguments, truncated):
    """Without whole texts the comparison takes both texts from the conversation; a word counts as cut"""
    message = compare_review(*arguments)
    if truncated is None:
        assert message.endswith(COMPARE_FROM_CONVERSATION)
    else:
        assert message.endswith(
            TRUNCATED.format(arguments=truncated, from_conversation=COMPARE_FROM_CONVERSATION)
        )
    assert "Text A:" not in message


@pytest.mark.parametrize(
    ("arguments", "given", "missing", "truncated"),
    [
        (("The first text.",), "A", "B", None),
        (("", "The second text."), "B", "A", None),
        (('"text', "The second text."), "B", "A", '"text'),
    ],
    ids=["a", "b", "truncated-a"],
)
def test_compare_one_text(arguments, given, missing, truncated):
    """A whole argument is a text of the comparison, and only the missing one comes from the conversation"""
    message = compare_review(*arguments)
    instruction = COMPARE_ONE_FROM_CONVERSATION.format(label=missing)
    if truncated is not None:
        instruction = TRUNCATED.format(arguments=truncated, from_conversation=instruction)
    text = next(argument for argument in arguments if len(argument.split()) > 1)
    assert message.endswith(f"{instruction}\n\nText {given}:\n\n{text}")
    assert f"Text {missing}:" not in message


@pytest.mark.parametrize("prompt", TEXT_PROMPTS)
@pytest.mark.parametrize(
    "argument",
    [
        "~/letters/letter.txt",
        "~/My letters/a letter.txt",
        "file:///data/new%20letter.txt",
        str(Path.cwd() / "My letters" / "letter.txt"),
        "ents://datasets/one_stop_english/12",
        "ents://datasets/english_literature?author=Jane Austen",
    ],
)
def test_text_source(prompt, argument):
    """A path to a file or a link to a dataset in the argument goes to the tools in path"""
    message = prompt(f" {argument} ")
    assert message.endswith(f"\n\n{SOURCE.format(source=argument)} {QUOTES}")
    assert "came incomplete" not in message


@pytest.mark.parametrize("quote", ["'", '"'])
def test_quoted_source(quote):
    """The quotes around a path are not a part of it"""
    message = verse_review(f"{quote}~/letter.txt{quote}")
    assert f"\n\n{SOURCE.format(source='~/letter.txt')} " in message
    message = compare_review(f"{quote}~/letter.txt{quote}", "The second text.")
    assert (
        COMPARE_SOURCE.format(label="A", source="~/letter.txt", paths=COMPARE_PATHS["A"])
        in message
    )


@pytest.mark.parametrize(
    "argument",
    [
        "notes.txt",
        "./notes",
        "@letters/notes",
        "letters\\notes.md",
        "https://example.org/a",
        "en.wikipedia.org/wiki/Cat",
    ],
)
def test_like_file(argument):
    """The name of a file is not a text the client cut: the model looks for its path"""
    note = LIKE_FILE.format(argument=argument)
    assert readability_review(argument).endswith(f"{note} {QUOTES}")
    message = compare_review(argument, "The second text.")
    assert message.endswith(f"\n\nText A. {note}\n\n{QUOTES}\n\nText B:\n\nThe second text.")


@pytest.mark.parametrize("argument", ["Sir/Madam", "and/or", "a.m.", "@john"])
def test_slash_in_word(argument):
    """The first word of a letter the client cut is not the name of a file"""
    assert "came incomplete" in readability_review(argument)


def test_compare_like_file():
    """The name of a file for one text leaves the place of the other: the conversation"""
    note = LIKE_FILE.format(argument="letter.txt")
    for texts, label, other in ((("letter.txt", ""), "A", "B"), (("", "letter.txt"), "B", "A")):
        conversation = COMPARE_ONE_FROM_CONVERSATION.format(label=other)
        end = f"Text {label}. {note}\n\n{conversation}\n\n{QUOTES}"
        assert compare_review(*texts).endswith(end)
    message = compare_review("letter.txt", "The")
    assert f"Text A. {note}\n\nThe argument of the prompt came incomplete (The)" in message
    both = compare_review("a.txt", "b.txt")
    assert "Text A. " in both and "Text B. " in both and "conversation" not in both


@pytest.mark.parametrize("text", ["~ Chapter One ~", "~/letter.txt\nThe second line"])
def test_text_not_source(text):
    """A line that starts with a tilde and is not a path and a text of several lines are texts"""
    assert readability_review(text).endswith(f"Text:\n\n{text}")


def test_compare_sources():
    """The paths of the comparison go to a_paths and path, b_paths and reference_path"""
    message = compare_review("~/a.txt", "ents://datasets/eighteenth_century_poetry?author=Pope")
    assert message.endswith(
        f"\n\n{QUOTES}\n\n"
        + COMPARE_SOURCE.format(label="A", source="~/a.txt", paths=COMPARE_PATHS["A"])
        + "\n\n"
        + COMPARE_SOURCE.format(
            label="B",
            source="ents://datasets/eighteenth_century_poetry?author=Pope",
            paths=COMPARE_PATHS["B"],
        )
    )
    message = compare_review("~/a.txt", "The second text.")
    assert message.endswith(
        "pass it in a_paths of compare_texts and path of keyness, not as a text.\n\nText B:\n\nThe second text."
    )
    assert QUOTES in message
    assert QUOTES not in compare_review("The first text.", "The second text.")
    message = compare_review('"text', "~/b.txt")
    assert message.endswith(
        TRUNCATED.format(
            arguments='"text', from_conversation=COMPARE_ONE_FROM_CONVERSATION.format(label="A")
        )
        + f"\n\n{QUOTES}\n\n"
        + COMPARE_SOURCE.format(label="B", source="~/b.txt", paths=COMPARE_PATHS["B"])
    )
