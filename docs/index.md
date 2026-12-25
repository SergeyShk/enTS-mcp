# enTS-mcp

![enTS-mcp](img/ents-mcp.svg)

**enTS-mcp** is an [MCP](https://modelcontextprotocol.io) server for [enTS](https://sergeyshk.github.io/enTS/), a library of statistics of English texts. It gives an LLM agent tools to measure a text instead of judging it by eye: readability, lexical diversity, morphology, syntax, meter and rhyme, comparison of corpora - each value with a description, a reading by a scale or a norm where there is one, and a warning when it is unstable or meaningless for the text.

!!! note

    The server is in development: the commands of these pages will work with the first release, 0.1.0.

## Features

<div class="grid cards" markdown>

-   :material-chart-box-outline:{ .lg .middle } __Text statistics__

    ---

    Eleven groups of enTS statistics: basic, readability with the school stage and the reader age of the United States, lexical diversity, morphology, phonostatistics, cohesion, style and officialese, lexical sophistication, verse, syntax, readability formulas of other languages

    [:octicons-arrow-right-24: `analyze_text`](tools/analyze_text.md)

-   :material-text-search:{ .lg .middle } __Concordance__

    ---

    All occurrences of a word or a phrase with their context, by word form or by lemma

    [:octicons-arrow-right-24: `kwic`](tools/kwic.md)

-   :material-link-variant:{ .lg .middle } __Collocations__

    ---

    Set phrases and the company of a word by eight association measures

    [:octicons-arrow-right-24: `collocations`](tools/collocations.md)

-   :material-chart-scatter-plot:{ .lg .middle } __Word dispersion__

    ---

    How evenly words are spread over the text: the measures of Gries and others

    [:octicons-arrow-right-24: `dispersion`](tools/dispersion.md)

-   :material-key-variant:{ .lg .middle } __Keywords__

    ---

    Words that are more frequent in the text than in American books or in another text

    [:octicons-arrow-right-24: `keyness`](tools/keyness.md)

-   :material-compare-horizontal:{ .lg .middle } __Corpus comparison__

    ---

    How two corpora of texts differ by style features: authorship attribution, genres, human and model texts

    [:octicons-arrow-right-24: `compare_texts`](tools/compare_texts.md)

-   :material-chart-line:{ .lg .middle } __Text charts__

    ---

    Zipf's law, sentence lengths, word places, verse rhythm - as an image with a summary in numbers

    [:octicons-arrow-right-24: `visualize`](tools/visualize.md)

-   :material-bookshelf:{ .lg .middle } __Dataset texts__

    ---

    Reference texts from the enTS datasets: prose, poems, drama and nonfiction from the 1590s to the 1920s, poems of the 18th century, news articles at three levels of difficulty

    [:octicons-arrow-right-24: `find_texts`](tools/find_texts.md)

-   :material-ruler:{ .lg .middle } __Resources__

    ---

    Readability scales, norms of the school stages and of plain English, the state of the dictionary and of the datasets

    [:octicons-arrow-right-24: Resources](resources.md#resources)

-   :material-message-text-outline:{ .lg .middle } __Prompts__

    ---

    Typical reviews: readability, officialese, a poem, a comparison of two texts

    [:octicons-arrow-right-24: Prompts](resources.md#prompts)

</div>

## Example

Asked "can a fourth grader read this story?", the agent calls `analyze_text` with the `readability` group, the grade of the reader and the genre, and gets not just the numbers but their reading, the norms of the school stage and caveats. The text is the opening of *Alice's Adventures in Wonderland*:

=== "Call"

    ``` json
    {
      "name": "analyze_text",
      "arguments": {
        "text": "Alice was beginning to get very tired of sitting by her sister on the bank, and of having nothing to do: once or twice she had peeped into the book her sister was reading, but it had no pictures or conversations in it, “and what is the use of a book,” thought Alice “without pictures or conversations?”\n\nSo she was considering in her own mind (as well as she could, for the hot day made her feel very sleepy and stupid), whether the pleasure of making a daisy-chain would be worth the trouble of getting up and picking the daisies, when suddenly a White Rabbit with pink eyes ran close by her.",
        "groups": ["readability"],
        "reader_grade": 4,
        "norms_genre": "fiction",
        "descriptions": false
      }
    }
    ```

=== "Result"

    ``` json
    {
      "readability": {
        "consensus_grade": {"value": 22.0, "interpretation": "graduate school (over 22 years)"},
        "flesch_reading_ease": {"value": 35.69, "interpretation": "college"},
        "flesch_kincaid_grade": {"value": 22.32, "interpretation": "graduate school (over 22 years)"},
        "coleman_liau_index": {"value": 7.821, "interpretation": "middle school, grades 6-8 (11-14 years)"},
        "automated_readability_index": {"value": 26.16, "interpretation": "graduate school (over 22 years)"},
        "smog_index": {"value": 12.16, "interpretation": "high school, grades 9-12 (14-18 years)"},
        "gunning_fog_index": {"value": 24.37, "interpretation": "graduate school (over 22 years)"},
        "linsear_write": {"value": 30.75, "interpretation": "graduate school (over 22 years)"},
        "dale_chall": {"value": 7.138, "interpretation": "grades 9-10"},
        "spache": {"value": 10.02},
        "p_unfamiliar_3000": {"value": 0.04425},
        "p_unfamiliar_769": {"value": 0.1416},
        "forcast": {"value": 9.115},
        "powers_sumner_kearl": {"value": 8.313},
        "eflaw": {"value": 86.5},
        "strain_index": {"value": 22.8},
        "elf": {"value": 19.5},
        "wheeler_smith": {"value": 155.0},
        "lix": {"value": 72.43, "interpretation": "very hard texts, laws and bureaucratic language"},
        "rix": {"value": 9.0, "interpretation": "college and above"},
        "reading_time": {"value": 0.4748},
        "level_words_per_sent": {"value": 56.5, "interpretation": "above the norm of the stage", "stage": "elementary school, grades 1-5 (6-11 years)", "genre": "fiction", "norm": [8.5, 15.0]},
        "level_letters_per_word": {"value": 4.106, "interpretation": "within the norm of the stage", "stage": "elementary school, grades 1-5 (6-11 years)", "genre": "fiction", "norm": [3.82, 4.28]},
        "level_p_smog_complex_words": {"value": 0.04425, "interpretation": "within the norm of the stage", "stage": "elementary school, grades 1-5 (6-11 years)", "genre": "fiction", "norm": [0.021, 0.05]},
        "level_mtld": {"value": 78.28, "interpretation": "within the norm of the stage", "stage": "elementary school, grades 1-5 (6-11 years)", "genre": "fiction", "norm": [55, 86]},
        "level_consensus_grade": {"value": 22.0, "interpretation": "above the norm of the stage", "stage": "elementary school, grades 1-5 (6-11 years)", "genre": "fiction", "norm": [4.0, 7.0]}
      },
      "warnings": [
        "Sentences in the text: 2, fewer than 30. The readability formulas rest on the mean sentence length, SMOG on a sample of 30 sentences: on a short text the values are unstable, the consensus grade included, it is a rough estimate"
      ]
    }
    ```

The words are within the norm of grades 1-5, while the sentences are far longer: the high consensus grade comes from two long sentences, not from hard words.

## Quick start { #quickstart }

Connecting to Claude Code and downloading the frequency dictionary for the `lexical` group and `keyness`:

```bash
claude mcp add ents -- uvx ents-mcp
uvx ents-mcp download
```

Connecting to Claude Desktop, Cursor and other clients and the server settings are on the [Installation](installation.md) page.
