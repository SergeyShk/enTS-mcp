# KWIC concordance

``` {.python .signature}
kwic(keyword, text="", path=null, window=5, by_lemma=false, limit=50)
```

All occurrences of a word or a phrase with the context on the left and on the right - a concordance the agent quotes the text by and sees how a word is used. How occurrences are found is described on the enTS page [KWIC concordance](https://sergeyshk.github.io/enTS/corpus/kwic/).

- Words are compared ignoring case, and a contraction is one word: «do» does not find «don't».
- With `by_lemma` words are compared by the lemmas of enMorph in the context of the sentence: «grind» finds «ground» of «ground old people», but not of «on the ground». A word of the query is taken by any lemma of its usual analyses: «leaves» finds the forms of both leave and leaf. A contraction is found by the lemma of any of its words: «be» finds «it's».
- A phrase does not run across the end of a sentence, and a contraction is one word in it: «don't know» is found as it is written, «do not know» does not find it.
- The texts of a [query link](find_texts.md) are searched one by one: a line names its text, and the context does not run into the next one.

The lines are limited by the `limit` parameter and by the size of the response - about 40,000 characters of lines; if not all occurrences are shown, a warning tells how many there are.

Errors - [those common to the tools](index.md#errors) and a keyword without words.

The verb «grind» in *A Tale of Two Cities*; «grinding» is a noun there, a word of its own:

=== "Call"

    ``` json
    {
      "name": "kwic",
      "arguments": {
        "keyword": "grind",
        "text": "Samples of a people that had undergone a terrible grinding and regrinding in the mill, and certainly not in the fabulous mill which ground old people young, shivered at every corner, passed in and out at every doorway, looked from every window, fluttered in every vestige of a garment that the wind shook. The mill which had worked them down, was the mill that grinds young people old; the children had ancient faces and grave voices; and upon them, and upon the grown faces, and ploughed into every furrow of age and coming up afresh, was the sigh, Hunger.",
        "window": 4,
        "by_lemma": true
      }
    }
    ```

=== "Result"

    ``` json
    {
      "n_matches": 2,
      "matches": [
        {"left": "the fabulous mill which", "keyword": "ground", "right": "old people young, shivered"},
        {"left": "was the mill that", "keyword": "grinds", "right": "young people old; the"}
      ],
      "warnings": []
    }
    ```

## Parameters

| Parameter | Type | Default | Description |
| :-------- | :--- | :------ | :---------- |
| `keyword` | `string` | - | Word or phrase |
| `text` | `string` | `""` | Text |
| `path` | `string` | `null` | Absolute path to a file with the text or a [link](find_texts.md) `ents://datasets/...` instead of `text` |
| `window` | `integer` | `5` | Number of context words on each side, up to 50 |
| `by_lemma` | `boolean` | `false` | Find all forms of the word by its lemma |
| `limit` | `integer` | `50` | Largest number of lines in the response, up to 500 |

## Result

| Field | Type | Description |
| :---- | :--- | :---------- |
| `n_matches` | `integer` | Number of occurrences |
| `matches` | `array[object]` | Lines in the order of the text: the left context `left`, the occurrence `keyword` as written in the text and the right context `right`; a line of a [query link](find_texts.md) with several texts also has the link `path` and the title `title` of its text |
| `warnings` | `array[string]` | The text is not in English, not all occurrences are shown, there are no occurrences of a word form |
