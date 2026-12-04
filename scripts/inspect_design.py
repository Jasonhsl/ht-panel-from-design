"""Measure the supplied raster and check a drawing against its uncropped canvas."""
import argparse
import hashlib
import json
import math
import sys
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageColor


def inspect(source, scale, drawing=None):
    if not math.isfinite(scale) or scale <= 0:
        raise ValueError("scale must be finite and positive")
    source_bytes = source.read_bytes()
    with Image.open(BytesIO(source_bytes)) as image:
        size = list(image.size)
        alpha = image.convert("RGBA").getchannel("A")
        histogram = alpha.histogram()
        result = {
            "source": source.name,
            "sha256": hashlib.sha256(source_bytes).hexdigest(),
            "pixelSize": size,
            "designScale": scale,
            "logicalSize": [n / scale for n in size],
            "alphaRange": list(alpha.getextrema()),
            "transparentPixels": histogram[0],
            "partialAlphaPixels": sum(histogram[1:255]),
            "visibleBoundsPx": alpha.getbbox(),
        }
    issues = []
    if drawing is not None:
        data = json.loads(drawing.read_text(encoding="utf-8-sig"))
        rect = data.get("contentRect", {})
        dimensions = [rect.get(key) for key in ("width", "height")]
        result["drawing"] = {"file": drawing.name, "contentRect": rect}
        if not all(type(v) in (float, int) and math.isfinite(v) and math.isclose(v * scale, px, abs_tol=1e-6, rel_tol=0)
                   for v, px in zip(dimensions, size)):
            issues.append("contentRect at the requested scale differs from the source canvas")
        background = data.get("p", {}).get("background")
        if isinstance(background, str) and result["alphaRange"][0] < 255:
            opacity = css_opacity(background)
            if opacity is not None and round(opacity * 255) > result["alphaRange"][0]:
                issues.append("the drawing background is more opaque than the most transparent source pixels")
            elif opacity is None:
                result["backgroundNote"] = "Check this background expression on the actual rendered image."
    result["issues"] = issues
    return result


def css_opacity(css):
    css = css.strip().lower()
    if css == "transparent":
        return 0.0
    if css.startswith(("rgba(", "rgb(")) and css.endswith(")"):
        args = css[css.index("(") + 1:-1]
        if "/" in args:
            alpha = args.rsplit("/", 1)[1].strip()
        elif args.count(",") == 3:
            alpha = args.rsplit(",", 1)[1].strip()
        elif css.startswith("rgb("):
            return 1.0
        else:
            return None
        try:
            n = float(alpha.rstrip("%")) / (100 if alpha.endswith("%") else 1)
            return max(0.0, min(1.0, n)) if math.isfinite(n) else None
        except ValueError:
            return None
    try:
        return ImageColor.getcolor(css, "RGBA")[3] / 255
    except ValueError:
        return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Original user-supplied design image")
    parser.add_argument("--scale", type=float, required=True, help="Source pixels per HT logical unit")
    parser.add_argument("--drawing", type=Path, help="Optional displays/...json to check")
    parser.add_argument("--out", type=Path, help="Optional JSON report in the task directory")
    args = parser.parse_args()
    report = inspect(args.source, args.scale, args.drawing)
    content = json.dumps(report, ensure_ascii=False, indent=2)
    if args.out:
        inputs = [args.source] + ([args.drawing] if args.drawing else [])
        if any(args.out.resolve() == p.resolve() or (args.out.exists() and args.out.samefile(p)) for p in inputs):
            raise ValueError("Choose a report path different from the inputs")
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(content + "\n", encoding="utf-8")
    print(content)
    return int(bool(report["issues"]))


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError) as error:
        sys.exit(str(error))

