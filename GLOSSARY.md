# Glossary

Terms used in code, tests, issues and docs. Use these words; flag any new term that a decision
depends on.

## Apps and builds

- **AppForKids** — this repository: the framework (shared engine, tools and docs) that builds the
  apps. Not an app itself.
- **App** — one installable learning app for one language and school system, such as
  **Petits Pas**. Identified by its _app ID_ (`petits-pas`).
- **Registry** — `config/apps.json`: the list of apps and routes. The only source of an app's
  identity; read through `scripts/app_registry.py`.
- **App profile** — one registry entry: app ID, name, application ID, locale, school system,
  grades and draft grades. Android gets it as the generated `AppProfile` class.
- **Application ID** — the Android package an app installs under. Fixed once a family has the app
  installed; changing it breaks in-place updates.
- **Flavor** — the Android product flavor that builds one app, named after the app ID in camelCase
  (`petitsPas`). Its folder, `app/src/<flavor>/`, holds everything specific to that app.
- **Shared engine** — `app/src/main/`: code, layouts, clay art and symbols used by every app. It
  holds no text a child or parent reads.
- **Build type** — `release` (family), `debug` (_preview_, `.preview` suffix) or `coverage`
  (instrumented, `.coverage` suffix). Combined with a flavor to make a variant such as
  `petitsPasDebug`.
- **Grade** — a school year as the app's school system names it (`P1`, `Leerjaar 1`, `Class 1`).
- **Draft grades** — the grades for which an app accepts new worksheet drafts.
- **Route** — a registry rule saying which app a worksheet in a given source language goes to,
  whether it needs adaptation, and which reviews it needs.

## Games and content

- **Game** — one playable activity, defined by a JSON _game definition_ in the portable format.
- **Mechanic** — the kind of interaction a game uses (counting, matching, choice, completion).
  Mechanics belong to the shared engine; games belong to an app.
- **Round** — one play of one game, whatever its mechanic: questions (`GameRound`) or pairs
  (`MatchingRound`). A round scores itself and turns into the _saved place_ (`ExerciseProgress`)
  a child resumes from, after a rotation or from the catalogue.
- **Catalogue** — the games bundled in an app, listed in `assets/games/catalogue.json`.
- **Starter** — a game bundled with a fresh install; approved in `starter-approvals.json`.
- **Classification** — a game's subject and topics, chosen from an approved, versioned
  _vocabulary_ (`classification-v<n>.json`).
- **Language subject** — the subject ID `language`: the app's own language (« Français »,
  « Nederlands »), whatever the app. Petits Pas's frozen vocabularies call it `french`.
- **Read-aloud clip** — a verified recording of one piece of on-screen text, bundled in the APK.
- **Speech language** — what read-aloud knows about one language: its style line, voice-instruction
  guard and transcription rules. Part of its language pack.
- **Language** — what the tools know about one language: the names a parent may give it, its
  typography check, its speech languages by regional locale and its plural rule. Found through
  `scripts/languages.py`.
- **Language pack** — one language's module in `scripts/language_packs/` (`fr.py`, `nl.py`,
  `en.py`), holding all of its **Language**. Adding a language is a new pack.
- **Look** — the app's one colour palette, button shape and clay art, Pâte à modeler
  ([ADR 0009](docs/adr/0009-retire-selectable-looks.md)). Parents no longer choose it.

## Drafting and release

- **Worksheet** — the school material a parent provides; the source for a game.
- **Intake** — the resolved request for one worksheet: app, grade, route and source language.
- **Draft** — one app's private, unreleased game, kept outside the checkout.
- **Revision** — one saved version of a draft: game definition, source review, answer key and
  manifest. Never edited after saving; a correction is a new revision.
- **Source review** — the reviewer's notes for a revision, including its grade guidance and
  language review.
- **Answer key** — the readable record of every question, its answer and feedback, generated from
  the game definition.
- **Preview** — the `debug` build used to play a draft on the tablet before approval.
- **Approval** — the parent's sign-off on one exact revision; saves a snapshot of it.
- **Release** — a signed APK built from approved revisions.
