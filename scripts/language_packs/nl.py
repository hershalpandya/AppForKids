"""Flemish Dutch, as Kleine Stapjes speaks it: names, typography and read-aloud voice."""

import re

from typography import curly_quote_findings

from language_packs import Language, SpeechLanguage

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


LANGUAGE = Language(
    "nl",
    frozenset({"dutch", "nederlands", "néerlandais", "neerlandais", "vlaams", "flemish"}),
    curly_quote_findings,
    {DUTCH.locale: DUTCH},
)
