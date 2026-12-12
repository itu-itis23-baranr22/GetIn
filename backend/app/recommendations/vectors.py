"""Small vector helpers. In the database, pgvector does the same with `<=>`."""

import math
from collections.abc import Iterable, Sequence

from .models import Vector


def normalize(v: Sequence[float]) -> Vector:
    """Scale to length 1. Gemini embeddings shorter than 3072 values are not normalised."""
    length = math.sqrt(sum(x * x for x in v))
    if length == 0 or not math.isfinite(length):
        raise ValueError("cannot normalise a zero or invalid vector")
    return [x / length for x in v]


def mean(vectors: Iterable[Sequence[float]]) -> Vector | None:
    vectors = list(vectors)
    if not vectors:
        return None
    dim = len(vectors[0])
    if any(len(v) != dim for v in vectors):
        raise ValueError("vectors have different lengths")
    return [sum(v[i] for v in vectors) / len(vectors) for i in range(dim)]


def cosine(a: Sequence[float], b: Sequence[float]) -> float:
    if len(a) != len(b):
        raise ValueError("vectors have different lengths")
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(x * x for x in b))
    if na == 0 or nb == 0:
        return 0.0
    return sum(x * y for x, y in zip(a, b, strict=True)) / (na * nb)
