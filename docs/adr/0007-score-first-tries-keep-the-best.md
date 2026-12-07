---
status: accepted
---

# Score first tries and keep each child's best score

PR #89 (issue #88) added scores. On 30 November 2026 the parent confirmed how they work (#92).

Each question or matching pair is worth 2 points on the first try and 1 point on the second. A
third or later try earns 0 points. A game's maximum is 2 points per question or pair. A finished
game stores its score for that game revision. A replay replaces it only with a higher score, so
the app keeps the child's best. A result saved before scoring has no score and is replaced by the
next finished game.

The child sees « ★ Jeu terminé » and « Meilleur score : x/y » on the game's card. A game in progress
shows « En cours : points/maximum · answered/total éléments ». Espace parents lists both for every
child. Scores stay on the tablet with the profiles.

During play (#125, parent decisions of 7 December 2026), a points card in its own box shows how
the rule works, apart from the question: above the answers, and above the words on a matching
board. Two blossoms (`symbol_point`) show what the question or chosen pair is still worth; a wrong
try fades one, then the other. A right answer adds « +2 », « +1 » or « 0 ». Beside them, a blossom
and « 4/20 » give the score so far. Only numbers show; TalkBack reads the words, « Cette question :
2 points · Score : 4/20 ». The card has no 🔊, like the score lines on the game's card. Blossoms,
not stars, because the counting games count stars.

Play time (#107) is the seconds the game spends on screen, paused when the app leaves the
foreground or the child returns to the catalogue, and resumed from the saved place. Espace parents
adds it to « Meilleur score » and « En cours »; the child's card does not show it. The time belongs
to the best score: an equal score replaces the stored result only when it was faster. A result or
saved place from before timing has no time and shows none.

As [ADR 0005](0005-selectable-looks-with-generated-pictures.md) says, a look never changes how a
game is scored.

## Consequences

- A retry never lowers what a child has already shown. The parent sees the best result, not the
  latest one.
- The 2/1/0 rule lives in `GameRound.points`, which `MatchingRound` also uses. A change to the rule
  needs a new ADR.
- Score lines have no 🔊 until their number clips are recorded and approved.
