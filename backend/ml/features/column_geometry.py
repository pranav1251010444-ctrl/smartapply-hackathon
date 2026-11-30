"""Horizontal alignment features in units of the distance between column centres."""


def alignment_features(header, cell, spacing):
    left, right = header
    start, end = cell
    overlap = max(0, min(right, end) - max(left, start))
    return (
        abs(left - start) / spacing,
        abs((left + right - start - end) * .5) / spacing,
        abs(right - end) / spacing,
        overlap / max(.00001, min(right - left, end - start)),
    )
