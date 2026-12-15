"""Generate a standalone SVG from saved benchmark summary JSON files."""

import argparse
import html
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("offline", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    stats = [json.loads(path.read_text(encoding="utf-8")) for path in (args.baseline, args.offline)]
    markup = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="800" height="420" viewBox="0 0 800 420" role="img"',
        ' aria-label="Simulator benchmark for baseline and V2 offline assistant">',
        '<rect width="800" height="420" fill="#f5f7fa"/>',
        '<style>text{font-family:system-ui,sans-serif;fill:#172c3c;font-size:14px}'
        '.title{font-weight:700;font-size:23px}.legend{font-size:15px}</style>',
        '<text class="title" x="24" y="38">Smart home assistant · simulator benchmark</text>',
        '<rect x="26" y="57" width="14" height="14" fill="#386691"/><text class="legend" x="48" y="69">Baseline</text>',
        '<rect x="160" y="57" width="14" height="14" fill="#28775f"/><text class="legend" x="182" y="69">V2 offline</text>',
    ]
    for index, (label, key) in enumerate((
        ("Intent accuracy", "intent_accuracy"), ("Exact action plan", "exact_plan_accuracy"),
        ("Slot F1", "slot_f1"), ("Invalid rejection", "invalid_rejection"),
    )):
        y = 106 + 64 * index
        markup.append(f'<text x="24" y="{y + 18}">{html.escape(label)}</text>')
        for row, (summary, color) in enumerate(zip(stats, ("#386691", "#28775f"))):
            value = summary[key]
            position = y + 22 * row
            width = 495 * value
            markup.extend([
                f'<rect x="208" y="{position}" width="{width:.2f}" height="15" rx="3" fill="{color}"/>',
                f'<text x="{217 + width:.1f}" y="{position + 12}">{value:.1%}</text>',
            ])
    one, two = (stat["elapsed_ms"]["p95"] for stat in stats)
    markup.append(f'<text x="24" y="397">In-process P95: {one:.2f} ms baseline / {two:.2f} ms V2 offline. 169 prompts.</text>')
    args.output.write_text("\n".join([*markup, "</svg>"]) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
