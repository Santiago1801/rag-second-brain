"""Pure extraction of the words of a question that are useful for full-text search."""

from __future__ import annotations

import re
import unicodedata

_WORD_RE = re.compile(r"[^\W_]\w+")
_MAX_TERMS = 16

# Spanish and English words that appear in almost any text. Stored without accents.
_STOPWORDS = frozenset(
    """
    al algo ante como con cual cuales cuando cuanta cuantas cuanto cuantos de del desde donde
    el ella en entre era es esa ese eso esta estan este esto existe fue ha hay la las le les lo
    los mas me mi muy no nos para pero por porque puede que quien quienes se ser si sin sobre
    son su sus tiene tienen un una unos ya
    an and are at be by can do does for from how in is it its my of on or that the this to was
    were what when where which who why will with
    """.split()
)


def _without_accents(word: str) -> str:
    decomposed = unicodedata.normalize("NFKD", word)
    return "".join(char for char in decomposed if not unicodedata.combining(char))


def extract_search_terms(question: str) -> list[str]:
    """Return unique lowercase words in order, without question words, articles, and the like."""
    words = _WORD_RE.findall(unicodedata.normalize("NFC", question).lower())
    useful = [word for word in words if _without_accents(word) not in _STOPWORDS]
    return list(dict.fromkeys(useful))[:_MAX_TERMS]
