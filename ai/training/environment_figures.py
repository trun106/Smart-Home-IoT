"""Render editable SVG figures directly from scored holdout samples."""

from datetime import datetime
from html import escape


def svg(path, title, elements):
    title = escape(title)
    markup = "\n".join(elements)
    path.write_text(f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 780 395" role="img" aria-label="{title}">
<title>{title}</title>
<rect width="780" height="395" fill="white"/>
<g font-family="system-ui, sans-serif" fill="#172832" font-size="14">
<text x="28" y="32" font-size="19" font-weight="600">{title}</text>
{markup}
</g>
</svg>\n""", encoding="utf-8")


def text(x, y, label):
    return f'<text x="{x:g}" y="{y:g}">{escape(str(label))}</text>'


def rect(x, y, width, height, color):
    return f'<rect x="{x:g}" y="{y:g}" width="{width:g}" height="{height:g}" fill="{color}"/>'


def confusion(results):
    elements = []
    for x, mode in ((75, "pointwise"), (410, "hysteresis")):
        stats = results[mode]
        elements.extend([text(x, 80, mode.capitalize()), text(x, 105, "Actual rows · predicted columns")])
        for index, key in enumerate(("tn", "fp", "fn", "tp")):
            left, top = x + index % 2 * 130, 132 + index // 2 * 92
            elements.append(rect(left, top, 122, 84, "#dceff1" if key in ("tn", "tp") else "#f8e5d5"))
            elements.append(text(left + 28, top + 47, f"{key.upper()}   {stats[key]}"))
    return elements


def histogram(rows):
    high = max(row["score"] for row in rows) or 1
    counts = [[0] * 12 for _ in range(2)]
    for row in rows:
        bucket = min(11, int(row["score"] / high * 12))
        counts[int(row["label"])][bucket] += 1
    maximum = max(map(max, counts))
    elements = axes("Samples per bin", "Standardized distance score", maximum)
    elements.extend([rect(485, 55, 14, 12, "#146878"), text(505, 66, "Normal"),
                     rect(594, 55, 14, 12, "#ad4e20"), text(614, 66, "Anomaly")])
    for index, pair in enumerate(zip(*counts)):
        x = 75 + index * 55
        for group, count in enumerate(pair):
            height = 220 * count / maximum
            elements.append(rect(x + group * 23, 310 - height, 22, height, ("#146878", "#ad4e20")[group]))
        if index % 2 == 0:
            elements.append(text(x, 331, f"{index * high / 12:.2f}"))
    return elements


def axes(y_label, x_label, maximum):
    elements = ['<path d="M68 90 V310 H737" fill="none" stroke="#617782"/>',
                text(70, 79, y_label), text(285, 375, x_label)]
    for i in range(5):
        y = 310 - 55 * i
        elements.append(text(24, y + 4, f"{maximum * i / 4:.3g}"))
        elements.append(f'<line x1="65" x2="737" y1="{y}" y2="{y}" stroke="#c7d4db"/>')
    return elements


def series(rows):
    dates = [datetime.fromisoformat(row["timestamp"]) for row in rows]
    span = (dates[-1] - dates[0]).total_seconds() or 1
    cutoff = rows[0]["threshold"]
    maximum = max(cutoff, *(row["score"] for row in rows)) * 1.1
    elements = axes("Standardized distance score", "Elapsed seconds from first holdout sample", maximum)
    for i in range(5):
        elements.append(text(68 + 162 * i, 331, f"{span * i / 4:.0f}"))
    for threshold, style in ((cutoff, "7 4"), (cutoff * 0.8, "2 5")):
        y = 310 - 220 * threshold / maximum
        elements.append(f'<line x1="68" x2="737" y1="{y:g}" y2="{y:g}" stroke="#ad4e20" stroke-dasharray="{style}"/>')
    elements.append(text(365, 64, f"Trigger {cutoff:.3g} · clear {cutoff * 0.8:.3g}"))
    points = []
    for row, date in zip(rows, dates):
        x = 68 + 660 * (date - dates[0]).total_seconds() / span
        y = 310 - 220 * row["score"] / maximum
        points.append(f"{x:g},{y:g}")
    elements.append(f'<polyline points="{ " ".join(points)}" fill="none" stroke="#146878" stroke-width="2"/>')
    return elements


def figures(directory, results, rows, provenance):
    for room, result in results.items():
        points = [row for row in rows if row["room"] == room]
        if points:
            suffix = f" · {room.replace('_', ' ')} · {provenance.upper()} HOLDOUT"
            svg(directory / f"{room}_confusion.svg", "Confusion matrices" + suffix, confusion(result))
            svg(directory / f"{room}_distribution.svg", "Score distribution" + suffix, histogram(points))
            svg(directory / f"{room}_scores.svg", "Scores and thresholds" + suffix, series(points))
