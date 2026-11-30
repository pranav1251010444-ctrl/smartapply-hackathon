"""Read printed table headings and their values using page-local OCR geometry."""
from functools import lru_cache
import json
from pathlib import Path
import re
from typing import NamedTuple

from ml.features.column_geometry import alignment_features

EMPTY_CELL = "[unreadable]"


class Cell(NamedTuple):
    left: float
    right: float
    text: str
    confidence: float


@lru_cache(maxsize=1)
def _heading_pattern():
    from document_fields import LABELS
    from marksheet_fields import LABELS as academic
    from transport_fields import PATTERNS as transport
    extra = (r"surname", r"given\s*names?(?:\s*\(s\))?", r"passport\s*(?:no\.?|number)",
             r"(?:customer|branch|account\s+holder(?:'s)?)\s+name",
             r"(?:account|a\s*/\s*c)\s*(?:no\.?|number)", r"CIF(?:\s+no\.?)?",
             r"school\s+code", r"place\s+of\s+issue")
    return re.compile("|".join(f"(?:{p})" for p in (*LABELS.values(), *academic.values(),
                                                      *transport.values(), *extra)), re.I)


@lru_cache(maxsize=1)
def _model():
    path = Path(__file__).parent / "ml" / "models" / "column_alignment.json"
    return json.loads(path.read_text(encoding="utf-8"))


def _bands(words):
    rows = []
    for word in sorted(words, key=lambda w: (sum(w["bbox"][1::2]), w["bbox"][0])):
        _, top, _, bottom = word["bbox"]
        centre, height = (top + bottom) / 2, bottom - top
        if not rows or abs(centre - rows[-1][0]) > max(.003, min(height, rows[-1][1]) * .55):
            rows.append((centre, height, []))
        rows[-1][2].append(word)
    return [(y, h, sorted(parts, key=lambda w: w["bbox"][0])) for y, h, parts in rows]


def _cells(parts):
    cells = []
    previous_char = 0
    for word in parts:
        left, _, right, _ = word["bbox"]
        text = word["text"]
        char = (right - left) / max(1, len(text))
        confidence = word.get("confidence", word.get("mean_confidence", 100))
        if cells and left - cells[-1].right <= max(.011, 2.2 * min(char, previous_char)):
            last = cells[-1]
            cells[-1] = Cell(last.left, max(last.right, right), last.text + " " + text,
                             min(last.confidence, confidence))
        else:
            cells.append(Cell(left, right, text, confidence))
        previous_char = char
    return cells


def _assigned_values(headers, values):
    # A high score and a clear lead are both necessary. Abstain on ties/collisions.
    model = _model()
    centres = [(cell.left + cell.right) / 2 for cell in headers]
    spacing = [min(abs(x - y) for j, y in enumerate(centres) if i != j) for i, x in enumerate(centres)]
    matches = [[] for _ in headers]
    for cell in values:
        scores = []
        for i, header in enumerate(headers):
            features = alignment_features(header[:2], cell[:2], max(.001, spacing[i]))
            scores.append((model["intercept"] + sum(w * x for w, x in zip(model["weights"], features)), i))
        (best, index), (runner_up, _) = sorted(scores, reverse=True)[:2]
        if best >= 2.2 and best - runner_up >= 2.2:  # log odds of about 9:1
            legible = min(cell.confidence, headers[index].confidence) >= 65
            matches[index].append(cell.text if legible else None)
    return [items[0] if len(items) == 1 else None for items in matches]


def _project_pair(band, following):
    y, height, parts = band
    next_y, next_height, next_parts = following
    if next_y - y > 3.5 * max(height, next_height):
        return None
    headers = _cells(parts)
    if not 2 <= len(headers) <= 8:
        return None
    titles = [cell.text.strip(" :：") for cell in headers]
    is_heading = _heading_pattern().fullmatch
    if not all(is_heading(title) for title in titles) or len(set(t.casefold() for t in titles)) != len(titles):
        return None
    cells = _cells(next_parts)
    if any(is_heading(c.text.strip(" :：")) or re.search("[:：]", c.text) for c in cells):
        return None
    values = _assigned_values(headers, cells)
    # An explicit blank prevents the text parsers from taking the next heading as a value.
    return [f"{title}: {value or EMPTY_CELL}" for title, value in zip(titles, values)]


def _row_blocks(words):
    bands = _bands(words)
    index = 0
    while index < len(bands):
        band = bands[index]
        parts = band[2]
        index += 1
        projected = _project_pair(band, bands[index]) if index < len(bands) else None
        if projected:
            yield parts + bands[index][2], projected
            index += 1
        else:
            yield parts, None


def visual_rows(words):
    """Reassemble a single region in visual order, expanding confirmed tables."""
    rows = []
    for parts, projected in _row_blocks(words):
        rows.extend(projected or [" ".join(word["text"] for word in parts)])
    return rows


def column_text(data):
    """Replace only table lines. Retain OCR order and boundaries everywhere else."""
    pages = {}
    for line in data.get("lines", []):
        pages.setdefault(line.get("page", 1), []).append(line)
    output = []
    any_tables = False
    for lines in pages.values():
        parts = [word for line in lines for word in (line.get("words") or [line])
                 if word.get("text") and len(word.get("bbox", [])) == 4]
        block_by_word = {}
        for members, projected in _row_blocks(parts):
            if projected:
                block_by_word.update((id(word), projected) for word in members)
        emitted = set()
        for line in lines:
            words = line.get("words") or [line]
            block = block_by_word.get(id(words[0]))
            if block is None or any(block_by_word.get(id(w)) is not block for w in words):
                output.append(line.get("text", ""))
            elif id(block) not in emitted:
                emitted.add(id(block))
                output.extend(block)
                any_tables = True
    return "\n".join(output) if any_tables else None
