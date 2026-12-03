# Conjugation games for P3

How children learn French conjugation, how the P3 « Conjugaison » games are built, and the lessons learnt while making them on 1 December 2026. Read this before drafting or correcting a conjugation game. The general level rules are in the [French level guidance](french-level-guidance.md#evidence-by-domain), and the authoring steps are in the `worksheet-to-game` skill.

## Scope for P3

The FWB référentiel (p. 71) sets P3 conjugation as the présent, futur simple, futur proche and passé composé, with no past-participle agreement. The imparfait comes in P4. French CE1 workbooks, including the family's, already show the imparfait. On 1 December 2026 the family decided:

- no imparfait game for now;
- no passé composé with _être_ for now (_je suis allé(e)_, _ils sont parti(e)s_), because it needs participle agreement;
- 12 questions per tap-to-choose part.

The topic is « Français → Conjugaison » (`french`/`conjugation`), added in [classification vocabulary v4](classification-contract.md).

## How children learn conjugation

French and Belgian teaching material works on the same forms in several ways, rather than by reciting tables:

| Activity              | What the child does                                                                                                                                    | Source                     |
| --------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------ | -------------------------- |
| Complete the sentence | Choose or write the form that fits a subject and a time word.                                                                                          | [Pass Éducation CE1][pass] |
| Find the subject      | Link the ending to its subject (« -ent va avec ils »). Teach the verb, then its link to the subject.                                                   | [Eduscol][eduscol]         |
| Find the infinitive   | Put « il faut » in front: _Tu manges_ → _il faut manger_. The infinitive is the verb's label, as in a dictionary.                                      | [Chez Monsieur Paul][paul] |
| One → several         | _La fille saute_ → _les filles sautent_: changing the subject changes the verb.                                                                        | [Eduscol][eduscol]         |
| Change the time       | Change _aujourd'hui_ to _hier_ or _demain_ and watch the verb change. Eduscol's two checks for spotting a verb are « ne… pas » and changing the tense. | [Eduscol][eduscol]         |
| Sort by tense         | Sort sentences into présent, futur or passé composé.                                                                                                   | [Pass Éducation CE1][pass] |
| Card draws            | Draw a subject, a verb and a tense, then conjugate. Takes about 10 minutes, from CP to CM2.                                                            | [IEN Montélimar][cartes]   |
| Card games            | Bataille, rami and similar games with conjugated forms (présent, futur, passé composé at CE1).                                                         | [Conjudingo CE1][dingo]    |

None of these sources measures how well the activities work. They are institutional guidance and teaching material, not research results.

## The five parts

| Part | Game ID                                 | Type              | Kinds of question                                                                                                         |
| ---- | --------------------------------------- | ----------------- | ------------------------------------------------------------------------------------------------------------------------- |
| 1    | `conjugaison-1-le-present`              | tap-to-choose, 12 | complete, find the subject, « il faut » + infinitive, one → several, the correctly written sentence                       |
| 2    | `conjugaison-2-le-futur`                | tap-to-choose, 12 | complete, find the subject from -ai / -ez, infinitive (_iras_ → _aller_), aujourd'hui → demain, futur proche with _aller_ |
| 3    | `conjugaison-3-le-passe-compose`        | tap-to-choose, 12 | avoir + participle, choose the participle, find the subject from _avoir_, aujourd'hui → hier                              |
| 4    | `conjugaison-4-retrouve-l-infinitif`    | matching, 6 pairs | conjugated form ↔ infinitive, across the three tenses                                                                     |
| 5    | `conjugaison-5-hier-aujourd-hui-demain` | tap-to-choose, 12 | name the tense, then the form that fits a time word                                                                       |

Each part mixes several verbs, and each verb comes back in another kind of question in a later part. The worksheet tables supply the forms; the sentences are written for the game.

## Lessons learnt

- **A time word alone does not exclude the présent.** _Demain, je vois mes grands-parents_ and _Demain, tu peux jouer_ are correct French. With _demain_, use distractors in the right tense but the wrong person. To force the présent, use _en ce moment_. _Aujourd'hui_ also fits the futur and the passé composé.
- **A hint's cue must not fit a distractor.** « Avec tu, le verbe finit par un s » also points to _faites_, and « n'oublie pas le s » also points to _pourrons_. Name the full ending (-as, -ons, -ont) or point to a model form (« pense à je fais »).
- **Some wrong choices are still grammatical.** _J'ai voulu un arc-en-ciel_ is a correct sentence. Naming the verb above the sentence (« Verbe : voir ») makes the participle question unambiguous. Prefer a distractor that cannot make a sentence. The family kept « voulu » in the first games on 1 December 2026.
- **« Quelle phrase est bien écrite ? » shows misspellings.** It is a classic exercise, but the child reads _Je veut_. Keep such items few. The family kept three in the first games on 1 December 2026.
- **Every question needs a line above its choices.** A tap-to-choose question with an empty `visualRows` shows an empty box on screen. Put the verb there (« Verbe : vouloir »).
- **Gemini does not read a « … » blank reliably.** Mid-sentence blanks passed the transcript check (« nous … à la piscine »). A blank at the start of a sentence, or after « ils / elles », was filled in or garbled (« … as un chat » read as « Tu as un chat », which gives the answer away). Word those questions so no blank is read: « Quel sujet va avec « as un chat » ? », « Il peut jouer. Avec ils, que devient « peut » ? ».
- **Hints that list endings are read as sounds.** « Cherche une fin de futur : « ai », « as », « ons », « ont » » came out as « É, a, on, on », which only confuses. Say what to do instead: « Peux-tu dire demain devant la phrase ? Alors c'est le futur. »
- **One text can hang.** A hint about « nous faisons » timed out twice on Flash TTS and worked on Flash-Lite. A timed-out request still counts against the daily budget, so retry on the other model rather than the same one.
- **A transcript cannot tell « a » from « as ».** Spelled-out endings (« ent » read as e-n-t) and sound-alike words are read by the person checking, then accepted when the sound is right.
- **Spoken choices are often homophones.** _verra / verras / verrai_ and _a voulu / as voulu_ sound the same, so choices stay text-only. Read-aloud can cover instructions, prompts and feedback.
- **Layout.** Six matching pairs fit the tablet board without scrolling. Full-sentence choices (« Je voulons du pain. ») fit on one line.
- **Order of work.** Play every part in the emulator first, then in the Aperçu on the family tablet. Generate Gemini audio or pictures only after the parent has played the parts there.

[eduscol]: https://eduscol.education.fr/document/31180/download
[cartes]: https://ien-montelimar.web.ac-grenoble.fr/sites/default/files/Media/document/etude_de_la_langue_des_cartes_a_conjuguer.pdf
[dingo]: https://www.ludum.fr/avec-des-enfants-5-7-ans/conjudingo-ce1-9466
[pass]: https://www.pass-education.fr/tdm-conjugaison-francais-ce1-jeux-educatifs-jpd/
[paul]: https://chezmonsieurpaul.org/wp-content/uploads/2022/03/CM1-Le-verbe-et-son-infinitif-Exercices.pdf

Sources accessed on 1 December 2026, through search results and their summaries; none of the documents was read in full.
