# Game classification contract

Game schema 2 uses vocabulary version 1 or 2 and a nonempty `classification` array. Each entry has a unique `subject` and a nonempty list of unique `topics` belonging to that subject. Several subjects and topics are supported, for example:

```json
"vocabularyVersion": 1,
"classification": [
  {"subject": "mathematics", "topics": ["counting"]},
  {"subject": "french", "topics": ["synonyms"]}
]
```

`app/src/petitsPas/assets/classification-v1.json` is the shared offline vocabulary and compatibility mapping used by authoring, preview and release. The family approved the two starter labels. Version 1 is immutable: the validator checks its digest and the mapping applies only to the exact original starter revisions. Other v1 definitions remain playable and display « À classer »; their approved snapshots and receipts are not rewritten. A same-ID preview draft uses its own revision and classification.

`app/src/petitsPas/assets/classification-v2.json` adds the parent-approved topic « Fractions » (`fractions`) under « Mathématiques » (`mathematics`) for the P3 fractions worksheet draft. Its digest is checked as well. The original starter revisions continue to resolve through version 1.

A parent reviewing a game or the maintainer may approve a new French subject or topic name. Check its curriculum fit against the worksheet and the relevant Fédération Wallonie-Bruxelles reference, record who approved it, and add it in a new vocabulary version, retaining version 1 unchanged. Extend runtime and release validation together to support that version before authoring a game with it. Never reuse an ID with a different meaning. To change classification of an existing game, create and review a new game revision; never mutate its approval. Updating the legacy mapping requires an explicitly reviewed compatibility migration, a new mapping version and a way to preserve prior releases' mappings, not an edit to version 1.

`app/src/petitsPas/assets/classification-v3.json` adds « Éveil scientifique » (`science`) with « Le système solaire » (`solar-system`), and « Syllabes » (`syllables`) under « Français », for the P1 solar-system games ([#96](https://github.com/hershalpandya/AppForKids/issues/96)). « Éveil scientifique » follows the Fédération Wallonie-Bruxelles name for the subject. The parent delegated this approval to the agent on 30 November 2026.

`app/src/petitsPas/assets/classification-v4.json` adds « Conjugaison » (`conjugation`) under « Français », for the P3 conjugation game drafted from the family's conjugation tables. The Fédération Wallonie-Bruxelles référentiel lists conjugation for P3 (present, futur simple, futur proche, passé composé). The parent approved the topic name on 1 December 2026.

`app/src/petitsPas/assets/classification-v5.json` adds « Sens propre et sens figuré » (`figurative-meaning`) under « Français », the title of the P3 workbook page the draft comes from. The parent approved the topic name on 7 December 2026.

`app/src/petitsPas/assets/classification-v6.json` adds « Multiplication » (`multiplication`) under « Mathématiques », for the P1–P4 multiplication series: the Fédération Wallonie-Bruxelles référentiel builds multiplication from equal « paquets » in P1 to the tables up to 10 in P4. The parent chose the topic name on 11 December 2026.

Each app has its own vocabularies in its flavor folder. Its own language is the subject `language`, labelled with the language's name, so the shared engine gives it the book symbol and the language colour in every app. Petits Pas's versions 1 to 5 are frozen with the subject `french`, which the engine treats as the same subject; a later Petits Pas version would rename it in a reviewed migration. `app/src/kleineStapjes/assets/classification-v1.json` is Kleine Stapjes's first vocabulary: « Wiskunde » (`mathematics`) with « Tellen », « Splitsen » and « Optellen en aftrekken », and « Nederlands » (`language`) with « Lezen », agreed for [#145](https://github.com/hershalpandya/AppForKids/issues/145) on 5 December 2026; Flanders names the subject wiskunde.

Run `python3 scripts/release.py validate path/to/draft.json` before preview. It reports the resolved labels or « À classer » and identifies malformed metadata. Review the labels shown in the frozen preview. The approval fingerprint includes the resolved labels and the vocabulary bytes that the APK uses offline. A change to the displayed classification requires a new preview and approval. Existing schema 1 drafts continue to work; author new classified drafts using schema 2. The release packages the shared vocabulary with selected games for offline use.
