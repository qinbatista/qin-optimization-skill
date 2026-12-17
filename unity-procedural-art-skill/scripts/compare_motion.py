"""Check matched lossless Unity takes. A match still needs visual and cost review."""

import argparse
from functools import reduce
import json
from pathlib import Path

from PIL import Image, ImageChops

CONTEXT = ("subject", "camera", "backdrop", "editor", "platform", "api", "colorSpace")
TIMELINE = ("width", "height", "fps", "frames", "loopStart", "loopFrames", "stopFrame")


def manifest(folder):
    data = json.loads((folder / "take.json").read_bytes())
    if data["schema"] != "qin-procedural-capture/1":
        raise ValueError("Unsupported capture")
    for key in (*CONTEXT, "source", "revision"):
        if not isinstance(data[key], str) or not data[key].strip():
            raise ValueError(f"Missing {key}")
    for key in TIMELINE:
        if type(data[key]) is not int or data[key] < 0:
            raise ValueError(f"Invalid {key}")
    count, stop = data["frames"], data["stopFrame"]
    start, period = data["loopStart"], data["loopFrames"]
    if not (0 < data["fps"] and min(data["width"], data["height"]) > 0 and 2 < stop < count <= 10000):
        raise ValueError("Require the complete pre-stop interval and retirement")
    if period and (period < 3 or start + period >= stop) or not period and start:
        raise ValueError("A loop needs a full period and a repeated live phase before stop")
    required = {"empty.png"} | {f"{i:04d}.png" for i in range(count)}
    if {p.name for p in folder.glob("*.png")} != required:
        raise ValueError(f"Incomplete or extra capture frames in {folder}")
    return data


def load(folder, name, size):
    path = folder / name
    if path.is_symlink():
        raise ValueError(f"Use local captures at {path}")
    with Image.open(path) as image:
        if image.format != "PNG" or image.mode != "RGBA" or image.n_frames != 1 or image.size != size:
            raise ValueError(f"Expected full-size RGBA PNG at {path}")
        with path.open("rb") as stream:
            if stream.read(25)[24] != 8:
                raise ValueError(f"Require native 8-bit RGBA at {path}")
        return image.copy()


def difference(left, right):
    delta = ImageChops.difference(left, right)
    mask = reduce(ImageChops.lighter, delta.split())
    return mask.width * mask.height - mask.histogram()[0], mask.getextrema()[1], mask.getbbox()


def compare(original, candidate):
    if original.samefile(candidate):
        raise ValueError("Capture original and candidate independently")
    a, b = manifest(original), manifest(candidate)
    if (a["source"], a["revision"]) == (b["source"], b["revision"]):
        raise ValueError("Same source revision only tests repeatability")
    for key in (*CONTEXT, *TIMELINE):
        if a[key] != b[key]:
            raise ValueError(f"Mismatched {key}")
    size = a["width"], a["height"]
    empty = load(original, "empty.png", size)
    if empty.tobytes() != load(candidate, "empty.png", size).tobytes():
        raise ValueError("Disabled views differ")
    failures, changed, worst, maximum = [], 0, None, 0
    previous, phase = None, None
    moving = visible = 0
    start, period, stop = a["loopStart"], a["loopFrames"], a["stopFrame"]
    for i in range(a["frames"]):
        name = f"{i:04d}.png"
        if (original / name).samefile(candidate / name):
            raise ValueError(f"Shared source frame at {i}")
        reference = load(original, name, size)
        trial = load(candidate, name, size)
        count, peak, bounds = difference(reference, trial)
        if count:
            if not changed:
                failures.append(f"Different RGBA at frame {i}")
            changed += 1
            maximum = max(peak, maximum)
            if not worst or count > worst["pixels"]:
                worst = dict(frame=i, pixels=count, bounds=bounds)
        if start <= i < (start + period if period else stop):
            visible += reference.tobytes() != empty.tobytes()
            if i > start and reference.tobytes() != previous.tobytes():
                moving += 1
        if period and i == start:
            phase = reference
        if period and i == start + period:
            # Accumulated floating-point phase can change the last bit on an otherwise identical pose.
            if difference(reference, phase)[1] > 2:
                failures.append("Original loop does not return to its registered phase")
        previous = reference
    if not visible or not moving:
        failures.append("Original has no visible movement in the selected interval")
    if previous.tobytes() != empty.tobytes():
        failures.append("Original does not retire")
    return dict(status="keep-original" if failures else "review-in-context", failures=failures,
                subject=a["subject"], backdrop=a["backdrop"], frames=a["frames"], changedFrames=changed,
                maxChannelDelta=maximum, worst=worst, referenceMotionSteps=moving)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--original", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = compare(args.original, args.candidate)
    except (ValueError, KeyError, TypeError, OSError, IndexError, Image.DecompressionBombError) as error:
        parser.exit(2, f"Keep original. Cannot compare these captures: {error}\n")
    print(json.dumps(result))
    return 1 if result["failures"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
