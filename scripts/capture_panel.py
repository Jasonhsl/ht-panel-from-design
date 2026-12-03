"""Render HT drawing and symbol previews with the user's local, authorized browser runtime."""
import argparse
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
import json
import math
import mimetypes
from pathlib import Path
import re
import sys
import threading
from urllib.parse import unquote, urlsplit

from PIL import Image
from playwright.sync_api import sync_playwright


RUNTIME = Path(__file__).with_name('preview_runtime.js')


def local_file(root, key):
    if not root or '\\' in key or ':' in key:
        return None
    candidate = (root / key).resolve()
    return candidate if candidate.is_relative_to(root) and candidate.is_file() else None


@contextmanager
def serve(args):
    head = re.search(r'<head\b[^>]*>(.*?)</head\s*>', args.head.read_text(encoding='utf-8-sig'), re.I | re.S)
    if not head:
        raise ValueError('--head requires local HTML with a complete <head>...</head>.')
    style = '<style>html,body{margin:0!important;width:100%;height:100%;background:transparent!important;overflow:hidden}</style>'
    html = ('<!doctype html><html><head><base href="/"><link rel="icon" href="data:,">'+head[1]+style+
            '</head><body><script src="/__panel_runtime.js"></script></body></html>').encode()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            key = unquote(urlsplit(self.path).path).lstrip('/')
            if not key:
                body, mime = html, 'text/html; charset=utf-8'
            elif key == '__panel_runtime.js':
                body, mime = RUNTIME.read_bytes(), 'text/javascript; charset=utf-8'
            else:
                file = local_file(args.staging, key) or local_file(args.public_root, key)
                parts = key.split('/')
                if not file and args.storage_root and len(parts) >= 3 and parts[1] == '系统库':
                    file = local_file(args.storage_root, '/'.join([parts[1], parts[0], *parts[2:]]))
                if not file:
                    return self.send_error(404)
                body = file.read_bytes()
                mime = mimetypes.guess_type(file.name)[0] or 'application/octet-stream'
            self.send_response(200)
            self.send_header('Content-Type', mime)
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            try:
                self.wfile.write(body)
            except (ConnectionResetError, BrokenPipeError, ConnectionAbortedError):
                pass

        def log_message(self, *unused):
            pass

    with ThreadingHTTPServer(('127.0.0.1', 0), Handler) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f'http://127.0.0.1:{server.server_port}'
        finally:
            server.shutdown()
            thread.join()


def documents(root, folder):
    docs = {}
    for path in sorted((root / folder).rglob('*.json')):
        key = path.relative_to(root).as_posix()
        if not local_file(root, key):
            raise ValueError(f'Document escapes staging: {key}')
        docs[key] = json.loads(path.read_text(encoding='utf-8-sig'))
    return docs


def canvas_rect(doc, key):
    r = doc.get('contentRect')
    if not isinstance(r, dict):
        raise ValueError(f'{key} requires an explicit contentRect for registered capture.')
    try:
        rect = [float(r[k]) for k in ('x', 'y', 'width', 'height')]
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError(f'{key} has invalid contentRect') from error
    if not all(math.isfinite(v) for v in rect) or min(rect[2:]) <= 0:
        raise ValueError(f'{key} has empty or nonfinite contentRect {rect}.')
    return rect


def destination(root, key):
    target = (root / Path(key).with_suffix('.png')).resolve()
    if not target.is_relative_to(root):
        raise ValueError(f'Output escapes its root: {key}')
    return target


def encoded_preview(image, max_size):
    result = image.copy()
    result.thumbnail((max_size, max_size), Image.Resampling.LANCZOS)
    out = BytesIO()
    result.save(out, format='PNG')
    return out.getvalue()


