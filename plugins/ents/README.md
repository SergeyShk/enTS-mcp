# enTS

The plugin gives Claude the tools of the MCP server [enTS-mcp](https://github.com/SergeyShk/enTS-mcp) for measuring an English text instead of judging it by eye: readability with the school stage and the age of the reader, officialese, the meter, rhyme and form of a poem, lexical diversity, morphology, syntax, keywords, concordance, collocations, comparison of texts by style, charts of a text and a search for reference texts in the enTS datasets. The skill `ents` tells Claude which tool to call for a task and how to read the response, and holds ready reviews: readability, officialese, a poem, a comparison of two texts.

## What the plugin runs

- The MCP server `ents` by the command `uvx ents-mcp` at the version pinned in `.mcp.json`. It needs [uv](https://docs.astral.sh/uv/getting-started/installation/): on the first start it downloads the package `ents-mcp` and its dependencies from PyPI.
- The server runs in Claude Code and in Cowork on the user's computer. In the claude.ai chat and Claude Desktop the plugin gives only the skill, and in Claude Desktop the server is connected by the bundle or by hand, as the [documentation](https://sergeyshk.github.io/enTS-mcp/installation/#clients) describes.
- The server computes the statistics locally and sends the texts nowhere.
- The group `lexical` and `keyness` without a reference need the frequency dictionary, and the search of texts `find_texts` needs the datasets. They are downloaded from GitHub by the command `uvx ents-mcp download` (a dataset - `uvx ents-mcp download <dataset>`), only when the user runs it.

## Installation in Claude Code

```
/plugin marketplace add SergeyShk/enTS-mcp
/plugin install ents@ents-mcp
```

Documentation: https://sergeyshk.github.io/enTS-mcp/. MIT license.
