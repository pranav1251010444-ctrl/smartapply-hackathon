"""Train on synthetic box coordinates only. Run from backend with -m ml.train.train_column_alignment."""
import json
from pathlib import Path
import random

from sklearn.linear_model import LogisticRegression

from ml.features.column_geometry import alignment_features


def training_pairs(seed, layouts):
    rng = random.Random(seed)
    for _ in range(layouts):
        columns = rng.randint(2, 5)
        widths = [rng.uniform(.7, 1.3) / columns for _ in range(columns)]
        headers, cells = [], []
        edge = 0
        for width in widths:
            align = rng.choice((0, 0, .5, 1))
            for group in (headers, cells):
                span = width * rng.uniform(.16, .87)
                start = edge + (width - span) * align + width * rng.uniform(-.035, .035)
                group.append((start, start + span))
            edge += width
        centers = [(a + b) * .5 for a, b in headers]
        for i, header in enumerate(headers):
            spacing = min(abs(centers[i] - x) for j, x in enumerate(centers) if i != j)
            for j, cell in enumerate(cells):
                yield alignment_features(header, cell, spacing), i == j
            # Nearby distractors in the gutter overlap neither column reliably.
            gutter = header[1] + spacing * rng.uniform(.10, .38)
            yield alignment_features(header, (gutter, gutter + spacing * .18), spacing), False


def train():
    rows, truth = zip(*training_pairs(8692, 2400))
    model = LogisticRegression(max_iter=300, C=2).fit(rows, truth)
    weights = {
        "intercept": round(model.intercept_[0], 8),
        "weights": [round(x, 8) for x in model.coef_[0]],
    }
    out = Path(__file__).resolve().parents[1] / "models" / "column_alignment.json"
    out.write_text(json.dumps(weights, indent=2) + "\n", encoding="utf-8")
    features, labels = zip(*training_pairs(30721, 600))
    accepted = model.predict_proba(features)[:, 1] >= .9
    correct = sum(bool(p) and t for p, t in zip(accepted, labels))
    print(f"{len(rows)} training pairs; unseen pairs at threshold 0.90: "
          f"precision {correct/sum(accepted):.3%}, recall {correct/sum(labels):.3%}")


if __name__ == "__main__":
    train()
