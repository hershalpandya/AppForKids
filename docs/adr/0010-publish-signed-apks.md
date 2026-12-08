---
status: accepted
---

# CI publishes family-signed APKs as public GitHub Releases

Signing by hand on the Mac meant an update waited for someone to build it. CI now builds every
app with the family key and publishes the APKs ([#105](https://github.com/hershalpandya/AppForKids/issues/105)).

- A push to `main` that passes the Android workflow replaces the files of one release tagged
  `latest`.
- A pushed `v*` tag on `main` creates a release of its own, which is kept.
- Nothing else is retained.

The family key is used so a published APK installs over the family's app and keeps the
profiles. It is stored as secrets of the `release-signing` environment, which only `main` and
`v*` tags can use. CI refuses to publish an APK whose certificate differs from
`config/release-certificate.sha256`.

Rejected: GitHub Packages (it has no registry for APKs), a separate release key (its APKs could
not update the installed apps) and a private repository (the published games and code are
already public here).

## Consequences

- Anyone can download the family-signed APKs.
- Anyone who can change `main` or push a `v*` tag can use the family key. The check that a tag is
  on `main` guards against mistakes, not against someone who edits the workflow in the tagged
  commit.
- Published APKs contain only the games in the repository. A privately approved game is missing
  from them, so installing one over a hand-built APK removes that game from the app.
- The Android version code is the workflow run number plus 100, above every hand-built APK. A
  later hand build needs a higher code than the installed one.
