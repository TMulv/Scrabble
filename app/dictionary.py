"""
Dictionary loader. Uses the TWL06 word list embedded as a compressed set.
Falls back to a small built-in word list if the file is not present.
"""

import os

_DICT_PATH = os.path.join(os.path.dirname(__file__), "words.txt")

# Minimal fallback dictionary for testing (common short words)
_FALLBACK_WORDS = {
    "AA", "AB", "AD", "AE", "AG", "AH", "AI", "AL", "AM", "AN", "AR", "AS",
    "AT", "AW", "AX", "AY", "BA", "BE", "BI", "BO", "BY", "DA", "DE", "DO",
    "ED", "EF", "EH", "EL", "EM", "EN", "ER", "ES", "ET", "EW", "EX", "FA",
    "FE", "GO", "HA", "HE", "HI", "HM", "HO", "ID", "IF", "IN", "IS", "IT",
    "JO", "KA", "KI", "LA", "LI", "LO", "MA", "ME", "MI", "MM", "MO", "MU",
    "MY", "NA", "NE", "NO", "NU", "OD", "OE", "OF", "OH", "OI", "OK", "OM",
    "ON", "OP", "OR", "OS", "OW", "OX", "OY", "PA", "PE", "PI", "PO", "QI",
    "RE", "SH", "SI", "SO", "TA", "TI", "TO", "UH", "UM", "UN", "UP", "UT",
    "WE", "WO", "XI", "XU", "YA", "YE", "YO", "ZA",
    # Common longer words
    "CAT", "DOG", "THE", "AND", "FOR", "ARE", "BUT", "NOT", "YOU", "ALL",
    "CAN", "HAD", "HER", "WAS", "ONE", "OUR", "OUT", "DAY", "GET", "HAS",
    "HIM", "HIS", "HOW", "MAN", "NEW", "NOW", "OLD", "SEE", "TWO", "WAY",
    "WHO", "BOY", "DID", "ITS", "LET", "PUT", "SAY", "SHE", "TOO", "USE",
    "THAT", "WITH", "HAVE", "THIS", "WILL", "YOUR", "FROM", "THEY", "KNOW",
    "WANT", "BEEN", "GOOD", "MUCH", "SOME", "TIME", "VERY", "WHEN", "COME",
    "HERE", "JUST", "LIKE", "LONG", "MAKE", "MANY", "OVER", "SUCH", "TAKE",
    "THAN", "THEM", "WELL", "WERE", "WORD", "WORK", "YEAR", "BACK", "CALL",
    "CAME", "EACH", "FIND", "HAND", "HIGH", "KEEP", "LAND", "LAST", "LIFE",
    "LINE", "LIVE", "LOOK", "MADE", "MOST", "MOVE", "MUCH", "MUST", "NAME",
    "NEED", "NEXT", "ONLY", "OPEN", "PART", "PLAY", "SAME", "SHOW", "SIDE",
    "STOP", "THAN", "THEN", "TURN", "USED", "WAYS", "WENT", "WHAT", "WITH",
    "WORDS", "ABOUT", "AFTER", "AGAIN", "EVERY", "FIRST", "FOUND", "GOING",
    "GREAT", "HOUSE", "LARGE", "LATER", "LIGHT", "MIGHT", "NEVER", "NIGHT",
    "OTHER", "PLACE", "PLANT", "POINT", "QUITE", "RIGHT", "ROUND", "SMALL",
    "SOUND", "SPELL", "STAND", "STILL", "STUDY", "THEIR", "THERE", "THESE",
    "THING", "THINK", "THREE", "UNDER", "UNTIL", "WATER", "WHERE", "WHILE",
    "WORLD", "WRITE", "YOUNG",
}


def load_dictionary():
    """Load the word list from file, or use fallback."""
    if os.path.exists(_DICT_PATH):
        with open(_DICT_PATH, "r") as f:
            words = {line.strip().upper() for line in f if line.strip()}
        return words
    return _FALLBACK_WORDS
