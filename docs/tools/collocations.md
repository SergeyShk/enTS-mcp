# Collocations

``` {.python .signature}
collocations(text="", path=null, window=5, measure="logdice", min_freq=2, node=null, side=null, lemmatize=true, top_n=20)
```

Collocations - pairs of words that occur together more often than by chance: set phrases, terms, the company of a word (`node`). A pair is ordered: the right word stands at most `window` words after the left one. With `lemmatize` lemmas of enMorph in the context of the sentence are compared: «state of mind» and «states of mind» are one pair, a contraction is the lemmas of its words, a possessive is its noun, and `node` goes by the lemma its form has most often in the text. The definitions and formulas of the measures are on the enTS page [Collocations](https://sergeyshk.github.io/enTS/corpus/collocations/).

The pair frequency `freq_pair` is the number of position pairs where the right word stands within the window after the left one. A word repeated within the window gives several pairs, so `freq_pair` can exceed the frequency of a word, and such a pair is a repetition rather than a set phrase. The texts of a [query link](find_texts.md) are read separately: a pair is not made of the words of two texts.

Errors - [those common to the tools](index.md#errors), a text without words, a `node` that is not one word and `side` without `node`.

The company of «door» in the first and the third stanzas of Poe's *The Raven*:

=== "Call"

    ``` json
    {
      "name": "collocations",
      "arguments": {
        "text": "Once upon a midnight dreary, while I pondered, weak and weary,\nOver many a quaint and curious volume of forgotten lore—\nWhile I nodded, nearly napping, suddenly there came a tapping,\nAs of some one gently rapping—rapping at my chamber door.\n“’Tis some visitor,” I muttered, “tapping at my chamber door—\nOnly this and nothing more.”\n\nAnd the silken sad uncertain rustling of each purple curtain\nThrilled me—filled me with fantastic terrors never felt before;\nSo that now, to still the beating of my heart, I stood repeating\n“’Tis some visitor entreating entrance at my chamber door—\nSome late visitor entreating entrance at my chamber door;—\nThis it is, and nothing more.”",
        "node": "door",
        "side": "left",
        "top_n": 5
      }
    }
    ```

=== "Result"

    ``` json
    {
      "n_words": 114,
      "measure": "logdice: logDice (Rychlý 2008): the higher, the stronger the pair, independent of the size of the text; a pair that always stands side by side gets 11.7, the maximum 14 goes to a pair found at every distance in the window, below zero is a weak link",
      "collocations": [
        {"left": "at", "right": "door", "freq_left": 4, "freq_right": 4, "freq_pair": 4, "score": 11.68},
        {"left": "chamber", "right": "door", "freq_left": 4, "freq_right": 4, "freq_pair": 4, "score": 11.68},
        {"left": "my", "right": "door", "freq_left": 5, "freq_right": 4, "freq_pair": 4, "score": 11.51},
        {"left": "entrance", "right": "door", "freq_left": 2, "freq_right": 4, "freq_pair": 2, "score": 11.09},
        {"left": "entreat", "right": "door", "freq_left": 2, "freq_right": 4, "freq_pair": 2, "score": 11.09}
      ],
      "warnings": []
    }
    ```

## Parameters

| Parameter | Type | Default | Description |
| :-------- | :--- | :------ | :---------- |
| `text` | `string` | `""` | Text |
| `path` | `string` | `null` | Absolute path to a file with the text or a [link](find_texts.md) `ents://datasets/...` instead of `text` |
| `window` | `integer` | `5` | Largest distance between the words of a pair, from 1 to 10; 1 - adjacent words |
| `measure` | `string` | `"logdice"` | Association measure: `logdice`, `mi`, `mi3`, `t_score`, `dice`, `log_likelihood`, `npmi`, `min_sensitivity`; `logdice` does not depend on the text size, `mi` overrates rare pairs, `mi3` and `t_score` favor frequent ones |
| `min_freq` | `integer` | `2` | Smallest pair frequency `freq_pair` |
| `node` | `string` | `null` | Word whose company is needed; not given - all pairs |
| `side` | `string` | `null` | Side of the company of `node`: `left` - words before it, `right` - after it; not given - both sides |
| `lemmatize` | `boolean` | `true` | Compare lemmas |
| `top_n` | `integer` | `20` | Number of pairs in the response, up to 200 |

## Result

| Field | Type | Description |
| :---- | :--- | :---------- |
| `n_words` | `integer` | Number of words in the text |
| `measure` | `string` | The measure and how to read its values |
| `collocations` | `array[object]` | Pairs by descending measure: the left word `left`, the right one `right`, their frequencies `freq_left` and `freq_right`, the pair frequency `freq_pair` and the value of the measure `score` |
| `warnings` | `array[string]` | The text is not in English, the `node` word is not in the text or its form has several lemmas there, there are no pairs with such a frequency, pairs that may occur together by chance (`log_likelihood`) |
