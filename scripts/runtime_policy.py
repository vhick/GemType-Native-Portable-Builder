"""Conservative Electron migration policy; no silent downgrade or EOL fallback."""
import re

def version(value):
    m = re.fullmatch(r'v?(\d+)\.(\d+)\.(\d+)', value) if isinstance(value, str) else None
    return tuple(map(int, m.groups())) if m else None

def supported_patches(rows):
    if not isinstance(rows, list):
        raise ValueError('ELECTRON_METADATA_INVALID')
    stable = {v for row in rows if isinstance(row, dict) and (v := version(row.get('version')))}
    majors = sorted({v[0] for v in stable}, reverse=True)[:3]
    if len(majors) != 3 or majors != list(range(majors[0], majors[0]-3, -1)):
        raise ValueError('ELECTRON_METADATA_INCOMPLETE')
    return {str(m): '.'.join(map(str, max(v for v in stable if v[0] == m))) for m in majors}

def strings(value):
    if isinstance(value, str): value = [value]
    if not isinstance(value, list) or not all(isinstance(x, str) for x in value):
        raise ValueError('NPM_VERSION_METADATA_INVALID')
    return {x for x in value if version(x)}

def choose_runtime(supported, declared_versions, published_versions, max_major):
    declared, published = strings(declared_versions), strings(published_versions)
    eligible = [v for v in supported.values() if version(v)[0] <= max_major]
    if not eligible: raise ValueError('NO_REVIEWED_SUPPORTED_ELECTRON: review compatibility ceiling')
    within = [v for v in eligible if v in declared]
    # Retain supported upstream family where possible; otherwise migrate to newest reviewed major.
    selected = max(within or eligible, key=version)
    if selected not in published: raise ValueError('ELECTRON_REGISTRY_SYNC_PENDING')
    return selected, 'upstream-compatible' if selected in declared else 'reviewed-migration'

def choose_builder(published, minimum):
    floor = version(minimum)
    candidates = [v for v in strings(published) if version(v)[0] == floor[0] and version(v) >= floor]
    if not candidates: raise ValueError('NO_COMPATIBLE_ELECTRON_BUILDER')
    return max(candidates, key=version)

def check_source(main, popup, settings):
    # These APIs are outside the reviewed contract; fail on drift instead of shimming blindly.
    forbidden = r'\bBrowserView\b|\bremote\s*\.|\.setBrowserView\s*\(|\.addBrowserView\s*\(|\.getBrowserView\s*\(|\.loadURL\s*\(|\.setWindowOpenHandler\s*\(|\.executeJavaScriptInIsolatedWorld\s*\('
    if re.search(forbidden, main): raise ValueError('ELECTRON_API_REVIEW_REQUIRED')
    for html in (popup, settings):
        if re.search(r'<script\b[^>]*\bsrc\s*=|require\s*\([^)]*[\"\'](?:electron/remote|@electron/remote)[\"\']', html, re.I):
            raise ValueError('RENDERER_DEPENDENCY_REVIEW_REQUIRED')


def adapt_clipboard(main):
    """Electron 44 changed the main-process clipboard methods to promises.
    Await works with both old synchronous and new asynchronous methods. Exact
    call counts guard the audited async functions against source drift.
    """
    anchors = {
        'const t = clipboard.readText();':'const t = await clipboard.readText();',
        'const previousClipboard = clipboard.readText();':'const previousClipboard = await clipboard.readText();',
        'clipboard.clear();':'await clipboard.clear();',
        'if (previousClipboard) clipboard.writeText(previousClipboard);':'if (previousClipboard) await clipboard.writeText(previousClipboard);',
        'clipboard.writeText(job.result);':'await clipboard.writeText(job.result);',
        'if (job.previousClipboard) clipboard.writeText(job.previousClipboard);':'if (job.previousClipboard) await clipboard.writeText(job.previousClipboard);',
        'if (currentJob && currentJob.result) clipboard.writeText(currentJob.result);':'if (currentJob && currentJob.result) await clipboard.writeText(currentJob.result);',
    }
    if '// QUILLRELAY_ASYNC_CLIPBOARD_V1' in main:
        if re.search(r'(?<!await )clipboard\.(?:readText|writeText|clear)\(',main): raise ValueError('CLIPBOARD_ADAPTER_PARTIAL')
        return main
    for old,new in anchors.items():
        if main.count(old)!=1: raise ValueError('CLIPBOARD_ADAPTER_DRIFT: '+old)
        main=main.replace(old,new,1)
    if re.search(r'(?<!await )clipboard\.(?:readText|writeText|clear)\(',main): raise ValueError('CLIPBOARD_API_REVIEW_REQUIRED')
    return main+'\n// QUILLRELAY_ASYNC_CLIPBOARD_V1\n'
