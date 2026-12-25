from fastmcp import FastMCP

from . import __version__
from .tools import analyze_text

INSTRUCTIONS = """Statistics of English texts computed by the enTS library. The tools measure a text so that it is not judged by eye: every value comes with a description of what it computes, and the warnings of the result say when the values make no sense for the text.

Which tasks to call them for:
- for which age and school stage a text is, how hard it is - analyze_text with the groups basic and readability;
- lexical diversity, how rich the vocabulary is - analyze_text with the group diversity;
- how rare the words of a text are - the group lexical; parts of speech and forms - morph; sentence structure, passive, phrasal verbs - syntax; links between sentences - cohesion;
- whether a text is plain English, officialese - the groups style and syntax;
- the meter, rhyme and form of a poem - the group verse; the sound of a text - phon;
- readability formulas of German and Italian for comparison with other tools - the group unadapted_readability.

Pass a text from a file through path instead of sending it whole."""
READ_ONLY = {"readOnlyHint": True, "idempotentHint": True, "openWorldHint": False}

mcp = FastMCP("enTS-mcp", instructions=INSTRUCTIONS, version=__version__)
mcp.tool(analyze_text, title="Analysis of an English text", annotations=READ_ONLY)
