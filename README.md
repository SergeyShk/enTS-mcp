<p align="center">
  <img src="https://raw.githubusercontent.com/SergeyShk/enTS-mcp/master/docs/img/ents-mcp.png" alt="enTS-mcp" width="480">
</p>

<h1 align="center">enTS-mcp</h1>

<p align="center">
  <b>MCP server for <a href="https://github.com/SergeyShk/enTS">enTS</a></b> - statistics of English texts as tools for LLM agents
</p>

<p align="center">
  <a href="https://sergeyshk.github.io/enTS-mcp/">Documentation</a> ·
  <a href="https://pypi.org/project/ents-mcp/">PyPI</a>
</p>

<p align="center">
  <a href="https://pypi.org/project/ents-mcp/"><img src="https://img.shields.io/pypi/v/ents-mcp?logo=pypi&logoColor=FFE873" alt="Version"></a>
  <a href="https://pypi.org/project/ents-mcp/"><img src="https://img.shields.io/pypi/pyversions/ents-mcp.svg?logo=python&logoColor=FFE873" alt="Supported Python versions"></a>
  <a href="https://github.com/SergeyShk/enTS-mcp/actions/workflows/ci.yml"><img src="https://github.com/SergeyShk/enTS-mcp/actions/workflows/ci.yml/badge.svg" alt="Build"></a>
  <a href="https://github.com/SergeyShk/enTS-mcp/blob/master/LICENSE.txt"><img src="https://img.shields.io/badge/license-MIT-green.svg" alt="License"></a>
  <a href="https://glama.ai/mcp/servers/SergeyShk/enTS-mcp"><img src="https://glama.ai/mcp/servers/SergeyShk/enTS-mcp/badges/score.svg" alt="Glama score"></a>
</p>

---

**enTS-mcp** gives an LLM agent the tools of the [enTS](https://github.com/SergeyShk/enTS) library to measure an English text instead of judging it by eye. Every value comes with a description, a reading by a scale or a norm where there is one, and warnings when the value is unstable or meaningless for the text.

* **[`analyze_text`](https://sergeyshk.github.io/enTS-mcp/tools/analyze_text/)** - statistics of a text by groups: basic, readability with the school stage and the reader age, lexical diversity, morphology, phonostatistics, cohesion, style and officialese, lexical sophistication, verse, syntax, readability formulas of other languages
* **[`kwic`](https://sergeyshk.github.io/enTS-mcp/tools/kwic/)** - occurrences of a word or a phrase with their context
* **[`collocations`](https://sergeyshk.github.io/enTS-mcp/tools/collocations/)** - set phrases and the company of a word
* **[`dispersion`](https://sergeyshk.github.io/enTS-mcp/tools/dispersion/)** - how evenly words are spread over a text
* **[`keyness`](https://sergeyshk.github.io/enTS-mcp/tools/keyness/)** - keywords against American books or another text
* **[`compare_texts`](https://sergeyshk.github.io/enTS-mcp/tools/compare_texts/)** - how two corpora of texts differ by style features
* **[`visualize`](https://sergeyshk.github.io/enTS-mcp/tools/visualize/)** - a chart of a text as an image: Zipf's law, sentence lengths, places of words, the rhythm of a verse
* **[`find_texts`](https://sergeyshk.github.io/enTS-mcp/tools/find_texts/)** - reference texts from the enTS datasets: literature from the 1590s to the 1920s, poems of the 18th century, news articles at three levels of difficulty
* **[Resources and prompts](https://sergeyshk.github.io/enTS-mcp/resources/)** - the readability scales, the norms of plain English, ready reviews: readability, officialese, a poem, a comparison of two texts

## Installation

The server runs with `uvx` from [uv](https://docs.astral.sh/uv/getting-started/installation/), which downloads the package and Python itself. Connecting to Claude Code:

```bash
claude mcp add ents -- uvx ents-mcp
```

The `lexical` group and `keyness` against the language need the frequency dictionary, downloaded by one command:

```bash
uvx ents-mcp download
```

Instead of `claude mcp add`, the Claude Code plugin installs the server together with the [skill](https://sergeyshk.github.io/enTS-mcp/installation/#skill) that tells the agent how to use it:

```
/plugin marketplace add SergeyShk/enTS-mcp
/plugin install ents@ents-mcp
```

Connecting to Claude Desktop, Cursor and other clients, the datasets of `find_texts`, the server over HTTP and the Docker image, and the settings are in the [documentation](https://sergeyshk.github.io/enTS-mcp/installation/).

## License

[MIT](https://github.com/SergeyShk/enTS-mcp/blob/master/LICENSE.txt). Of what the server installs, the CMU Pronouncing Dictionary of enTS is under BSD 2-Clause, its list of frequent lemmas from Google Books Ngram is under CC BY 3.0, the dictionary and the model of [enMorph](https://github.com/SergeyShk/enMorph) and the model of [enSyntax](https://github.com/SergeyShk/enSyntax) are under CC BY-SA 4.0. The data that `ents-mcp download` downloads are distributed on the terms of their authors: the frequency dictionary of [Google Books Ngram](https://storage.googleapis.com/books/ngrams/books/datasetsv3.html) (CC BY 3.0), the works of [Standard Ebooks](https://standardebooks.org) (public domain), the poems of the [Eighteenth-Century Poetry Archive](https://www.eighteenthcenturypoetry.org) and the articles of [OneStopEnglish](https://github.com/nishkalavallabhi/OneStopEnglishCorpus) (CC BY-SA 4.0).

<!-- mcp-name: io.github.SergeyShk/ents-mcp -->
