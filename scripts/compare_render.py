"""Compare a reference raster to a real HT capture, without resize, crop, or alignment."""
import argparse
import hashlib
import json
import math
import sys
from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image


def load_image(path):
    raw = path.read_bytes()
    with Image.open(BytesIO(raw)) as im:
        profile = im.info.get('icc_profile', b'')
        info = {'file': path.name, 'sizePx': list(im.size), 'alphaChannel': im.mode in ('RGBA', 'LA') or 'transparency' in im.info,
                'profileSha256': hashlib.sha256(profile).hexdigest() if profile else None,
                'sha256': hashlib.sha256(raw).hexdigest()}
        return np.array(im.convert('RGBA')), info


def mattes(rgba):
    alpha = rgba[:, :, 3].astype(np.int16)
    # uint16 exactly represents 255*255 + 127. int16 thereafter allows signed differences.
    black = ((rgba[:, :, :3].astype(np.uint16) * alpha[:, :, None].astype(np.uint16) + 127) // 255).astype(np.int16)
    white = black + 255 - alpha[:, :, None]
    return black, white, alpha


def pixel_metrics(delta, active, alpha_diff, tolerance):
    count = int(active.sum())
    different = delta > tolerance
    changed = int(different.sum())
    return {'visibleUnionPx': count, 'changedAnyPx': int(np.count_nonzero(delta)), 'changedAboveTolerancePx': changed,
            'changedPercentVisible': round(100 * changed / count, 3) if count else None,
            'meanMaxChannelErrorVisible': round(float(delta[active].mean()), 3) if count else None,
            'maxChannelError': int(delta.max()), 'maxAlphaError': int(alpha_diff.max())}


def logical_box(rect, scale, width, height):
    if not isinstance(rect, list) or len(rect) != 4 or not all(type(n) in (int, float) and math.isfinite(n) for n in rect):
        raise ValueError(f'Invalid logical rectangle {rect!r}. Expected [x, y, width, height].')
    x, y, w, h = rect
    box = [math.floor(x * scale), math.floor(y * scale), math.ceil((x + w) * scale), math.ceil((y + h) * scale)]
    if w <= 0 or h <= 0 or box[0] < 0 or box[1] < 0 or box[2] > width or box[3] > height:
        raise ValueError(f'Region outside canvas or empty: {rect!r} -> {box!r}')
    return box


def region_metrics(box, delta, active, alpha_diff, tolerance):
    x1, y1, x2, y2 = box
    section = np.s_[y1:y2, x1:x2]
    return {'boxPxXYXY': box, **pixel_metrics(delta[section], active[section], alpha_diff[section], tolerance)}


def difference_bounds(mask):
    x = np.flatnonzero(mask.any(axis=0))
    if not x.size:
        return None
    y = np.flatnonzero(mask.any(axis=1))
    return [int(x[0]), int(y[0]), int(x[-1]) + 1, int(y[-1]) + 1]


def write_diff(path, delta, white, black):
    # On a dim neutral composite, error magnitude changes from red through yellow.
    backdrop = (white + black) // 2
    gray = (backdrop.mean(axis=2) * .27 + 10).astype(np.uint8)
    picture = np.repeat(gray[:, :, None], 3, axis=2)
    magnitude = np.minimum(delta.astype(np.int32) * 4, 255)
    changed = delta > 0
    picture[:, :, 0][changed] = np.maximum(60, magnitude[changed])
    picture[:, :, 1][changed] = np.maximum(0, magnitude[changed] - 100)
    picture[:, :, 2][changed] = 0
    Image.fromarray(picture).save(path)


def compare(args, report):
    ref, report['reference'] = load_image(args.reference)
    shot, report['actual'] = load_image(args.actual)
    same_file = args.reference.samefile(args.actual)
    same_bytes = report['reference']['sha256'] == report['actual']['sha256']
    expected = args.reference_sha256.lower() if args.reference_sha256 is not None else None
    pinned = expected == report['reference']['sha256'] if expected is not None else None
    report['inputEvidence'] = {'sameFile': same_file, 'identicalFileBytes': same_bytes,
                               'expectedReferenceSha256': expected, 'referenceHashMatches': pinned,
                               'pairing': 'same-file' if same_file else 'identical-bytes' if same_bytes else 'distinct-bytes'}
    if expected is not None and (len(expected) != 64 or any(ch not in '0123456789abcdef' for ch in expected)):
        raise ValueError('--reference-sha256 must contain exactly 64 hexadecimal digits.')
    if pinned is False:
        raise ValueError('The reference file does not match the supplied design SHA-256.')
    if same_file:
        report['notes'].append('Self-comparison measures pixel equality only. Use a separately captured HT image for design review.')
        if expected is not None:
            raise ValueError('Design review requires a separate capture. Both inputs refer to the same file.')
    elif same_bytes:
        report['notes'].append('Both files contain identical bytes. Confirm the actual image was captured independently of the design.')
    if ref.shape != shot.shape:
        raise ValueError(f"Canvas size mismatch: reference {report['reference']['sizePx']}, actual {report['actual']['sizePx']}.")
    height, width = ref.shape[:2]
    if args.logical_size:
        expected = [n * args.scale for n in args.logical_size]
        if not all(math.isclose(a, b, rel_tol=0, abs_tol=1e-6) for a, b in zip(expected, [width, height])):
            raise ValueError(f'Logical dimensions times scale give {expected}, capture is {[width, height]}.')
    regions = json.loads(args.regions.read_text(encoding='utf-8-sig')) if args.regions else {}
    if not isinstance(regions, dict):
        raise ValueError('Region file must contain an object mapping names to logical rectangles.')
    boxes = {name: logical_box(rect, args.scale, width, height) for name, rect in regions.items()}

    ref_black, ref_white, ref_alpha = mattes(ref)
    actual_black, actual_white, actual_alpha = mattes(shot)
    alpha_diff = np.abs(ref_alpha - actual_alpha)
    delta = np.maximum(np.max(np.abs(ref_black - actual_black), axis=2),
                       np.max(np.abs(ref_white - actual_white), axis=2))
    delta = np.maximum(delta, alpha_diff)
    active = (ref_alpha > 0) | (actual_alpha > 0)
    report['fullCanvas'] = pixel_metrics(delta, active, alpha_diff, args.tolerance)
    for metadata, black, alpha in [(report['reference'], ref_black, ref_alpha), (report['actual'], actual_black, actual_alpha)]:
        metadata['visiblePx'] = int((alpha > 0).sum())
        metadata['opaquePx'] = int((alpha == 255).sum())
        metadata['uniform'] = bool((alpha == alpha[0, 0]).all() and (black == black[0, 0]).all())
    if report['reference']['profileSha256'] != report['actual']['profileSha256']:
        report['notes'].append('Color profile metadata differ. Confirm both exports use the same sRGB color space.')
    if report['reference']['opaquePx'] != report['actual']['opaquePx'] and (np.all(ref_alpha == 255) or np.all(actual_alpha == 255)):
        report['notes'].append('Only one image is fully opaque. Confirm export backdrop and screenshot alpha settings.')
    report['regions'] = {name: region_metrics(box, delta, active, alpha_diff, args.tolerance) for name, box in boxes.items()}
    tile = max(1, round(args.tile_size * args.scale))
    tiles = []
    for y in range(0, height, tile):
        for x in range(0, width, tile):
            entry = region_metrics([x, y, min(x + tile, width), min(y + tile, height)], delta, active, alpha_diff, args.tolerance)
            if entry['changedAboveTolerancePx']:
                tiles.append(entry)
    report['largestChangedTiles'] = sorted(tiles, key=lambda t: (t['changedAboveTolerancePx'], t['meanMaxChannelErrorVisible']), reverse=True)[:12]
    changed_any = delta > 0
    above_tolerance = delta > args.tolerance
    report['differenceBoundsPxXYXY'] = difference_bounds(above_tolerance)
    report['anyDifferenceBoundsPxXYXY'] = difference_bounds(changed_any)
    if args.regions is not None:
        covered = np.zeros(active.shape, dtype=bool)
        for x1, y1, x2, y2 in boxes.values():
            covered[y1:y2, x1:x2] = True
        outside = ~covered
        outside_tolerance = outside & above_tolerance
        report['regionCoverage'] = {'regionCount': len(boxes), 'coveredVisiblePx': int(np.count_nonzero(covered & active)),
                                    'outsideVisiblePx': int(np.count_nonzero(outside & active)),
                                    'outsideChangedAnyPx': int(np.count_nonzero(outside & changed_any)),
                                    'outsideChangedAboveTolerancePx': int(np.count_nonzero(outside_tolerance)),
                                    'outsideAboveToleranceBoundsPxXYXY': difference_bounds(outside_tolerance)}
    report['differenceImage'] = 'difference.png'
    write_diff(args.out / report['differenceImage'], delta, ref_white, ref_black)
    if report['reference']['uniform'] or report['actual']['uniform']:
        report['status'] = 'insufficient-content'
    elif not np.any(delta):
        report['status'] = 'exact-rendered-pixels'
    else:
        report['status'] = 'review-differences'
    return 0 if report['status'] == 'exact-rendered-pixels' else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('reference', type=Path)
    parser.add_argument('actual', type=Path)
    parser.add_argument('--out', type=Path, required=True, help='Output directory for report.json and difference.png')
    parser.add_argument('--scale', type=float, default=1, help='Capture pixels per logical design unit')
    parser.add_argument('--logical-size', type=float, nargs=2, metavar=('WIDTH', 'HEIGHT'))
    parser.add_argument('--regions', type=Path, help='JSON object of named regions in logical [x,y,width,height] units')
    parser.add_argument('--reference-sha256', help='Pin the original design file by SHA-256 and reject a capture of that same file')
    parser.add_argument('--tile-size', type=float, default=64, help='Tile side in logical design units')
    parser.add_argument('--tolerance', type=int, default=8, help='Count pixels above this 0–255 threshold; exact matching always uses zero')
    args = parser.parse_args()
    dimensions = [args.scale, args.tile_size, *(args.logical_size or [])]
    if not all(math.isfinite(n) and n > 0 for n in dimensions) or not 0 <= args.tolerance <= 255:
        parser.error('Scale, tile size and dimensions must be finite and positive. Tolerance must be between 0 and 255.')
    source_paths = {p.resolve() for p in (args.reference, args.actual, args.regions) if p is not None}
    if any((args.out / name).resolve() in source_paths for name in ('report.json', 'difference.png')):
        parser.error('Choose an output directory that will not overwrite an input.')
    args.out.mkdir(parents=True, exist_ok=True)
    report = {'scale': args.scale, 'logicalSize': args.logical_size, 'tolerance': args.tolerance, 'notes': []}
    try:
        code = compare(args, report)
    except (OSError, ValueError) as err:
        report.update(status='invalid-input', reason=str(err), differenceImage=None)
        code = 2
    (args.out / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False), encoding='utf-8')
    print(report['status'], args.out / 'report.json')
    return code


if __name__ == '__main__':
    sys.exit(main())
