"""Test exact stretch bands, repeated cells or opaque icon patches for reuse."""

import argparse
import hashlib
import json
from pathlib import Path

from PIL import Image, UnidentifiedImageError


def cuts(image, block=1):
    """Protect both corners at each end, then guard the flat band from filtering."""
    if type(block) is not int or block < 1:
        raise ValueError("invalid compression block extent")
    width, height = image.size
    middle = width // 2

    def column(x):
        return image.crop((x, 0, x + 1, height)).tobytes()

    center = column(middle)
    left, right = middle, middle + 1
    while left and column(left - 1) == center:
        left -= 1
    while right < width and column(right) == center:
        right += 1
    if right - left <= 3 or left > (width - 1) // 2:
        raise ValueError("no compressible band across the center")
    # Keep every block touching nonconstant pixels, plus a flat texel on
    # either side of the stretch region. The two ends may be different.
    return round_up(left, block) + 1, round_up(width - right, block) + 1


def round_up(value, unit):
    return (value + unit - 1) // unit * unit


def resize_middle(image, start, end, width):
    height = image.height
    result = Image.new("RGBA", (width, height))
    result.paste(image.crop((0, 0, start, height)))
    result.paste(image.crop((start, 0, start + 1, height)).resize(
        (width - start - end, height), Image.Resampling.NEAREST), (start, 0))
    result.paste(image.crop((image.width - end, 0, image.width, height)), (width - end, 0))
    return result


def transpose(image):
    return image.transpose(Image.Transpose.TRANSPOSE)


