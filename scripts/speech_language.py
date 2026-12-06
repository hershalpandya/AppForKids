"""What read-aloud knows about one language, in one place.

A `SpeechLanguage` holds everything `read_aloud.py` needs to voice and check clips in a language:
the style line sent beside the text, the pattern of an instruction to the voice (which TTS would
read aloud, #137), the transcription prompt and its words, and how to compare a transcript with
its text. `languages.speech_for_app` finds an app's adapter
from its registered locale.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True)
class SpeechLanguage:
    locale: str
    # Sent as a speech_metadata annotation, never as text: TTS reads every word it is sent.
    style: str
    # Text that tells the voice how to speak instead of being what the child hears.
    voice_instruction: re.Pattern[str]
    transcribe_prompt: str
    # The line before each clip in a transcription request, numbered from 1.
    clip_heading: str
    # How a worked example starts; its inner pause would mislead the batch cut.
    worked_example: str
    # The marker the transcription prompt asks for when a clip has noise or extra speech.
    problem_marker: str
    # Lowercase words, numbers as digits and spelling differences that sound alike removed.
    comparable: Callable[[str], str]


# French ---------------------------------------------------------------------------------------

# The family chose Kore by ear; good French pronunciation matters, not the accent.
FRENCH_STYLE = "Parle doucement et distinctement, en bon français, à un enfant de six ans."
FRENCH_VOICE_INSTRUCTION = re.compile(
    r"\b(?:parle|lis|lit|dis|prononce)\b[^.!?]*\b(?:doucement|distinctement|lentement|seulement"
    r"|clairement|voix)\b|enfant de (?:six|6) ans|\bstyle\b",
    re.IGNORECASE,
)
FRENCH_TRANSCRIBE_PROMPT = (
    "Transcris mot pour mot chaque extrait audio français, séparément et dans l'ordre."
    " Écris les petits nombres en lettres. Si un extrait a du bruit, de la musique, une voix"
    " coupée ou deux phrases sans lien, ajoute à la fin de sa transcription [PROBLÈME: …]."
)
FRENCH_NUMBER_WORDS = {
    "zéro": "0",
    "un": "1",
    "deux": "2",
    "trois": "3",
    "quatre": "4",
    "cinq": "5",
    "six": "6",
    "sept": "7",
    "huit": "8",
    "neuf": "9",
    "dix": "10",
    "onze": "11",
    "douze": "12",
    "treize": "13",
    "quatorze": "14",
    "quinze": "15",
    "seize": "16",
    "vingt": "20",
    "une": "1",
}
FRENCH_FRACTION_WORDS = {"2": "demi", "3": "tiers", "4": "quart", "8": "huitième"}
FRENCH_SINGULAR = {
    "demis": "demi",
    "quarts": "quart",
    "huitièmes": "huitième",
    "moitiés": "moitié",
    "ses": "ces",
}


def french_comparable(text: str) -> str:
    """Lowercase words, small numbers as digits, « 3/4 » as « 3 quart » and silent endings
    dropped, so a transcript matches any spelling that sounds the same: « trois quarts » matches
    « 3/4 », « elle » matches « elles ». A different word, a filled-in « … » blank or a cut still
    differs.

    « un » is also the article; a transcript that reads « 1 » for it matches too, which is safe.
    """
    text = re.sub(
        r"(\d+)\s*/\s*([2348])\b",
        lambda match: f"{match[1]} {FRENCH_FRACTION_WORDS[match[2]]}",
        text.lower().replace("’", "'"),
    )
    text = text.replace("+", " plus ").replace("î", "i").replace("û", "u")
    words = (FRENCH_NUMBER_WORDS.get(word, word) for word in re.findall(r"[\w]+", text))
    # Spaces dropped too: « bleu-vert » and « bleu vert » read alike.
    return "".join(french_sound(FRENCH_SINGULAR.get(word, word)) for word in words)


def french_sound(word: str) -> str:
    """Drop the silent endings a transcript cannot hear: « elles » and « elle », « mangent » and
    « mange », « devrons » and « devront », « joué » and « jouer » sound the same."""
    for _ in range(2):  # « restent » and « reste » both become « rest »
        word = re.sub(r"(?<=\w\w)(ent|s|x|t|d|e)$", "", word)
    return re.sub(r"(er|ez|é)$", "é", word)


FRENCH = SpeechLanguage(
    locale="fr-BE",
    style=FRENCH_STYLE,
    voice_instruction=FRENCH_VOICE_INSTRUCTION,
    transcribe_prompt=FRENCH_TRANSCRIBE_PROMPT,
    clip_heading="Extrait {number} :",
    worked_example="Exemple",
    problem_marker="PROBLÈME",
    comparable=french_comparable,
)


# Flemish Dutch --------------------------------------------------------------------------------

DUTCH_STYLE = (
    "Spreek rustig en duidelijk, in verzorgd Vlaams Nederlands, tegen een kind van zes jaar."
)
DUTCH_VOICE_INSTRUCTION = re.compile(
    r"\b(?:spreek|lees|zeg|praat)\b[^.!?]*\b(?:rustig|zacht|zachtjes|duidelijk|langzaam|traag"
    r"|alleen|stem)\b|kind van (?:zes|6) jaar|\bstijl\b",
    re.IGNORECASE,
)
DUTCH_TRANSCRIBE_PROMPT = (
    "Schrijf elk Nederlands audiofragment woord voor woord uit, apart en in volgorde."
    " Schrijf kleine getallen in letters. Als een fragment ruis, muziek, een afgebroken stem of"
    " twee losse zinnen bevat, zet dan aan het einde van de transcriptie [PROBLEEM: …]."
)
DUTCH_NUMBER_WORDS = {
    "nul": "0",
    "één": "1",
    "een": "1",
    "twee": "2",
    "drie": "3",
    "vier": "4",
    "vijf": "5",
    "zes": "6",
    "zeven": "7",
    "acht": "8",
    "negen": "9",
    "tien": "10",
    "elf": "11",
    "twaalf": "12",
    "dertien": "13",
    "veertien": "14",
    "vijftien": "15",
    "zestien": "16",
    "zeventien": "17",
    "achttien": "18",
    "negentien": "19",
    "twintig": "20",
}
DUTCH_FRACTION_WORDS = {"2": "half", "3": "derde", "4": "kwart", "8": "achtste"}


def dutch_comparable(text: str) -> str:
    """Lowercase words, small numbers as digits and « 1/2 » as « 1 half », with accents and
    spaces removed, so « één » and « een », or « 3 + 4 » and « drie plus vier », match.

    « een » is also the article; a transcript that reads « 1 » for it matches too, which is safe.
    """
    text = re.sub(
        r"(\d+)\s*/\s*([2348])\b",
        lambda match: f"{match[1]} {DUTCH_FRACTION_WORDS[match[2]]}",
        text.lower().replace("’", "'"),
    )
    text = text.replace("+", " plus ").replace("−", " min ").replace("=", " is ")
    words = (DUTCH_NUMBER_WORDS.get(word, word) for word in re.findall(r"[\w]+", text))
    joined = "".join(words)
    # Accents only mark stress or a vowel break (« één », « geïnteresseerd »).
    return joined.translate(str.maketrans("áéíóúëïöü", "aeioueiou"))


DUTCH = SpeechLanguage(
    locale="nl-BE",
    style=DUTCH_STYLE,
    voice_instruction=DUTCH_VOICE_INSTRUCTION,
    transcribe_prompt=DUTCH_TRANSCRIBE_PROMPT,
    clip_heading="Fragment {number}:",
    worked_example="Voorbeeld",
    problem_marker="PROBLEEM",
    comparable=dutch_comparable,
)


# Indian English -------------------------------------------------------------------------------

ENGLISH_SMALL_NUMBERS = {
    word: str(number)
    for number, word in enumerate(
        [
            "zero",
            "one",
            "two",
            "three",
            "four",
            "five",
            "six",
            "seven",
            "eight",
            "nine",
            "ten",
            "eleven",
            "twelve",
            "thirteen",
            "fourteen",
            "fifteen",
            "sixteen",
            "seventeen",
            "eighteen",
            "nineteen",
            "twenty",
        ]
    )
}
ENGLISH_TENS = {
    word: number
    for number, word in enumerate(
        ["twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"], start=2
    )
}
ENGLISH_FRACTIONS = {
    "2": ("half", "halves"),
    "3": ("third", "thirds"),
    "4": ("quarter", "quarters"),
    "8": ("eighth", "eighths"),
}


def english_spoken_fraction(match: re.Match[str]) -> str:
    numerator, denominator = match.groups()
    singular, plural = ENGLISH_FRACTIONS[denominator]
    return f"{numerator} {singular if int(numerator) == 1 else plural}"


def indian_english_comparable(text: str) -> str:
    """Compare small numbers, maths signs and punctuation without hiding different words."""
    text = text.lower().replace("’", "'")
    text = re.sub(
        r"(?<![\d,])\d{1,3}(?:,\d{2})*,\d{3}(?![\d,])",
        lambda match: match[0].replace(",", ""),
        text,
    )
    text = re.sub(r"(?<=\d),(?=\d)", " comma ", text)
    text = re.sub(
        r"(\d+)\s*/\s*([2348])\b",
        english_spoken_fraction,
        text,
    )
    text = re.sub(
        r"\b("
        + "|".join(ENGLISH_TENS)
        + r")(?:[ -](one|two|three|four|five|six|seven|eight|nine))?\b",
        lambda match: str(
            10 * ENGLISH_TENS[match[1]] + int(ENGLISH_SMALL_NUMBERS.get(match[2], "0"))
        ),
        text,
    )
    text = re.sub(r"(?<!\w)-(?=\s*\.?\d)|(?<=\d)-(?=\s*\.?\d)", " minus ", text)
    text = re.sub(r"(?<=\d)\s*/\s*(?=\.?\d)", " over ", text)
    text = re.sub(r"\.(?=\d)", " point ", text)
    text = text.replace("+", " plus ").replace("−", " minus ").replace("×", " times ")
    text = text.replace("=", " equals ")
    return " ".join(ENGLISH_SMALL_NUMBERS.get(word, word) for word in re.findall(r"[\w']+", text))


ENGLISH_MANNER = r"(?:gently|slowly|clearly|softly|distinctly)"
ENGLISH_VOICE = r"(?:Indian English|an? [^.!?]+\b(?:voice|accent))"

INDIAN_ENGLISH = SpeechLanguage(
    locale="en-IN",
    style="Speak gently and clearly in Indian English to a young child.",
    voice_instruction=re.compile(
        r"\b(?:speak|read|say|pronounce)\s+(?:"
        rf"{ENGLISH_MANNER}(?:[ ,]+(?:and )?{ENGLISH_MANNER})*"
        rf"(?:[ ,]+in {ENGLISH_VOICE}\b|(?=\s*[.!?:]|$))"
        rf"|in {ENGLISH_VOICE}\b)"
        r"|\b(?:use|adopt)\s+(?:an?\s+)?Indian English (?:voice|accent)\b"
        r"|\b(?:voice|speech) style\s*:",
        re.IGNORECASE,
    ),
    transcribe_prompt=(
        "Transcribe each Indian English clip word for word, separately and in order."
        " Write small numbers in words. If a clip contains noise, music, cut-off speech or"
        " unrelated speech, add [PROBLEM: …] at the end of its transcript."
    ),
    clip_heading="Clip {number}:",
    worked_example="Example",
    problem_marker="[PROBLEM:",
    comparable=indian_english_comparable,
)
