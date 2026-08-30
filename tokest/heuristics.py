"""Pluggable token-count heuristics.

A model is three costs: one per word chunk, one per leftover character, one
per newline. Rough on purpose -- the numbers stay stable between runs, which
is what you want when diffing estimates across commits.
"""

import re

WORD_RE = re.compile(r"[A-Za-z0-9_]+")

MODELS = {
    "heuristic-v1": {"word": 1.0, "char": 0.25, "newline": 0.5},
    "heuristic-v2": {"word": 1.15, "char": 0.22, "newline": 0.4},
    "code-v1": {"word": 1.4, "char": 0.3, "newline": 0.6},
}

DEFAULT_MODEL = "heuristic-v1"


class UnknownModel(KeyError):
    """Raised when a model name is not registered."""


def resolve_model(name):
    """Return the cost table for `name`."""
    try:
        return MODELS[name]
    except KeyError:
        raise UnknownModel(name) from None


def register_model(name, *, word, char, newline):
    """Add a model at runtime; returns the stored cost table."""
    if not name or name in MODELS:
        raise ValueError("model name is empty or already registered: %r" % (name,))
    if min(word, char, newline) < 0:
        raise ValueError("costs must be non-negative")
    MODELS[name] = {"word": word, "char": char, "newline": newline}
    return MODELS[name]


def estimate(text, model=DEFAULT_MODEL):
    """Return the estimated token count for `text` under `model`."""
    costs = resolve_model(model) if isinstance(model, str) else model
    words = WORD_RE.findall(text)
    newlines = text.count("\n")
    rest = len(text) - sum(len(word) for word in words) - newlines
    total = len(words) * costs["word"]
    total += newlines * costs["newline"]
    total += max(rest, 0) * costs["char"]
    return int(round(total))
