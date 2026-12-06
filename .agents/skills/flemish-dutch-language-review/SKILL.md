---
name: flemish-dutch-language-review
description: Write and check child-facing Flemish Dutch in AppForKids. Use on every Kleine Stapjes worksheet game draft and parent correction before preview, and when adding or editing Kleine Stapjes's own buttons and messages.
---

Language accuracy matters as much as answer correctness: an error in a prompt, choice or hint teaches the child the wrong thing. Apply every rule below to every string in scope, then report each finding as **fixed** or **uncertain, for the parent**.

## 1. List the strings

- **Game draft:** every displayed string in the JSON: `title`, `objective`, `instructions`, `workedExample`, `completionMessage`, each `prompt`, `visualRows` entry and choice, or each `left` and `right` tile, and every `correctFeedback` and `retryFeedback`. The answer key's copies must match the JSON exactly.
- **App strings:** `app/src/kleineStapjes/res/values/strings.xml` and the preview name in `app/src/kleineStapjesDebug/res/values/strings.xml`. Classification labels in `app/src/kleineStapjes/assets/classification-v*.json` are reviewed vocabulary: flag errors there instead of renaming them.

Done when each string has its field path (or file and line) next to it.

## 2. Set the level

Read the game's `year` and apply the [Flemish level guidance](../../../docs/flemish-level-guidance.md): its reading load for that Leerjaar, the vocabulary children bring from kleuter, and the subject words of the worksheet or the school's materials. App strings on child screens use the Leerjaar 1 reading load; text behind the parent check is written for adults.

## 3. Check

### Spelling and grammar

- Spelling by the Groene Boekje (Woordenlijst Nederlandse Taal): diaeresis and accents (_één_, _ruïne_), plurals (_auto’s_, _kinderen_), _d/t_ endings (_hij vindt_, _je wordt_, _gebeurd_ versus _gebeurt_).
- Word order: verb second in main clauses, verb last in subclauses; inversion after a fronted element (_Tel dan verder_).
- Imperatives in the singular stem (_Tel_, _Tik_, _Kies_, _Kijk_); _je_ forms agree (_je hebt_, _heb je_).
- Articles and gender: _de_/_het_, and the adjective _-e_ ending that follows (_het goede getal_, _een goed getal_).

### Typography

Dutch puts no space before `; : ! ?`, writes the apostrophe as ’ (U+2019) and quotes with “ ” or ‘ ’. Run the checker on a draft and get exit status 0 before preview:

```sh
python3 scripts/check_typography.py --language nl "$draft_path"
```

A lone `?` standing for a blank in `visualRows` (`4 + ? = 9`) is not punctuation and passes. For app strings, read each literal for the same rules.

### Flemish Dutch

Write Flemish standard Dutch (_verzorgd Vlaams_), not the Netherlands' school words: _leerjaar_, _juf_, _speeltijd_, _wiskunde_ as the subject, _gedaan_ for finished (_Spel gedaan!_). Leave out tussentaal (_ge_, _gij_, _ne_, _da_) and dialect. A Netherlands-only form in text you wrote becomes the Flemish form (**fixed**); one taken from the worksheet stays and is reported **uncertain, for the parent** with the Flemish form proposed.

### Address and tone

- _je_ in every child-facing string; rewrite _u_ and infinitive instructions (_Tellen._) to _je_ forms and imperatives (**fixed**).
- Check every `retryFeedback`, `correctFeedback` and `completionMessage` against the [feedback wording rules](../../../docs/feedback-wording.md): a retry hint names a strategy without the answer, praise names what the child did (_Je hebt verder geteld._), never the child's ability.

### Answers

- **Tap-to-choose:** exactly one choice is correct for the prompt; work every item out and confirm each distractor is wrong.
- **Matching:** the pairing is one-to-one; test every left tile against every right tile.
- A retry hint points only to the answer's strategy: check it against every distractor.
- The answer key's solution for each item matches the JSON `answer` or pair.

## 4. Fix or flag

- **Fixed:** clear errors in text you wrote, typography everywhere, _je_ address and Netherlands-only forms you wrote. Correct the draft, then rerun the checker.
- **Uncertain, for the parent:** judgement calls (word choice, level fit, a defensible distractor, regional usage the guidance marks unsourced) and any change to the worksheet's own wording. Keep the current wording and give the proposed correction.

Every change appears in the report; none is made silently.

## 5. Report

For a draft, add this section to the private source review of the revision; the private draft command copies it into the answer key:

```markdown
## Language review

Revision 1 · Leerjaar 1 (Flemish level guidance) · checker: exit 0

| Field                      | Text reviewed | Finding                 | Status                    | Correction or proposal |
| -------------------------- | ------------- | ----------------------- | ------------------------- | ---------------------- |
| questions[2].retryFeedback | …             | “tel na” is Netherlands | fixed                     | “tel verder”           |
| questions[5].prompt        | …             | 9 words for early L1    | uncertain, for the parent | shorten to 5 words     |
```

Write **No findings** under the summary line only after every rule has been applied to every string. Repeat the review after each correction and replace the section for the new revision. For app strings, put the same table in the pull request body.
