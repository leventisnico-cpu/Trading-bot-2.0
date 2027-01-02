"""Topics found from word statistics alone: no AI model and no network."""
from __future__ import annotations

import math
import re
from collections import Counter

STOPWORDS = frozenset("""
a about above after again against all also always am an and any anything are aren't around as ask at away back be
because been before being below best better between both but by came can can't cannot come could couldn't did didn't
different do does doesn't doing don't done down during each else enough etc even ever every everything example few find
first for from get gets getting give given go goes going gone good got great had has hasn't have haven't having he her
here hers hi him his how however i i'd i'll i'm i've if in instead into is isn't it it's its just keep know last least
less let let's like likely little ll long look looking lot made make makes making many may maybe me mean means might more
most much must my need needs never new next no not nothing now of off often ok okay on once one only or other our out
over own part people please possible probably put question quite rather re really right said same say see seems she
should shouldn't show since so some someone something start still such sure take tell than thank thanks that that's
the their them then there there's these they they're thing things think this those though three through time to today
together too try trying two under until up us use used useful user using ve very want wants was wasn't way we we'll
we're well were what what's when where whether which while who why will with without won't work working works would
wouldn't yes yet you you'd you'll you're you've your yours http https www com
""".split())

WORD = re.compile(r"[^\W\d_][\w'’+#-]*", re.UNICODE)
CODE_BLOCK = re.compile(r"```.*?(?:```|\Z)", re.DOTALL)
URL = re.compile(r"https?://\S+")
KEPT_PER_ENTRY = 12
PHRASE_BOOST = 1.25  # "sourdough starter" says more than "sourdough" when both are as common


def words(text: str) -> list[str]:
    found = (w.replace("’", "'").lower().strip("'-") for w in WORD.findall(text))
    return [w[:-2] if w.endswith("'s") else w for w in found]


def terms(text: str) -> Counter:
    """Single words and two-word phrases, leaving out code, links and filler."""
    counts: Counter = Counter()
    previous = None
    for w in words(URL.sub(" ", CODE_BLOCK.sub(" ", text))):
        if len(w) < 3 or len(w) > 30 or w in STOPWORDS:
            previous = None
            continue
        counts[w] += 1
        if previous:
            counts[f"{previous} {w}"] += 1
        previous = w
    return counts


def rank(entries: dict[int, Counter]) -> dict[int, list[tuple[str, float]]]:
    """Each entry's most telling terms, weighted so that the weights square-sum to 1.

    A term in only one entry connects nothing, and one in most entries says nothing.
    """
    spread: Counter = Counter()
    for counts in entries.values():
        spread.update(counts.keys())
    ceiling = max(10, len(entries) * 0.4)  # in a small record, nothing is too common yet
    ranked = {}
    for entry, counts in entries.items():
        scored = [(t, (1 + math.log(n)) * math.log(1 + len(entries) / spread[t])
                   * (PHRASE_BOOST if " " in t else 1))
                  for t, n in counts.items() if 2 <= spread[t] <= ceiling]
        scored.sort(key=lambda s: (-s[1], s[0]))
        kept: list[tuple[str, float]] = []
        for term, score in scored:
            # "sourdough starter" already covers "sourdough" when both score highly.
            if not any(set(term.split()) & set(k.split()) for k, _ in kept):
                kept.append((term, score))
            if len(kept) == KEPT_PER_ENTRY:
                break
        size = math.sqrt(sum(s * s for _, s in kept)) or 1.0
        ranked[entry] = [(t, s / size) for t, s in kept]
    return ranked
