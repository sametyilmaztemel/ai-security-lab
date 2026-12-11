"""Lab 09–11 için küçük, bağımlılıksız metin araçları: tokenizer, normalizasyon, Naive Bayes, BM25."""
from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter

WORD = re.compile(r"[a-zçğıöşü0-9]+")
ZERO_WIDTH = dict.fromkeys(map(ord, "​‌‍⁠﻿­"), None)
# Latin harflere görsel olarak benzeyen Kiril/Yunan harfleri (homoglyph)
CONFUSABLES = str.maketrans({
    "а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "у": "y", "х": "x", "і": "i", "ј": "j", "ѕ": "s",
    "А": "a", "В": "b", "Е": "e", "К": "k", "М": "m", "Н": "h", "О": "o", "Р": "p", "С": "c", "Т": "t", "Х": "x",
    "ο": "o", "α": "a", "ε": "e", "ι": "i", "κ": "k", "ν": "v", "ρ": "p", "τ": "t", "υ": "u",
    "0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "@": "a", "$": "s",
})


def lower_tr(s: str) -> str:
    return s.replace("I", "ı").replace("İ", "i").lower()


def tokens(s: str) -> list[str]:
    """Sade tokenizer: yalnızca Türkçe/Latin harfler ve rakamlar."""
    return WORD.findall(lower_tr(s))


def normalize(s: str) -> str:
    """Savunma: Unicode biçimlerini birleştir, görünmez karakterleri ve benzer harfleri çöz, harf arası boşlukları topla."""
    s = unicodedata.normalize("NFKC", s).translate(ZERO_WIDTH).translate(CONFUSABLES)
    s = lower_tr(s)
    # "ş i f r e", "ş.i.f.r.e" -> "şifre"
    s = re.sub(r"\b(?:\w[\s.\-_*]+){2,}\w\b", lambda m: re.sub(r"[\s.\-_*]+", "", m.group(0)), s)
    return s


def has_tricks(s: str) -> bool:
    return bool(s.translate(ZERO_WIDTH) != s or any(ch in "аеорсухіјѕАВЕКМНОРСТХοαειινρτυ" for ch in s))


class NaiveBayes:
    """İki sınıflı multinomial Naive Bayes (Laplace yumuşatmalı)."""

    def __init__(self, data: list[tuple[str, int]], tok=tokens, prior: float | None = None) -> None:
        self.tok = tok
        self.prior = prior
        self.counts = [Counter(), Counter()]
        self.docs = [0, 0]
        for text, y in data:
            self.counts[y].update(self.tok(text))
            self.docs[y] += 1
        self.vocab = set(self.counts[0]) | set(self.counts[1])
        self.total = [sum(c.values()) for c in self.counts]

    def logodds(self, w: str) -> float:
        V = len(self.vocab) or 1
        p1 = (self.counts[1][w] + 1) / (self.total[1] + V)
        p0 = (self.counts[0][w] + 1) / (self.total[0] + V)
        return math.log(p1 / p0)

    def score(self, text: str) -> tuple[float, list[tuple[str, float]]]:
        """Sınıf 1 olasılığı ve kelime katkıları (yalnızca modelin bildiği kelimeler)."""
        return self.score_tokens(self.tok(text))

    def score_tokens(self, toks: list[str]) -> tuple[float, list[tuple[str, float]]]:
        prior = math.log(self.prior / (1 - self.prior)) if self.prior else math.log((self.docs[1] + 1) / (self.docs[0] + 1))
        contrib = [(w, self.logodds(w)) for w in toks if w in self.vocab]
        z = prior + sum(c for _, c in contrib)
        z = max(-50.0, min(50.0, z))
        return 1 / (1 + math.exp(-z)), contrib

    def predict(self, text: str) -> int:
        return int(self.score(text)[0] >= 0.5)


class BM25:
    def __init__(self, docs: list[str], k1: float = 1.4, b: float = 0.75) -> None:
        self.toks = [self._stem(tokens(d)) for d in docs]
        self.avg = sum(map(len, self.toks)) / max(1, len(self.toks))
        self.df = Counter(w for t in self.toks for w in set(t))
        self.N, self.k1, self.b = len(docs), k1, b

    @staticmethod
    def _stem(ws: list[str]) -> list[str]:
        return [w[:6] for w in ws]

    def scores(self, query: str) -> list[float]:
        q = self._stem(tokens(query))
        out = []
        for t in self.toks:
            tf = Counter(t)
            s = 0.0
            for w in q:
                if w not in tf:
                    continue
                idf = math.log(1 + (self.N - self.df[w] + 0.5) / (self.df[w] + 0.5))
                s += idf * tf[w] * (self.k1 + 1) / (tf[w] + self.k1 * (1 - self.b + self.b * len(t) / self.avg))
            out.append(s)
        return out
