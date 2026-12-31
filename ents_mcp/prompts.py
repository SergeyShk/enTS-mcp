import re
from pathlib import Path

from .inputs import FILE_SCHEME, is_link

READ_WARNINGS = (
    "First read the warnings in the responses of the tools: they say when the values are "
    "unstable or not computed (a short text, a dictionary not downloaded). Draw no conclusions "
    "from the values the warnings put in doubt, and say so."
)
FROM_CONVERSATION = (
    "The text to review is in the previous messages of the conversation: a pasted text or an "
    "attached file. If there is no text there, ask the user to send it and call no tools."
)
COMPARE_FROM_CONVERSATION = (
    "The texts A and B are in the previous messages of the conversation: the first text is A, "
    "the second is B. If there are not two texts there, ask the user to send them and call no "
    "tools."
)
COMPARE_ONE_FROM_CONVERSATION = (
    "The text {label} is in the previous messages of the conversation: a pasted text or an "
    "attached file. If it is not there, ask the user to send it and call no tools."
)
SOURCE = "The text is in {source}: the tools read it by path."
QUOTES = (
    "Take the quotations from the text itself: read the file or find the lines with kwic (window "
    "up to 50), do not quote from memory."
)
COMPARE_SOURCE = "Text {label} is in {source}: pass it in {paths}, not as a text."
COMPARE_PATHS = {
    "A": "a_paths of compare_texts and path of keyness",
    "B": "b_paths of compare_texts and reference_path of keyness",
}
TRUNCATED = (
    "The argument of the prompt came incomplete ({arguments}): a client such as Claude Code "
    "may cut it at the first space. {from_conversation} Tell the user that a long text should "
    "be pasted as a message and the prompt called without arguments."
)


LIKE_FILE = (
    "The argument of the prompt, {argument}, looks like the name of a file or an address of a "
    "page. The tools read a file by its absolute path in path: find the path, and if you cannot, "
    "ask the user for it; pass a page as its text."
)
# notes.txt, ./notes, @letters/notes, https://example.org/a, example.org/a
FILE_NAME = re.compile(
    r"@\S*[/\\]\S*|(?:\.{1,2}[/\\]|https?://)\S+|(?:[\w-]+\.)+[A-Za-z]{2,}/\S*|\S+\.[A-Za-z]\w{1,4}"
)


def is_text(argument: str) -> bool:
    """Whether an argument of a prompt is a text: one word is an argument the client cut"""
    return len(argument.split()) > 1


def is_source(argument: str) -> bool:
    """
    Whether an argument of a prompt is where the text is: an absolute path to a file or a link to a dataset

    Arguments:
        argument (str): Argument of the prompt

    Returns:
        bool: True for one line that is an absolute path («~/» and file:// allowed) or a link
            ents://datasets/... (is_link)

    Example:
        >>> is_source("~/My essays/letter.txt"), is_source("ents://datasets/english_literature?author=Jane Austen")
        (True, True)
        >>> is_source('"The'), is_source("The dog eats meat.")
        (False, False)
    """
    line = argument.strip()
    # Not every line that starts with «~» is a path: ~ Chapter One ~
    is_path = line.startswith(("~/", "~\\", FILE_SCHEME)) or Path(line).is_absolute()
    return "\n" not in line and (is_link(line) or is_path)


def unquoted(argument: str) -> str:
    """Argument of a prompt without the quotes around a path"""
    line = argument.strip()
    return line[1:-1] if len(line) > 2 and line[0] == line[-1] and line[0] in "\"'" else line


def source(text: str) -> str:
    """
    End of a prompt: the text passed or the instruction where to take it

    Description:
        A path to a file or a link to a dataset means that the tools read the
        text by path, an empty argument - that the text is already in the
        conversation, the name of a file - that the model finds its path, another
        argument of one word - that the client cut the text; then the model takes
        the text from the conversation and tells how to call the prompt

    Arguments:
        text (str): Text from the argument of the prompt

    Returns:
        str: Text under a heading or the instruction to take it from a path or the conversation

    Example:
        >>> source("The dog eats meat.")
        'Text:\\n\\nThe dog eats meat.'
        >>> source("ents://datasets/one_stop_english/12")
        'The text is in ents://datasets/one_stop_english/12: the tools read it by path. Take the ...'
        >>> source(" ") == FROM_CONVERSATION
        True
        >>> source('"The').startswith('The argument of the prompt came incomplete ("The)')
        True
    """
    path = unquoted(text)
    if is_source(path):
        return f"{SOURCE.format(source=path)} {QUOTES}"
    if is_text(text):
        return f"Text:\n\n{text}"
    if FILE_NAME.fullmatch(path):
        return f"{LIKE_FILE.format(argument=path)} {QUOTES}"
    if not text.strip():
        return FROM_CONVERSATION
    return TRUNCATED.format(arguments=text.strip(), from_conversation=FROM_CONVERSATION)


def readability_review(text: str = "") -> str:
    """Assess for which reader a text is written and suggest how to simplify it.

    :param text: Text in English, an absolute path to a file or a link ents://datasets/...; not given - the text from the previous messages of the conversation
    """
    return f"""Assess the readability of the text.

1. Call analyze_text with the groups basic, readability and syntax. If the user names the grade of the readers, pass it in reader_grade and the genre of the text in norms_genre: fiction or informational.
2. {READ_WARNINGS}
3. By the consensus grade and its interpretation name the school stage of the United States and the age of the reader. If the grade formulas, the reading ease and the Dale-Chall score disagree markedly, say so. With the grade of the readers judge by the features level_*, the norms of their stage: the stage of the consensus grade is nominal, for an informational text it runs above the grade of the readers. The scales and the norms are in the resource ents://scales/readability.
4. Explain what makes the text hard: the length of the sentences, long words, words of many syllables and unfamiliar words, the dependency distance and the depth of the tree, subordinate, participial and gerund clauses. Rely on the values, not on an impression.
5. Suggest specific edits with quotations from the text: which sentences to split, which words to replace.

{source(text)}"""