def period(image):
    for step in range(1, image.width // 2 + 1):
        if image.width % step:
            continue
        a = image.crop((0, 0, image.width - step, image.height))
        b = image.crop((step, 0, image.width, image.height))
        if a.tobytes() == b.tobytes():
            return step
    return image.width


def compact(image, mode, block=(1, 1)):
    """Use the resolved block footprint. Offline 1x1 samples are provisional."""
    width, height = image.size
    if mode == "slice":
        bx, by = block
        left, right = cuts(image, bx)
        top, bottom = cuts(transpose(image), by)
        w = round_up(left + right + 1, bx)
        h = round_up(top + bottom + 1, by)
        if w > width or h > height or (w, h) == image.size:
            raise ValueError("guarded blocks leave no smaller two-axis sample")
        horizontal = resize_middle(image, left, right, w)
        part = transpose(resize_middle(transpose(horizontal), top, bottom, h))
        rows = transpose(resize_middle(transpose(part), top, bottom, height))
        restored = resize_middle(rows, left, right, width)
        border = [left, bottom, right, top]
    elif mode == "tile":
        x, y = period(image), period(transpose(image))
        if (x, y) == image.size:
            raise ValueError("no exact whole-cell repetition")
        part = image.crop((0, 0, x, y))
        # A whole number of identical cells is required on both axes.
        strip = Image.new("RGBA", (width, y))
        for offset in range(0, width, x):
            strip.paste(part, (offset, 0))
        restored = Image.new("RGBA", image.size)
        for offset in range(0, height, y):
            restored.paste(strip, (0, offset))
        border = [0] * 4
    else:
        raise ValueError("unknown mode")
    if restored.tobytes() != image.tobytes():
        raise ValueError("RGBA round-trip mismatch")
    return part, border


def read_png(path):
    with Image.open(path) as source:
        if source.format != "PNG" or source.mode not in {"RGB", "RGBA"} or source.is_animated:
            raise ValueError("expected one RGB or RGBA PNG")
        with path.open("rb") as stream:
            if stream.read(25)[24] != 8:
                raise ValueError("expected 8-bit channels")
        return source.convert("RGBA")


def split_icon(image, side):
    """Isolate an opaque center patch. Its antialiasing still belongs to this matte."""
    width, height = image.size
    if width != height or not 2 < side < width or (width - side) % 2:
        raise ValueError("expected a smaller centered square with matching parity")
    edge = (width - side) // 2
    patch = image.crop((edge, edge, width - edge, width - edge))
    if patch.getchannel("A").getextrema() != (255, 255):
        raise ValueError("center intersects transparency")
    matte = patch.getpixel((0, 0))
    ring = patch.copy()
    ring.paste(matte, (1, 1, side - 1, side - 1))
    if ring.getcolors(1) is None:
        raise ValueError("keep a full guard pixel of matte around the icon")
    alpha = image.getchannel("A")
    plate = Image.new("RGBA", image.size, matte)
    plate.putalpha(alpha)
    # A white mask times the vertex tint reproduces one solid color.
    mask = Image.new("RGBA", image.size, "white")
    mask.putalpha(alpha)
    plate.paste((0, 0, 0, 0), mask=alpha.point(lambda value: 255 if value == 0 else 0))
    plate.paste(patch, (edge, edge))
    if image.tobytes() != plate.tobytes():
        raise ValueError("nonuniform backing or detail outside the patch")
    return mask, patch, "#%02x%02x%02x" % matte[:3]


def gradient_strip(image, max_error=0):
    """Find one constant axis. Approximate candidates require a separate visual review."""
    import numpy as np

    if image.mode != "RGBA" or min(image.size) < 2:
        raise ValueError("expected an RGBA surface larger than a line")
    if type(max_error) is not int or not 0 <= max_error <= 6:
        raise ValueError("gradient max error must be an integer from 0 to 6")
    if image.getcolors(1) is not None or not image.getchannel("A").getbbox():
        raise ValueError("flat or invisible image")
    candidates = []
    for column in (True, False):
        # Bound the temporary arrays even for large transparent backgrounds.
        width, height = image.size if column else image.size[::-1]
        scan = []
        peak = 0
        exact = True
        for start in range(0, height, 32):
            stop = min(start + 32, height)
            band = (image.crop((0, start, width, stop)) if column else
                    transpose(image.crop((start, 0, stop, width))))
            samples = np.asarray(band, dtype=np.int32)
            line = samples[:, :1].copy()
            if np.any(samples != line):
                if not max_error:
                    break
                exact = False
                alpha = samples[:, :, 3:]
                total = alpha.sum(axis=1, keepdims=True)
                weighted = (samples[:, :, :3] * alpha).sum(axis=1, keepdims=True)
                line[:, :, :3] = np.where(total > 0, (weighted + total // 2) // np.maximum(total, 1),
                                           line[:, :, :3])
                line[:, :, 3:] = (total + width // 2) // width
                # Check every pixel including the ends. White and black bound all
                # solid backgrounds in this source-space straight-alpha test.
                delta = samples[:, :, :3] * alpha - line[:, :, :3] * line[:, :, 3:]
                error = max(int(abs(delta).max()), int(abs(delta - 255 * (alpha - line[:, :, 3:])).max()),
                            int(abs(alpha - line[:, :, 3:]).max()) * 255)
                peak = max(peak, (error + 254) // 255)
                if peak > max_error:
                    break
            scan.append(line.astype(np.uint8))
        else:
            strip = Image.fromarray(np.concatenate(scan))
            if strip.getcolors(1) is None:
                candidates.append((strip if column else transpose(strip), dict(
                    wrapU="Repeat" if column else "Clamp", wrapV="Clamp" if column else "Repeat",
                    exactRGBA=exact, maxCompositeError=peak, renderMode="Simple")))
    if len(candidates) != 1:
        raise ValueError("no unique one-axis gradient within the error limit")
    return candidates[0]


def extract(inputs, output, mode, side=0, *, max_error=0):
    """Keep game files read-only and count each resulting texture just once."""
    inputs = list(dict.fromkeys(Path(path).resolve(strict=True) for path in inputs))
    output.mkdir(parents=True, exist_ok=False)
    items, rejected, parts = [], [], {}

    def save(part, role, border=()):
        key = (role, part.size, tuple(border), hashlib.sha256(part.tobytes()).digest())
        if key not in parts:
            name = f"{role}-{len(parts) + 1}.png"
            part.save(output / name, optimize=True)
            parts[key] = name
        return parts[key]

    for path in inputs:
        extra = {}
        try:
            source = read_png(path)
            if mode == "gradient":
                part, extra = gradient_strip(source, max_error)
                border = [0] * 4
            elif mode == "icon":
                mask, part, tint = split_icon(source, side)
                border = [0] * 4
                extra = {"mask": save(mask, "mask"), "tint": tint}
            else:
                part, border = compact(source, mode)
        except (ValueError, UnidentifiedImageError) as error:
            rejected.append({"source": str(path), "reason": str(error)})
            continue
        payload = path.read_bytes()
        items.append({"source": str(path), "sha256": hashlib.sha256(payload).hexdigest(),
                      "original": source.size, "part": save(part, mode, border),
                      "size": part.size, "border": border, "pngBytes": len(payload), **extra})
    report = {"mode": mode, "items": items, "rejected": rejected, "status": "unverified",
              "inputBytes": sum(item["pngBytes"] for item in items),
              "outputBytes": sum((output / name).stat().st_size for name in parts.values())}
    (output / "plan.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("slice", "tile", "icon", "gradient"))
    parser.add_argument("png", type=Path, nargs="+")
    parser.add_argument("--output", required=True, type=Path, help="New scratch directory")
    parser.add_argument("--side", type=int, help="Centered opaque icon patch, including the matte guard")
    parser.add_argument("--max-error", type=int, default=0, choices=range(7),
                        help="Allow a bounded gradient trial in 8-bit levels. Default requires exact RGBA.")
    args = parser.parse_args()
    if (args.mode == "icon") != (args.side is not None):
        parser.error("--side is required only for icon")
    if args.max_error and args.mode != "gradient":
        parser.error("--max-error is only valid for gradient")
    plan = extract(args.png, args.output, args.mode, args.side, max_error=args.max_error)
    print(json.dumps(plan, indent=2))
    if not plan["items"]:
        raise SystemExit(1)
