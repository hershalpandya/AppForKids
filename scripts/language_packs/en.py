"""Indian English, as Little Steps speaks it: names, typography and read-aloud voice."""

import re

from typography import curly_quote_findings

from language_packs import Language, SpeechLanguage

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


LANGUAGE = Language(
    "en",
    frozenset({"english", "anglais", "indian english"}),
    curly_quote_findings,
    {INDIAN_ENGLISH.locale: INDIAN_ENGLISH},
)