def officialese_review(text: str = "") -> str:
    """Find officialese in a text and suggest plain English replacements.

    :param text: Text in English, an absolute path to a file or a link ents://datasets/...; not given - the text from the previous messages of the conversation
    """
    return f"""Check the text for officialese, the administrative style.

1. Call analyze_text with the groups style and syntax.
2. {READ_WARNINGS}
3. Read the mean sentence length (style) and the share of the passive (syntax) by the norms of plain English, which are in the resource ents://scales/style.
4. Assess the markers of the administrative style, which have no norms: verbal nouns (the count also takes rarer nouns with the same suffixes that do not come from verbs - pigment, parchment: leave them out), compound prepositions and clichés (style), split predicates, chains of complements with of, noun strings and the ratio of nouns to verbs (syntax).
5. Give examples: the words and phrases of the markers of style are in their found; find the constructions of syntax in the text yourself; to show all the occurrences of a word in context, call kwic.
6. For every example suggest a plain replacement: "make a decision" - "decide", "prior to" - "before", "utilize" - "use", "the form must be completed by the applicant" - "you must complete the form".

{source(text)}"""


def verse_review(text: str = "") -> str:
    """Review a poem: meter, rhyme, line endings and sound patterns.

    :param text: Text in English, an absolute path to a file or a link ents://datasets/...; not given - the text from the previous messages of the conversation
    """
    return f"""Review the poem.

1. Call analyze_text with the groups verse and phon. The title and the name of the author count as lines of verse: if the poem has them, pass its lines without them in text, and read a file for that yourself.
2. {READ_WARNINGS}
3. Name the meter and its feet (iambic, 5 feet - the iambic pentameter), assess the departures from it: the pyrrhics, strong places without a stress, and the inverted feet, missing and extra syllables; if the meter is not determined, suggest what verse it is (free verse, accentual verse, a poem too short to tell).
4. Describe the rhyme by the schemes of the stanzas, the strophes and the form of the poem: perfect or imperfect (love - prove may have been a perfect rhyme for the poet: the sounds are those of today's American pronunciation); and the line endings: masculine, feminine, dactylic.
5. Quote the lines where sounds are repeated. The indices of alliteration and assonance of the group phon tell only whether the repetitions gather in places, and only in a text of 100 words and more: they do not say that a poem has no alliteration.
6. If the rhythm is worth showing, call visualize with chart = rhythm.

{source(text)}"""


def compare_review(text_a: str = "", text_b: str = "") -> str:
    """Compare two texts by style and vocabulary.

    :param text_a: First text (A), an absolute path to a file or a link ents://datasets/...; not given - the text from the previous messages of the conversation
    :param text_b: Second text (B), an absolute path to a file or a link ents://datasets/...; not given - the text from the previous messages of the conversation
    """
    arguments = {"A": text_a, "B": text_b}
    arguments = {
        label: unquoted(text) if is_source(unquoted(text)) else text
        for label, text in arguments.items()
    }
    given = {label: text for label, text in arguments.items() if is_text(text) or is_source(text)}
    files = {
        label: name
        for label, text in arguments.items()
        if label not in given and FILE_NAME.fullmatch(name := unquoted(text))
    }
    rest = {
        label: text.strip()
        for label, text in arguments.items()
        if label not in given and label not in files
    }
    notes = [f"Text {label}. {LIKE_FILE.format(argument=name)}" for label, name in files.items()]
    if rest:
        missing = (
            COMPARE_FROM_CONVERSATION
            if len(rest) == len(arguments)
            else COMPARE_ONE_FROM_CONVERSATION.format(label=", ".join(rest))
        )
        if cut := ", ".join(filter(None, rest.values())):
            missing = TRUNCATED.format(arguments=cut, from_conversation=missing)
        notes.append(missing)
    if files or any(map(is_source, given.values())):
        notes.append(QUOTES)
    texts = "\n\n".join(
        notes
        + [
            COMPARE_SOURCE.format(label=label, source=text.strip(), paths=COMPARE_PATHS[label])
            if is_source(text)
            else f"Text {label}:\n\n{text}"
            for label, text in given.items()
        ]
    )
    return f"""Compare the two texts by style and vocabulary.

1. Call compare_texts with a = [text A] and b = [text B]: the window size is chosen by the length of the texts. If one text is at least twice as long as the other, take a passage of it as long as the shorter one, but of at least 1000 words (of a file - as a text in a or b, not by its path). If compare_texts answers that there are fewer than two windows (a text of fewer than 200 words), compare the results of analyze_text for both texts with the groups basic, style, morph and syntax.
2. Call keyness with the text A and reference = the text B, then with positive = false: these are the words more and less frequent in A than in B.
3. {READ_WARNINGS} With one text per corpus the differences may be features of the text, not of the author or the genre.
4. If no difference is significant, say so first and give the features as observations on these texts, not as differences of style. Otherwise describe the differences with p_holm below 0.05, the largest absolute Cliff's delta first, and the keywords, with quotations from both texts.

{texts}"""
