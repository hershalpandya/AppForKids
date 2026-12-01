---
name: french-language-review
description: Write and check child-facing French in AppForKids. Use on every worksheet game draft and parent correction before preview, and when adding or editing the app's own buttons and messages.
---

Language accuracy matters as much as answer correctness: an error in a prompt, choice or hint teaches the child the wrong thing. Apply every rule below to every string in scope, then report each finding as **fixed** or **uncertain, for the parent**.

## 1. List the strings

- **Game draft:** every displayed string in the JSON: `title`, `objective`, `instructions`, `workedExample`, `completionMessage`, each `prompt`, `visualRows` entry and choice, or each `left` and `right` tile, and every `correctFeedback` and `retryFeedback`. Review the answer key's copies too: they must match the JSON exactly.
- **App strings:** every user-visible literal in `app/src/main/java/be/hershalpandya/appforkids/*.java` and `app/src/main/res/values/*.xml`: headings, buttons, dialog titles and messages, input hints, filter labels, content descriptions and built-in default messages. Exception messages that never reach the screen are out of scope. Classification labels in `app/src/main/assets/classification-v1.json` are reviewed vocabulary: flag errors there instead of renaming them.

Done when each string has its field path (or file and line) next to it.

## 2. Set the level

Read the game's `year` and look up its French level or levels in the [level guidance](../../../docs/french-level-guidance.md). Apply that level's vocabulary, sentence length and instruction phrasing, staying with the worksheet's own wording and the FWB curriculum terms. When the year spans two levels, apply both levels' guidance and use the lower level's reading load for instructions, feedback and hints.

App strings on child screens use the reading load of the youngest year the app ships (P1). Text behind the parent check (dialogs reached through **Vérification pour les parents**) is written for adults, still in correct French.

## 3. Check

### Spelling and grammar

- Spelling and accents, including accents on capitals (**À**, **É**), the cedilla and **œ**.
- The FWB teaches the 1990 rectified spelling (_diner_, _boite_, _connaitre_, _s’il te plait_): use it in text you write. A traditional spelling taken from the worksheet stays and is reported **uncertain, for the parent**. When checking a child’s answer, both spellings are correct.
- Agreement in gender and number: determiners, adjectives, past participles with _être_ and with _avoir_ (preceding direct object), and the verb with its subject.
- Conjugation: the right person and a tense the level has met; imperatives in the « tu » form (_Touche_, _Compte_, _Choisis_, _Relis_).
- Elision: _l’_, _d’_, _qu’_, _j’_, _s’il_; none before an aspirated _h_ (_le hibou_, _la haie_). Complete negation (_ne… pas_).

### Typography

The convention is a narrow no-break space (U+202F) before `; ! ?`, a no-break space (U+00A0) before `:` and inside « guillemets », the typographic apostrophe ’ (U+2019) and « » instead of straight or curly quotes. These spaces are invisible, so write them as escapes and let the checker verify them.

| Where                     | Before `; ! ?` | Before `:` and inside « » | Apostrophe                                    |
| ------------------------- | -------------- | ------------------------- | --------------------------------------------- |
| Game JSON                 | `\u202f`       | `\u00a0`                  | `’`                                           |
| Java string literal       | `\u202F`       | `\u00A0`                  | `’`                                           |
| Android string resource   | `\u202F`       | `\u00A0`                  | `’` (a straight `'` would also need escaping) |
| Python installed-app test | `\u202f`       | `\u00a0`                  | `’`                                           |

A colon between digits (`10:30`) takes no space. For a draft, run the checker and get exit status 0 before preview:

```sh
python3 scripts/check_french_typography.py "$draft_path"
```

It shows U+202F as `⍽` and U+00A0 as `␣`. A finding on a symbol in `visualRows` (for example `? + 2 = 5`) is a judgement: keep the symbol and say so in the report. For app strings, read each literal for the same rules.

### Belgian French

Write Belgian French. Search every string for each row of the level guidance's **France-only forms to look for** table, and for any number from 70 to 99 written in words. Check the meaning in context: _règle_ is France-only only as the ruler (_la règle d’accord_ is correct), and _dîner_ only when it means the evening meal (Belgian _dîner_ is lunch). A France-only form in text you wrote becomes the Belgian form (**fixed**). A France-only form taken from the worksheet stays as written and is reported **uncertain, for the parent** with the Belgian form proposed.

### Address and tone

- « tu » in every child-facing string. Rewrite « vous » and infinitive instructions to « tu » and report them **fixed**: this is the maintainer's decision, even where the worksheet differs.
- Check every `retryFeedback`, `correctFeedback` and `completionMessage` against the [feedback wording rules](../../../docs/feedback-wording.md). A message that breaks a rule in text you wrote is **fixed**; one taken from the worksheet or already approved by the parent is **uncertain, for the parent**, with the rewording proposed.

### Answers in language exercises

For synonyms, plurals, homophones, genders and similar exercises:

- **Tap-to-choose:** exactly one choice is correct for the prompt; read every distractor and confirm it is wrong in this context, not merely less likely.
- **Matching:** the pairing is one-to-one: test every left tile against every right tile, and confirm that no other pairing is also defensible (a second sense of a word, a near-synonym).
- The context sentence in prompts and hints selects the intended sense. A distractor that is also defensible and cannot be replaced without changing the exercise is **uncertain, for the parent**.
- A retry hint's cue (an ending, a letter) points only to the answer: check it against every distractor.
- Conjugation: a time word does not rule out the présent (_Demain, je vois…_ is correct). See [conjugation games](../../../docs/conjugation-games.md#lessons-learnt).
- The answer key's solution for each item matches the JSON `answer` or pair.

## 4. Fix or flag

- **Fixed:** clear errors in text you wrote, typography everywhere, « tu » address and France-only forms you wrote. Correct the draft, then rerun the checker.
- **Uncertain, for the parent:** judgement calls (word choice, level fit, a defensible distractor) and any change that would make the draft differ from the worksheet's wording, including errors on the worksheet itself. Keep the current wording and give the proposed correction.

Every change appears in the report; none is made silently.

## 5. Report

For a draft, add this section to both the private source review and the answer key of the revision:

```markdown
## Language review

Revision 2 · P3 → CE2 (level guidance) · checker: exit 0

| Field                  | Text reviewed | Finding                             | Status                    | Correction or proposal           |
| ---------------------- | ------------- | ----------------------------------- | ------------------------- | -------------------------------- |
| pairs[1].retryFeedback | …             | missing accent: « debuter »         | fixed                     | « débuter »                      |
| pairs[2].right         | …             | « joli » also pairs with « mignon » | uncertain, for the parent | replace « mignon » with « fort » |
```

Write **No findings** under the summary line only after every rule has been applied to every string. Repeat the review after each correction and replace the section for the new revision.

For app strings, put the same table in the pull request body. Fix the clear errors in the code, then search `scripts/*.py` for each changed literal: the installed-app tests match on-screen text exactly and must use the new text, with the escapes above.