def screenshot(page, rect, zoom, args, *, thumbnail=False):
    pixels = [v * zoom for v in rect[2:]]
    if not thumbnail and any(not math.isclose(v, round(v), abs_tol=1e-6, rel_tol=0) for v in pixels):
        raise ValueError(f'Capture scale {zoom} does not give whole pixel dimensions for {rect}.')
    viewport = {key: max(1, math.ceil(round(v, 8))) for key, v in zip(('width', 'height'), pixels)}
    page.set_viewport_size(viewport)
    page.evaluate('([r,z])=>panelPreview.fit(r,z)', [rect, zoom])
    page.wait_for_load_state('networkidle')
    page.evaluate('panelPreview.ready()')
    if args.settle_ms:
        page.wait_for_timeout(args.settle_ms)
    page.evaluate('([r,z])=>panelPreview.fit(r,z)', [rect, zoom])
    page.evaluate('panelPreview.ready()')
    actual = page.evaluate('panelPreview.view.getZoom()')
    if not math.isclose(actual, zoom, rel_tol=1e-5):
        raise ValueError(f'GraphView zoom is {actual}; requested {zoom}. Check host zoom limits.')
    raw = page.screenshot(omit_background=True, animations='disabled')
    with Image.open(BytesIO(raw)) as im:
        return im.convert('RGBA')


