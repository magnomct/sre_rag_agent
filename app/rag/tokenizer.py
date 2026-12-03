"""
SRE RAG Agent — Technical SRE Tokenizer (v4.1)
Preserves compound infrastructure identifiers (pod names, exit codes, error codes,
paths, and hex SHA digests) alongside split sub-tokens for high-recall BM25 search.
"""

import re

_OUTER_PUNCT = ".,;:!?()[]{}<>\"'`*_~|\\"
_COMPOUND_RE = re.compile(r"[a-z0-9]+(?:[-_.:/][a-z0-9]+)+")
_HEX_SHA_RE = re.compile(r"(?<![a-z0-9])[0-9a-f]{7,64}(?![a-z0-9])")
_SUBTOKEN_RE = re.compile(r"[a-z0-9]+")
_HAS_ALNUM_RE = re.compile(r"[a-z0-9]")


def tokenize_technical(text: str) -> list[str]:
    """
    Tokenize technical SRE text while preserving composite identifiers and sub-tokens.

    Splits on whitespace, strips outer punctuation, extracts compound technical
    identifiers (e.g., ``api-deployment-7f89d``, ``exit_code``, ``sha256:9f86d08``)
    and hex SHAs (>= 7 chars), and emits both normalized composite tokens and split
    sub-tokens deduplicated while preserving order.
    """
    if not text:
        return []

    tokens: list[str] = []
    seen: set[str] = set()

    def _emit(tok: str) -> None:
        if tok and tok not in seen and _HAS_ALNUM_RE.search(tok):
            seen.add(tok)
            tokens.append(tok)

    for raw_word in text.lower().split():
        clean = raw_word.strip(_OUTER_PUNCT)
        if not clean:
            continue

        _emit(clean)

        for compound in _COMPOUND_RE.findall(clean):
            _emit(compound)

        for sha in _HEX_SHA_RE.findall(clean):
            _emit(sha)

        for sub in _SUBTOKEN_RE.findall(clean):
            _emit(sub)

    return tokens
