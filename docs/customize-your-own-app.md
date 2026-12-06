# Customize your own app

This walkthrough uses the [invented worksheet sample](samples/parent-handoff/review.md).
Start by [getting a copy of the project](../README.md#start-here).

## Set up macOS or Windows

1. Install [Python 3.14 or newer](https://www.python.org/downloads/), a JDK 17
   such as [Eclipse Temurin](https://adoptium.net/temurin/releases/?version=17), and
   [Android Studio](https://developer.android.com/studio/install). On Windows,
   add Python to PATH so `python --version` works from PowerShell.
2. Open Android Studio's **SDK Manager** and note **Android SDK Location**. Under
   **SDK Platforms**, install **Android 15 (API 35)**. Under **SDK Tools**, enable
   **Show Package Details** and install **Android SDK Build-Tools 35.0.0** for
   the release checks and **36.0.0** for Gradle. Also install **Android SDK
   Platform-Tools** and **Android Emulator**. Accept the SDK licenses when prompted.
3. Open a terminal in the AppForKids folder. Set the tool paths there. Use the same
   terminal through signing, or set the paths again when you open a new one.

   **macOS (Bash)**

   Open Terminal and type `bash` first. Keep using that Bash session for these
   commands and for signing.

   ```bash
   export JAVA_HOME="$(/usr/libexec/java_home -v 17)"
   export ANDROID_HOME="$HOME/Library/Android/sdk"
   export PATH="$JAVA_HOME/bin:$ANDROID_HOME/platform-tools:$PATH"
   python3 --version
   java -version
   ```

   **Windows (PowerShell)**

   Replace the example JDK path with your installation's folder, the one
   containing `bin\java.exe`.

   ```powershell
   $env:JAVA_HOME = 'C:\Program Files\Eclipse Adoptium\jdk-17'
   $env:ANDROID_HOME = "$env:LOCALAPPDATA\Android\Sdk"
   $env:Path = "$env:JAVA_HOME\bin;$env:ANDROID_HOME\platform-tools;$env:Path"
   $env:PYTHONUTF8 = '1'
   python --version
   java -version
   ```

   If Android Studio showed a different SDK location, use that instead.

4. In Android Studio's **Device Manager**, create and start a virtual tablet
   with an API 35 image for your computer's processor. Run `adb devices` and use
   the emulator's serial instead of `emulator-5554` if yours differs.

   - In Bash, run `export ANDROID_SERIAL=emulator-5554`.
   - In PowerShell, run `$env:ANDROID_SERIAL = 'emulator-5554'`.

   [Android virtual device setup](https://developer.android.com/studio/run/managing-avds)

## Make a small change and try it

Paste this into your coding assistant in the AppForKids folder. Use a display name
you like and choose your own application ID before sharing a build. An application
ID is the name Android uses internally to recognise your app, such as
`com.example.rangessample` for this practice run.

> Follow Add an app in docs/add-an-app.md. Make a separate French app called
> « Mes rangées » with app ID `mes-rangees` and practice application ID
> `com.example.rangessample`. Copy the Petits Pas registry entry and its French
> route, then change the IDs and name in the new entries. Use P1 as the only grade
> and an empty draftGrades list. Keep the existing apps unchanged.
>
> In app/src/mesRangees, copy the Petits Pas strings and change only app_name.
> Set the preview's app_name to « Mes rangées · Aperçu » in app/src/mesRangeesDebug.
> Make the only game a copy of docs/samples/parent-handoff/les-rangees-a-comparer-v2.json.
> Keep its ID, revision, questions and answers. Set app to `mes-rangees`, schemaVersion
> to 2, vocabularyVersion to 1, and classify it as mathematics, topic counting.
> Apply the repo's French typography rules. Make a version 1 vocabulary with
> that subject and topic using their labels from Petits Pas. Save it as UTF-8 with
> LF line endings, then create vocabulary-digests.json using its SHA-256. Add the game
> to the catalogue and use an empty audio manifest. Leave starter-approvals.json
> for after I have played the preview. Use existing tools and the synthetic
> sample. Keep my family data and signing credentials out of the project and chat.

Paste this second prompt when the files are ready.

> Validate app/src/mesRangees/assets/games/les-rangees-a-comparer.json
> with scripts/release.py and `validate --app mes-rangees`. Build
> `:app:assembleMesRangeesDebug`, install it on my running emulator using
> its serial from `adb devices`, and open `com.example.rangessample.preview`.
> On Windows use `python` and `.\gradlew.bat`. On macOS use `python3` and `./gradlew`.
> Set up your command environment with JDK 17 and the Android SDK, including
> its platform-tools folder. Ask me for either installation path if you cannot
> find it.
> Report what you checked and tell me how to find « Les rangées à comparer » in P1.
> Keep the app open so I can check both questions against the sample answer key.

Open the game, try a wrong answer to see the hint, then answer **En haut** and
**En bas**. Check the game finishes and that the new app name appears. After
you've reviewed it, ask your assistant to record it as a starter.

> Record this reviewed sample as my app's starter in app/src/mesRangees/starter-approvals.json.
> Read the game with `scripts/release.py`'s `read_json` and use the SHA-256 from
> its `receipt(game)` function. Add the scripts folder to Python's import path
> for that command.
> The file maps the game ID to that hash. Run `scripts/release.py package-catalogue`
> for `--app mes-rangees --with-media` with Python and a temporary output folder.
> Report the result and explain any failed check before I sign the app.

## Create your own signing key

A _keystore_ is a password-protected file that holds your private signing key.
Android checks the signature when someone installs your APK, the file containing
the app. Make the key once and keep it for every update.

In your terminal in the AppForKids folder, run the block for your system. When
`keytool` asks for a password, type one from your password manager. It keeps
your typing hidden. The keystore lives outside the project.

**macOS (Bash)**

```bash
custom_signing_dir="$HOME/AppForKids-signing/mes-rangees"
custom_keystore="$custom_signing_dir/mes-rangees.p12"
custom_alias=mes-rangees
mkdir -p -m 700 "$custom_signing_dir"
keytool -genkeypair -storetype PKCS12 \
  -keystore "$custom_keystore" -alias "$custom_alias" \
  -keyalg RSA -keysize 2048 -validity 10000 -dname 'CN=Mes rangees'
```

**Windows (PowerShell)**

```powershell
$customSigningDir = "$HOME\AppForKids-signing\mes-rangees"
$customKeystore = "$customSigningDir\mes-rangees.p12"
$customAlias = 'mes-rangees'
New-Item -ItemType Directory -Force $customSigningDir
keytool -genkeypair -storetype PKCS12 -keystore $customKeystore -alias $customAlias -keyalg RSA -keysize 2048 -validity 10000 -dname 'CN=Mes rangees'
```

Keep the keystore and password out of Git, shared folders and AI chats. Back
up the keystore to a second encrypted location and save its password and alias
in your password manager. Test the backup with
`keytool -list -keystore "/path/to/your/backup.p12" -alias mes-rangees`.
For APKs you sign and share yourself, losing access to the key prevents
in-place updates to the installed app. [Android signing guide](https://developer.android.com/studio/publish/app-signing)

## Build and install your signed app

**macOS (Bash)**

In the same terminal, paste the [signing function](parent-handoff.md#set-up-the-signing-command)
from the parent guide. It reads your password at a hidden prompt each time you
build. The function uses the keystore and alias you pass it.

```bash
custom_apk_dir="$HOME/AppForKids-private/mes-rangees/apks"
build_signed "$custom_keystore" "$custom_alias" --app mes-rangees \
  --version-code 1 --output "$custom_apk_dir/mes-rangees-v1.apk"
adb install "$custom_apk_dir/mes-rangees-v1.apk"
```

**Windows (PowerShell)**

Paste this function into your terminal. It prompts for the signing
password and clears it from the terminal environment after the build.

```powershell
function Build-Signed {
    $env:APPFORKIDS_KEYSTORE = $customKeystore
    $env:APPFORKIDS_KEY_ALIAS = $customAlias
    $password = Read-Host 'Signing key password' -AsSecureString
    try {
        $env:APPFORKIDS_STORE_PASSWORD = [System.Net.NetworkCredential]::new('', $password).Password
        $env:APPFORKIDS_KEY_PASSWORD = $env:APPFORKIDS_STORE_PASSWORD
        python scripts/release.py build --app mes-rangees @args
    } finally {
        Remove-Item Env:APPFORKIDS_STORE_PASSWORD, Env:APPFORKIDS_KEY_PASSWORD -ErrorAction SilentlyContinue
        $password.Dispose()
    }
}

$customApkDir = "$HOME\AppForKids-private\mes-rangees\apks"
Build-Signed --version-code 1 --output "$customApkDir\mes-rangees-v1.apk"
adb install "$customApkDir\mes-rangees-v1.apk"
```

Use the `ANDROID_SERIAL` from your [emulator setup](#set-up-macos-or-windows)
so `adb install` goes to the emulator. Find **Mes rangées** in the emulator's app
list. Create a made-up child profile, such as **Zoe**, and finish the game with
**En haut** and **En bas**. Tap **Retour au catalogue** and note the best score
on the game card so you can check it after updating.

## Check an in-place update

For a visible change, ask the assistant to change only the custom app's release
display name in `app/src/mesRangees/res/values/strings.xml`. Keep the same
application ID and key. Use a higher version code and pass the previous APK.
The build checks both APKs for the expected application ID, their signatures
and the version increase. [Android app updates](https://developer.android.com/google/play/app-updates)

**macOS (Bash)**

```bash
build_signed "$custom_keystore" "$custom_alias" --app mes-rangees \
  --version-code 2 --previous-apk "$custom_apk_dir/mes-rangees-v1.apk" \
  --output "$custom_apk_dir/mes-rangees-v2.apk"
adb install -r "$custom_apk_dir/mes-rangees-v2.apk"
```

**Windows (PowerShell)**

```powershell
Build-Signed --version-code 2 --previous-apk "$customApkDir\mes-rangees-v1.apk" --output "$customApkDir\mes-rangees-v2.apk"
adb install -r "$customApkDir\mes-rangees-v2.apk"
```

Leave version 1 installed until the update succeeds. Open the app by its new
name and check that **Zoe** and the completed game's progress are still there.
Keep the APK for each release you install or send so you can check the next
update against it.

## Share your signed APK

Before sharing outside the rehearsal, choose an application ID unique to your
app in `config/apps.json` and use it from the first shared release onward.
Build a signed APK with that ID and test an install and update with it.

Send the release APK with the [MIT license](../LICENSE),
[Apache license](licenses/Apache-2.0.txt) and
[third-party notices](third-party-notices.md). Keep the in-app OpenMoji credit
and include the [symbol credits and change notes](symbols.md). Recipients can
open the APK with **Files** on Android. If Android asks, they can allow installs
from Files for this installation, then turn that permission off. For cable
transfer and the full installation steps, see the [tablet instructions](parent-handoff.md#transfer-and-install-on-the-tablet).
They can open later signed APKs the same way to update.

## Set up a Gemini API key

Use this optional setup to generate new [game pictures](game-art.md) or
[read-aloud recordings](read-aloud.md) on your computer. The practice run,
signing and the installed app work without a Gemini key.

1. Sign in to [Google AI Studio](https://aistudio.google.com/apikey) and create an
   API key in a project you control. Check the project's billing and rate limits
   before generating media. Store the key in your password manager and keep it out of
   Git, AI chats and anything you ship. [Google's API key guide](https://ai.google.dev/gemini-api/docs/api-key)
2. Give the media tools the key on your computer.

   **macOS** — In **Keychain Access**, add a password item named `GEMINI API KEY`
   in your login keychain and paste the key in the password field. For a different
   item name, set `GEMINI_KEYCHAIN_ITEM` to that name in your terminal.

   **Windows (PowerShell)** — Paste this snippet into your own terminal. It asks for
   the key with typing hidden, and the media tools launched from that terminal can
   read it while the session is open.

   ```powershell
   $secret = Read-Host 'Gemini API key' -AsSecureString
   try {
       $env:GEMINI_API_KEY = [System.Net.NetworkCredential]::new('', $secret).Password
   } finally {
       $secret.Dispose()
   }
   ```

3. Install [uv](https://docs.astral.sh/uv/getting-started/installation/) to run
   the media tools. On Windows, use `uv run --with tzdata` in place of
   `uv run` or `uv run --locked` in the media-generation commands so the tool
   can calculate when the daily Gemini limit resets. Keep the other flags from
   the examples, such as `--with lameenc` when generating speech. When done, close
   the terminal or clear the key with `Remove-Item Env:GEMINI_API_KEY` in PowerShell.
