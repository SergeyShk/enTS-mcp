# Word dispersion

``` {.python .signature}
dispersion(text="", path=null, words=null, parts=10, lemmatize=true, top_n=20)
```

Dispersion - how evenly a word is spread over the text: it tells a word that runs through the whole text from a word concentrated in one place, although their frequency does not. The text is split into `parts` parts of about equal size, while the texts of a [query link](find_texts.md) are parts on their own: the measure shows whether a word runs through the texts of the corpus. The definitions and formulas of the measures are on the enTS page [Word dispersion](https://sergeyshk.github.io/enTS/corpus/dispersion/).

A word with a frequency below the number of parts cannot fall into all the parts, and its measures show concentration even with the most even spread: the response warns about such words. A word absent from the text has frequency 0 and `null` measures. With `lemmatize` the words are read as in [`collocations`](collocations.md), and `word` in the response is the lemma.

Errors - [those common to the tools](index.md#errors), a text without words, more parts than words and a word in `words` that is not one word.

In a passage of *Walden* «life» comes in every sentence, while «meanness» only near the end:

=== "Call"

    ``` json
    {
      "name": "dispersion",
      "arguments": {
        "text": "I went to the woods because I wished to live deliberately, to front only the essential facts of life, and see if I could not learn what it had to teach, and not, when I came to die, discover that I had not lived. I did not wish to live what was not life, living is so dear; nor did I wish to practise resignation, unless it was quite necessary. I wanted to live deep and suck out all the marrow of life, to live so sturdily and Spartan-like as to put to rout all that was not life, to cut a broad swath and shave close, to drive life into a corner, and reduce it to its lowest terms, and, if it proved to be mean, why then to get the whole and genuine meanness of it, and publish its meanness to the world; or if it were sublime, to know it by experience, and be able to give a true account of it in my next excursion.",
        "words": ["life", "meanness"],
        "parts": 4
      }
    }
    ```

=== "Result"

    ``` json
    {
      "n_words": 170,
      "n_parts": 4,
      "words": [
        {
          "word": "life",
          "freq": 5,
          "dp": 0.3,
          "dp_norm": 0.3984,
          "juilland_d": 0.6156,
          "carroll_d2": 0.76,
          "rosengren_s": 0.7351,
          "kl_divergence": 0.4748
        },
        {
          "word": "meanness",
          "freq": 2,
          "dp": 0.7529,
          "dp_norm": 1.0,
          "juilland_d": 0.0,
          "carroll_d2": 0.0,
          "rosengren_s": 0.2471,
          "kl_divergence": 2.017
        }
      ],
      "warnings": [
        "The frequency of the words is below the number of parts (4): meanness. Such a word cannot get into every part, and the measures of dispersion show concentration even with the most even spread; for them decrease parts"
      ]
    }
    ```

## Parameters

| Parameter | Type | Default | Description |
| :-------- | :--- | :------ | :---------- |
| `text` | `string` | `""` | Text |
| `path` | `string` | `null` | Absolute path to a file with the text or a [link](find_texts.md) `ents://datasets/...` instead of `text` |
| `words` | `array[string]` | `null` | Words whose dispersion is needed, up to 200; not given - the most frequent words |
| `parts` | `integer` | `10` | Number of parts of the text, from 2 to 100; the texts of a query link are the parts |
| `lemmatize` | `boolean` | `true` | Compare lemmas: the forms of a word count as one word |
| `top_n` | `integer` | `20` | Number of the most frequent words if `words` is not given, up to 200 |

## Result

| Field | Type | Description |
| :---- | :--- | :---------- |
| `n_words` | `integer` | Number of words in the text |
| `n_parts` | `integer` | Number of parts: `parts` or the number of texts of the query link |
| `words` | `array[object]` | Words in the order of the request or by descending frequency: the word `word`, the frequency `freq` and the dispersion measures below |
| `warnings` | `array[string]` | The text is not in English, words are not in the text or their forms have several lemmas there, word frequencies are below the number of parts |

| Measure | Values |
| :------ | :----- |
| `dp` | Gries's deviation of proportions DP, the main measure: 0 - the word is spread in proportion to the part sizes, the largest value about 1 - 1/`n_parts` - all occurrences in one part |
| `dp_norm` | DP divided by its largest possible value: 1 - all occurrences in the smallest part |
| `juilland_d` | Juilland's D: 1 - even, 0 - in one part |
| `carroll_d2` | Carroll's D2 by the entropy of the distribution: 1 - even, 0 - in one part |
| `rosengren_s` | Rosengren's S: 1 - proportional, about 1/`n_parts` - in one part |
| `kl_divergence` | Kullback-Leibler divergence in bits: 0 - proportional, grows with concentration |
