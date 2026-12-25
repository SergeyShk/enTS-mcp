# Text charts

``` {.python .signature}
visualize(chart, text="", path=null, words=[], width=800, height=500)
```

A chart of a text by the enTS visualizers: the response is a PNG image and a short summary in numbers. The agent shows the image to the user and draws conclusions from the summary. The visualizers are described in the enTS section «Visualizers», starting with the page [Zipf's law](https://sergeyshk.github.io/enTS/visualizers/zipf/).

| `chart` | What the chart shows | Summary |
| :------ | :------------------- | :------ |
| `zipf` | Zipf's law: word frequencies by rank on a logarithmic scale with a Zipf-Mandelbrot fit | The slope `zipf_alpha` and the most frequent words |
| `heaps` | Heaps' law: the growth of the number of unique words with the length of the text | The exponent `heaps_beta` |
| `spectrum` | Frequency spectrum: how many unique words occur 1, 2, 3 and more times | The share of hapaxes `hapax_ratio` |
| `sentence_lengths` | Sentence lengths in order with a moving average and the distribution | The number of sentences, the mean and median length, its standard deviation, the smallest and largest length; the moving average window is 2% of the sentences, at least 10, and a shorter text has no line |
| `dispersion` | The places of the `words` in the text: every occurrence is a stroke | The frequency and Gries's DP of every word (see [`dispersion`](dispersion.md)) |
| `fingerprinting` | Literary fingerprinting: the TTR of sliding segments as color, the places where the vocabulary is poorer or richer | MATTR |
| `rhythm` | The rhythm of a verse: lines as rows of syllables, stressed ones highlighted | The number of lines, the meter and its feet; the number of lines longer than 25 syllables: where they are the minority, the picture is cut at the longest of the others; for prose and a text without a meter - a warning that the picture shows the stresses without a meter |

The numbers of the summary are the same as in the [`diversity`](analyze_text.md#diversity) and [`verse`](analyze_text.md#verse) groups of `analyze_text`, with the same descriptions and the warning about a too short text; `dispersion` adds the warnings of the `dispersion` tool. The `words` for `dispersion` are compared as lemmas. No chart needs downloaded data.

Errors - [those common to the tools](index.md#errors), a text without words, and for `dispersion` no `words`, a word in `words` that is not one word and a text shorter than 10 words.

![Sentence lengths in the first chapter of Pride and Prejudice](../img/visualize-sentence-lengths.png)

The first chapter of *Pride and Prejudice*, the summary of the chart: «Sentences: 60; words per sentence - mean 14.22, median 11, standard deviation 13.58, smallest 1, largest 79; the line is the moving average over 10 sentences».

## Parameters

| Parameter | Type | Default | Description |
| :-------- | :--- | :------ | :---------- |
| `chart` | `string` | - | Chart: `zipf`, `heaps`, `spectrum`, `sentence_lengths`, `dispersion`, `fingerprinting`, `rhythm` |
| `text` | `string` | `""` | Text |
| `path` | `string` | `null` | Absolute path to a file with the text or a [link](find_texts.md) `ents://datasets/...` instead of `text` |
| `words` | `array[string]` | `[]` | Words for `dispersion`, up to 10 |
| `width` | `integer` | `800` | Image width in pixels, from 400 to 1200 |
| `height` | `integer` | `500` | Image height in pixels, from 300 to 900 |

## Result

A PNG image of the given size and the text of the summary. The last lines of the summary are warnings: a short text, a word absent from the text, a text not in English.
