# Private worksheet drafts

A draft folder belongs to one app and one game. Keep it outside the checkout. The folder contains
`intake.json` and a `revisions/<number>/` directory for each saved revision. Each revision has the
game definition, source review, answer key and a manifest. Earlier revisions remain available.
The answer key is generated from the complete game definition. It lists the instructions, each
question and variation with its prompt, what it shows, its choices with the answer marked, and
its feedback, or each pair set for a matching game. The language review is copied from the source
review, and the full definition follows as an appendix. Revisions saved before the readable key
keep their JSON-only key and still pass the preview check. The source review is the place to
record source references, judgment, findings and presentation decisions.

## Save the first revision

Resolve intake with `scripts/worksheet_intake.py`, author the game and write a source review with
a section whose heading names the grade guidance, such as `## Grade guidance` or
`## Sources and grade guidance` (the curriculum source and grade guidance used for the year), and
an `## Language review` section for that revision. Run the required reviews before saving. Supply
the original intake request, the reviewed game JSON and source review to the draft command:

```sh
python3 scripts/worksheet_drafts.py create --root /path/to/private-worksheets \
  --intake /path/to/intake.json --game /path/to/game.json --review /path/to/review.md
```

The command validates the intake, game, grade and French typography. It saves the complete
resolved intake and prints the saved game path. Give this path to `preview-worksheet.sh`. The
preview helper checks the managed revision and its review and answer key before opening it.
Existing standalone draft files remain supported by the preview helper.

## Reopen and correct

Find the app/game folder, using the registered app ID and game ID:

```sh
python3 scripts/worksheet_drafts.py locate --root /path/to/private-worksheets \
  --app petits-pas --game game-id
```

When lookup finds zero or multiple matches, ask the parent for the folder. For an older draft
that has not yet been saved this way, resolve its intake and use `create` with the existing game
and review. Do not invent missing intake choices.

Copy the latest saved game and source review into working files. Apply the correction, keep the
app and game ID, increment the revision by one, update the source review, and repeat the reviews.
Then save the corrected revision:

```sh
python3 scripts/worksheet_drafts.py revise --folder /path/to/private-worksheets/petits-pas/game-id \
  --game /path/to/corrected-game.json --review /path/to/corrected-review.md
```

If the parent named a target app, add `--target-app "Petits Pas"`; it accepts the same app names
as intake. A different target requires a
new intake and an independent draft; its current authoring route must be available. The command
prints the corrected game path. Preview that exact path and play the changed material against its
answer key. Changes to saved revision files cause the preview check to fail; correct working
copies and save a new revision instead. These checks do not replace the educational and language
judgment performed by the reviewers.