def run(args):
    drawings = documents(args.staging, 'displays')
    symbols = documents(args.staging, 'symbols')
    if not drawings:
        raise ValueError('No displays/**/*.json in staging.')
    rects = {key: canvas_rect(doc, key) for key, doc in drawings.items()}
    if args.shots:
        args.shots.mkdir(parents=True, exist_ok=True)
    previews, report, reps = {}, {'drawings': {}, 'symbols': {}}, {}
    with serve(args) as origin, sync_playwright() as pw:
        launch = {'executable_path': str(args.chrome)} if args.chrome else {}
        browser = pw.chromium.launch(**launch)
        try:
            ctx = browser.new_context(device_scale_factor=1, service_workers='block')
            errors = []
            def route(request):
                parsed = urlsplit(request.request.url)
                if parsed.scheme in ('data', 'blob', 'about') or f'{parsed.scheme}://{parsed.netloc}' == origin:
                    request.continue_()
                else:
                    errors.append('External request blocked: ' + parsed.netloc + parsed.path)
                    request.abort()
            ctx.route('**/*', route)
            ctx.route_web_socket('**/*', lambda ws: ws.close())
            pages = {}
            def open_page():
                page = ctx.new_page()
                page.set_default_timeout(args.timeout * 1000)
                page.on('pageerror', lambda error: errors.append(str(error)))
                page.on('response', lambda r: errors.append(f'{r.status} {unquote(urlsplit(r.url).path)}') if r.status >= 400 else None)
                page.goto(origin + '/')
                if not page.evaluate('!!window.panelPreview'):
                    raise ValueError('Runtime failed to initialize with supplied head. ' + ' | '.join(errors[-5:]))
                return page

            for key, rect in rects.items():
                page = pages[key] = open_page()
                # deserialize has its own callback; a missing symbol must not leave a capture hanging.
                page.evaluate('url=>{window.__drawReady=false;panelPreview.load(url).then(()=>window.__drawReady=true)}', '/' + key)
                try:
                    page.wait_for_function('window.__drawReady')
                except Exception as error:
                    raise ValueError(f'Deserialization failed for {key}. ' + ' | '.join(errors[-5:])) from error
                image = screenshot(page, rect, args.scale, args)
                if not image.getchannel('A').getbbox():
                    raise ValueError('Drawing rendered fully transparent: ' + key)
                previews[key] = encoded_preview(image, args.thumb_size)
                report['drawings'][key] = {'contentRect': rect, 'sizePx': list(image.size), 'sdk': page.evaluate('ht.Default.getVersion()')}
                if args.shots:
                    path = destination(args.shots, key)
                    path.parent.mkdir(parents=True, exist_ok=True)
                    image.save(path)
                for row in page.evaluate('panelPreview.inventory()'):
                    name = row['image'].lstrip('/')
                    if name in symbols:
                        reps.setdefault(name, []).append((key, row))
            orphan_page = None
            for key, symbol in symbols.items():
                candidates = sorted(reps.get(key, []), key=lambda pair: not pair[1]['visible'])
                choices = candidates or [(None, None)]
                preferred = None
                for drawing, row in choices:
                    if row is not None:
                        page = pages[drawing]
                        rect = page.evaluate('i=>panelPreview.isolate(i)', row['index'])
                        source = {'drawing': drawing, 'tag': row['tag'], 'visibleAtLoad': row['visible']}
                    else:
                        if not orphan_page:
                            orphan_page = open_page()
                        page = orphan_page
                        defaults = {b['attr']: b['defaultValue'] for b in symbol.get('dataBindings', []) if 'attr' in b and 'defaultValue' in b}
                        rect = page.evaluate('o=>panelPreview.orphan(o)', {'path': key, 'width': symbol.get('width', 100),
                            'height': symbol.get('height', 100), 'attributes': defaults})
                        source = {'representative': 'standalone-defaults'}
                    if not rect or min(rect[2:]) <= 0:
                        raise ValueError('Cannot frame symbol: ' + key)
                    zoom = min(args.scale, args.thumb_size / max(rect[2:]))
                    image = screenshot(page, rect, zoom, args, thumbnail=True)
                    source['transparent'] = not bool(image.getchannel('A').getbbox())
                    if preferred is None:
                        preferred = (image, source)
                    if not source['transparent']:
                        preferred = (image, source)
                        break
                image, source = preferred
                if source['transparent']:
                    print('Transparent symbol preview; inspect its sample state:', key)
                previews[key] = encoded_preview(image, args.thumb_size)
                report['symbols'][key] = source
            if errors:
                raise ValueError('Browser errors: ' + ' | '.join(dict.fromkeys(errors)))
        finally:
            browser.close()
    # Only replace thumbnails after all captures are valid. Preflight every destination first.
    targets = [(destination(args.staging, key), data) for key, data in previews.items()]
    for target, data in targets:
        target.write_bytes(data)
    if args.shots:
        (args.shots / 'capture.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'{len(drawings)} drawing previews, {len(symbols)} symbol previews')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('staging', type=Path, help='Working copy containing displays/, symbols/ and assets/')
    p.add_argument('--public-root', type=Path, required=True, help='Local project web root containing authorized HT runtime')
    p.add_argument('--head', type=Path, required=True, help='Local HTML containing the working project runtime initialization in its head')
    p.add_argument('--storage-root', type=Path, help='Optional storage containing 系统库/symbols and sibling categories')
    p.add_argument('--chrome', type=Path, help='Installed Chromium/Chrome executable; default uses Playwright Chromium')
    p.add_argument('--shots', type=Path, help='Directory outside staging for full-size drawing captures and provenance')
    p.add_argument('--scale', type=float, default=2, help='Screen pixels per logical HT unit')
    p.add_argument('--thumb-size', type=int, default=256, help='Maximum thumbnail side in pixels')
    p.add_argument('--settle-ms', type=int, default=200, help='Additional wait after assets and fonts settle')
    p.add_argument('--timeout', type=int, default=30, help='Browser operation timeout in seconds')
    args = p.parse_args()
    for k in ('staging', 'public_root', 'storage_root', 'shots'):
        if getattr(args, k):
            setattr(args, k, getattr(args, k).resolve())
    if args.shots and (args.shots.is_relative_to(args.staging) or args.staging.is_relative_to(args.shots)):
        p.error('--shots and staging must be separate directories.')
    if not math.isfinite(args.scale) or args.scale <= 0 or args.thumb_size < 1 or args.settle_ms < 0 or args.timeout < 1:
        p.error('Invalid scale, thumbnail size, settle time, or timeout.')
    try:
        run(args)
    except Exception as error:
        print(str(error), file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
