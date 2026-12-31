# Keywords

``` {.python .signature}
keyness(text="", path=null, reference=null, reference_path=null, measure="log_likelihood", positive=true, min_freq=2, n=1, lemmatize=true, top_n=20)
```

Keywords - words that are significantly more (or, with `positive=false`, less) frequent in the text than in a reference. The definitions and formulas of the measures are on the enTS page [Keywords](https://sergeyshk.github.io/enTS/corpus/keyness/).

**Against the language.** The default reference is the frequency dictionary of Google Books Ngram (American books of 1980-2019), [downloaded](../installation.md#data) by `ents-mcp download`: the response shows how the vocabulary of the text differs from the language of today. The words are compared by lemmas. Numbers in figures, initials and single words with a digit or a hyphen («e-mail») are left out, and a word outside the dictionary gets its smallest frequency, so names, terms and typos become keywords. The dictionary describes books of every kind, so the words of narration («she», «say») stand out in stories.

**Against another text** - `reference` or `reference_path`. With `n` from 2 phrases of `n` adjacent words are compared, only with a reference text; a phrase does not run across the end of a sentence or the border of the texts of a [query link](find_texts.md). With `lemmatize` these are phrases of lemmas («make a decision» for «made a decision»): [`kwic`](kwic.md) finds them with `by_lemma=true`, a contraction as the text writes it («don't know» for «do not know»). If the reference lacks a word, Log Ratio is an estimate with the 0.5 correction and can be below zero although the word is more frequent in the text.

The p-value is not corrected for the number of words tested: p < 0.0001 (`g2` from 15.13) is more reliable.

Errors - [those common to the tools](index.md#errors) and:

- no reference is given, and the frequency dictionary is not downloaded or is damaged;
- no reference is given, and the text has no words that are compared with the dictionary;
- the text or the reference has no words;
- `n` is above 1 with no reference: the frequency dictionary stores words, not phrases;
- the text or the reference has fewer than `n` words.

The paragraph about hunger in *A Tale of Two Cities* against the one about the spilled wine:

=== "Call"

    ``` json
    {
      "name": "keyness",
      "arguments": {
        "text": "Hunger was pushed out of the tall houses, in the wretched clothing that hung upon poles and lines; Hunger was patched into them with straw and rag and wood and paper; Hunger was repeated in every fragment of the small modicum of firewood that the man sawed off; Hunger stared down from the smokeless chimneys, and started up from the filthy street that had no offal, among its refuse, of anything to eat. Hunger was the inscription on the baker’s shelves, written in every small loaf of his scanty stock of bad bread; at the sausage-shop, in every dead-dog preparation that was offered for sale. Hunger rattled its dry bones among the roasting chestnuts in the turned cylinder; Hunger was shred into atomics in every farthing porringer of husky chips of potato, fried with some reluctant drops of oil.",
        "reference": "The wine was red wine, and had stained the ground of the narrow street in the suburb of Saint Antoine, in Paris, where it was spilled. It had stained many hands, too, and many faces, and many naked feet, and many wooden shoes. The hands of the man who sawed the wood, left red marks on the billets; and the forehead of the woman who nursed her baby, was stained with the stain of the old rag she wound about her head again. Those who had been greedy with the staves of the cask, had acquired a tigerish smear about the mouth; and one tall joker so besmirched, his head more out of a long squalid bag of a nightcap than in it, scrawled upon a wall with his finger dipped in muddy wine-lees—blood.",
        "top_n": 3
      }
    }
    ```

=== "Result"

    ``` json
    {
      "n_words": 141,
      "reference": "Reference text, 136 words",
      "measure": "log_likelihood: log-likelihood G² (Rayson and Garside 2000): the significance of the difference, negative - the word is more frequent in the reference; critical values: 3.84 - p < 0.05, 6.63 - p < 0.01, 10.83 - p < 0.001, 15.13 - p < 0.0001",
      "keywords": [
        {
          "word": "hunger",
          "freq_target": 7,
          "freq_reference": 0.0,
          "ipm_target": 49650.0,
          "ipm_reference": 0.0,
          "g2": 9.454,
          "p_value": 0.002107,
          "log_ratio": 3.755,
          "score": 9.454
        },
        {
          "word": "every",
          "freq_target": 4,
          "freq_reference": 0.0,
          "ipm_target": 28370.0,
          "ipm_reference": 0.0,
          "g2": 5.402,
          "p_value": 0.02011,
          "log_ratio": 2.948,
          "score": 5.402
        },
        {
          "word": "among",
          "freq_target": 2,
          "freq_reference": 0.0,
          "ipm_target": 14180.0,
          "ipm_reference": 0.0,
          "g2": 2.701,
          "p_value": 0.1003,
          "log_ratio": 1.948,
          "score": 2.701
        }
      ],
      "warnings": [
        "Keywords with p_value of 0.05 or more: among - their difference from the reference can be chance; a longer text gives more reliable keywords"
      ]
    }
    ```

## Parameters

| Parameter | Type | Default | Description |
| :-------- | :--- | :------ | :---------- |
| `text` | `string` | `""` | Text |
| `path` | `string` | `null` | Absolute path to a file with the text or a [link](find_texts.md) `ents://datasets/...` instead of `text` |
| `reference` | `string` | `null` | Reference text; not given - the frequency dictionary |
| `reference_path` | `string` | `null` | Absolute path to a file with the reference text or a link `ents://datasets/...` instead of `reference`; a query link makes all its texts one reference |
| `measure` | `string` | `"log_likelihood"` | Sorting measure: `log_likelihood`, `log_ratio`, `chi2`, `diff`, `bic`, `ell`, `odds_ratio`; `log_likelihood` - significance of the difference, `log_ratio` - how many times more frequent the word is |
| `positive` | `boolean` | `true` | Words more frequent in the text; `false` - more frequent in the reference |
| `min_freq` | `integer` | `2` | Smallest frequency of a word where it is more frequent |
| `n` | `integer` | `1` | Length of n-grams: 1 - words, 2-3 - phrases of adjacent words within a sentence; above 1 - only with a reference text |
| `lemmatize` | `boolean` | `true` | Compare lemmas; against the dictionary lemmas are always compared |
| `top_n` | `integer` | `20` | Number of words in the response, up to 200 |

## Result

| Field | Type | Description |
| :---- | :--- | :---------- |
| `n_words` | `integer` | Number of words of the text compared with the reference |
| `reference` | `string` | The reference |
| `measure` | `string` | The sorting measure and how to read its values |
| `keywords` | `array[object]` | Words by descending measure with the fields below |
| `warnings` | `array[string]` | The text or the reference is not in English, there are no keywords, keywords with `p_value` of 0.05 or more: their difference from the reference can be chance |

| Word field | Description |
| :--------- | :---------- |
| `word` | Word or lemma, with `n` above 1 a phrase of `n` words separated by spaces |
| `freq_target`, `freq_reference` | Frequency in the text and in the reference |
| `ipm_target`, `ipm_reference` | The same per million words |
| `g2` | Log-likelihood G²: significance of the difference, with a minus sign - the word is more frequent in the reference |
| `p_value` | p-value of G² |
| `log_ratio` | Log Ratio: binary logarithm of the frequency ratio, the effect size; 1 - the word is twice as frequent in the text |
| `score` | Value of the sorting measure |
