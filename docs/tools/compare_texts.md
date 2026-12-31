# Corpus comparison

``` {.python .signature}
compare_texts(a=[], b=[], a_paths=[], b_paths=[], window=null, whole_texts=false, top_n=15)
```

Comparison of two corpora by style features - for authorship attribution, comparing genres and translations, human and model texts. The texts are cut into windows of `window` words, 209 features of enTS are computed for every window, and the distributions of every feature in the corpora A and B are compared. With `whole_texts` whole texts are compared, without windows. Syntactic parsing takes most of the time: two corpora of 250 thousand characters each are compared in about 9 seconds, of 500 thousand each in about 16. The features and comparison statistics are on the enTS page [Corpus comparison](https://sergeyshk.github.io/enTS/corpus/compare/).

A text is cut in a row into windows of exactly `window` words; a remainder shorter than a window and a text shorter than a window are left out of the comparison. The response warns about such texts and about a loss of more than 10% of the words of a corpus, and a smaller window loses less text. When whole texts are compared, the response warns if the mean text length differs noticeably between the corpora: features that depend on the text length differ because of it as well.

Several texts per corpus are more reliable: the windows of one text are not independent, and with few texts `p_holm` is understated.

Compare two texts of about the same length, from 1000 words: the default window gives each of them at least 10 windows. With fewer than 8 in both nothing is significant, and the more windows there are, the more often even passages of one text differ. With a much longer text the response advises to take a passage of it.

Errors - [those common to the tools](index.md#errors) and:

- a corpus is empty or its texts have no words;
- a corpus has fewer than two windows;
- a corpus is longer than the `ENTS_MCP_MAX_TEXT_LENGTH` limit: the limit applies to the sum of the lengths of its texts.

The opening and the portrait of a hero in *Pride and Prejudice* (A) and in *A Christmas Carol* (B):

=== "Call"

    ``` json
    {
      "name": "compare_texts",
      "arguments": {
        "a": [
          "It is a truth universally acknowledged, that a single man in possession of a good fortune, must be in want of a wife. However little known the feelings or views of such a man may be on his first entering a neighbourhood, this truth is so well fixed in the minds of the surrounding families, that he is considered as the rightful property of some one or other of their daughters.",
          "Mr. Bennet was so odd a mixture of quick parts, sarcastic humour, reserve, and caprice, that the experience of three and twenty years had been insufficient to make his wife understand his character. Her mind was less difficult to develop. She was a woman of mean understanding, little information, and uncertain temper."
        ],
        "b": [
          "Marley was dead, to begin with. There is no doubt whatever about that. The register of his burial was signed by the clergyman, the clerk, the undertaker, and the chief mourner. Scrooge signed it. And Scrooge’s name was good upon ’Change for anything he chose to put his hand to. Old Marley was as dead as a doornail.",
          "Oh! but he was a tight-fisted hand at the grindstone, Scrooge! a squeezing, wrenching, grasping, scraping, clutching, covetous old sinner! Hard and sharp as flint, from which no steel had ever struck out generous fire; secret, and self-contained, and solitary as an oyster."
        ],
        "whole_texts": true,
        "top_n": 3
      }
    }
    ```

=== "Result"

    ``` json
    {
      "window": null,
      "n_windows": {"a": 2, "b": 2},
      "n_texts": {"a": 2, "b": 2},
      "features": [
        {
          "feature": "morph_pos_NUM",
          "mean_a": 0.02627,
          "mean_b": 0.0,
          "median_diff": 0.02627,
          "ci_low": 0.01408,
          "ci_high": 0.03846,
          "cliff_delta": 1.0,
          "p_holm": 1.0
        },
        {
          "feature": "morph_pos_SCONJ",
          "mean_a": 0.0237,
          "mean_b": 0.0,
          "median_diff": 0.0237,
          "ci_low": 0.01923,
          "ci_high": 0.02817,
          "cliff_delta": 1.0,
          "p_holm": 1.0
        },
        {
          "feature": "morph_number_Plur",
          "mean_a": 0.1929,
          "mean_b": 0.0,
          "median_diff": 0.1929,
          "ci_low": 0.125,
          "ci_high": 0.2609,
          "cliff_delta": 1.0,
          "p_holm": 1.0
        }
      ],
      "warnings": [
        "No difference is significant after Holm's correction (p_holm < 0.05): windows in A: 2, in B: 2. So little text does not show that the corpora are alike: it needs more texts, and Cliff's delta is a rough estimate",
        "Beyond top_n there are 48 more features with the same absolute Cliff's delta 1.0: with equal delta the features are ordered by the relative difference of the medians; top_n gives more features"
      ]
    }
    ```

## Parameters

| Parameter | Type | Default | Description |
| :-------- | :--- | :------ | :---------- |
| `a` | `array[string]` | `[]` | Texts of the first corpus, up to 1000 |
| `b` | `array[string]` | `[]` | Texts of the second corpus, up to 1000 |
| `a_paths` | `array[string]` | `[]` | Absolute paths to files with texts of the first corpus or [links](find_texts.md) `ents://datasets/...`, up to 1000, together with `a` or instead of it; a query link gives all its texts as separate texts of the corpus |
| `b_paths` | `array[string]` | `[]` | Absolute paths to files with texts of the second corpus or links `ents://datasets/...`, up to 1000, together with `b` or instead of it |
| `window` | `integer` | `null` | Window size in words, from 100 to 10,000; not given - at most 1000 and such that each corpus has at least 10 windows and the shortest text splits into at least two, but at least 100 |
| `whole_texts` | `boolean` | `false` | Compare whole texts, without windows; at least two texts per corpus are needed |
| `top_n` | `integer` | `15` | Number of features with the largest difference, up to 200 |

## Features

| Prefix | Features |
| :----- | :------- |
| `basic_` | Shares of long, complex, simple, mono- and polysyllabic words, of letters, spaces and marks, letters and syllables per word |
| `readability_` | Readability formulas, the shares of unfamiliar words and the consensus grade |
| `diversity_` | Lexical diversity measures |
| `morph_` | Shares of parts of speech and of the features of one value among all words (`morph_pos_NOUN`, `morph_polarity_Neg`) and of the values of the other features among the words that carry them (`morph_tense_Past`); shares of modal verbs, passive participles, forms of be, contracted forms (`morph_p_contracted`) and adverbs in -ly |
| `sents_` | Mean sentence length in words, its standard deviation, coefficient of variation and autocorrelation of adjacent lengths |
| `punct_` | Marks by type per 1000 words |
| `cohesion_` | Cohesion statistics: overlaps between sentences, pronouns, givenness, repetition of tense and aspect, connectors per 1000 words |
| `syntax_` | Statistics of the [`syntax`](analyze_text.md#syntax) group: dependency length, tree shape, clauses and the L2SCA indices, chains, noun strings, participial and gerund clauses, the passive, phrasal verbs, word order, the similarity of adjacent sentences |

## Result

| Field | Type | Description |
| :---- | :--- | :---------- |
| `window` | `integer` | Window size; `null` - whole texts |
| `n_windows` | `object` | Number of windows in A and B |
| `n_texts` | `object` | Number of texts in A and B |
| `features` | `array[object]` | Features by descending absolute Cliff's delta, the significant (`p_holm` < 0.05) first, with equal deltas by the relative difference of medians, with the fields below |
| `warnings` | `array[string]` | A corpus is not in English, the texts of the corpora differ in length, texts or their remainders are left out of the comparison, a corpus has one text, one text is much longer than the other, no difference is significant, a corpus has too few windows, features with the same Cliff's delta as the last one shown are beyond `top_n` |

| Feature field | Description |
| :------------ | :---------- |
| `feature` | Name of the feature |
| `mean_a`, `mean_b` | Means over the windows of A and B |
| `median_diff` | Difference of medians A - B |
| `ci_low`, `ci_high` | 95% bootstrap interval of the difference of medians; the bootstrap resamples whole texts, and with one text in a corpus the interval is `null` |
| `cliff_delta` | Cliff's delta from -1 to 1: the share of window pairs where A is greater minus the share where it is smaller; in absolute value from 0.147 - small, from 0.33 - medium, from 0.474 - large effect |
| `p_holm` | p-value of the Mann-Whitney U test with the Holm correction for the number of features |
