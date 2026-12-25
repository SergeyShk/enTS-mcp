from fastmcp import FastMCP

from . import __version__
from .compare import compare_texts, keyness
from .corpus import collocations, dispersion, kwic
from .datasets import datasets_status, find_texts
from .tools import analyze_text

INSTRUCTIONS = """Statistics of English texts computed by the enTS library. The tools measure a text so that it is not judged by eye: every value comes with a description of what it computes, and the warnings of the result say when the values make no sense for the text.

Which tasks to call them for:
- for which age and school stage a text is, how hard it is - analyze_text with the groups basic and readability;
- lexical diversity, how rich the vocabulary is - analyze_text with the group diversity;
- how rare the words of a text are - the group lexical; parts of speech and forms - morph; sentence structure, passive, phrasal verbs - syntax; links between sentences - cohesion;
- whether a text is plain English, officialese - the groups style and syntax;
- the meter, rhyme and form of a poem - the group verse; the sound of a text - phon;
- readability formulas of German and Italian for comparison with other tools - the group unadapted_readability;
- keywords of a text against the language or another text - keyness;
- how a word is used, quotations with context - kwic;
- set phrases and the company of a word - collocations; how evenly a word is spread over a text - dispersion;
- how two texts or corpora differ in style, authorship, a text by a person or by a model - compare_texts;
- a reference text or corpus (the sonnets of a poet, the prose of a classic, articles for learners of a known level) - find_texts, then its links in path, reference_path, a_paths or b_paths.

Pass a text from a file through path instead of sending it whole. What the datasets of enTS hold and whether they are downloaded is in the resource ents://datasets."""
READ_ONLY = {"readOnlyHint": True, "idempotentHint": True, "openWorldHint": False}

mcp = FastMCP("enTS-mcp", instructions=INSTRUCTIONS, version=__version__)
mcp.tool(analyze_text, title="Analysis of an English text", annotations=READ_ONLY)
mcp.tool(kwic, title="Concordance", annotations=READ_ONLY)
mcp.tool(collocations, title="Collocations", annotations=READ_ONLY)
mcp.tool(dispersion, title="Dispersion of words", annotations=READ_ONLY)
mcp.tool(keyness, title="Keywords", annotations=READ_ONLY)
mcp.tool(compare_texts, title="Comparison of corpora", annotations=READ_ONLY)
mcp.tool(find_texts, title="Texts of the datasets", annotations=READ_ONLY)

mcp.resource(
    "ents://datasets",
    title="Datasets",
    description="Datasets of enTS: what is in them, the filters of find_texts and whether they "
    "are downloaded",
    mime_type="text/markdown",
)(datasets_status)
