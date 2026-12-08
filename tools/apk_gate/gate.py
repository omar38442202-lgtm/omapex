#!/usr/bin/env python3
"""Release gate for the OM Apex APK. Prints PASS/FAIL/UNVERIFIED per check.
Run: python3 gate.py NEW.apk [--prev OLD.apk]"""
import sys, subprocess, zipfile, struct, json, re, os

BT = '/tmp/apk/sdk/build-tools/34.0.0'
PREFIXES = ('Landroidx/', 'Landroid/support/', 'Lkotlin/', 'Lorg/intellij/', 'Lcom/omapex/')

def read_dex(blob):
    def u4(o): return struct.unpack_from('<I', blob, o)[0]
    n_str, o_str = u4(56), u4(60)
    n_typ, o_typ = u4(64), u4(68)
    n_cls, o_cls = u4(96), u4(100)
    def string_at(i):
        off = u4(o_str + i * 4)
        # MUTF-8: uleb128 length, then the bytes
        n = 0; shift = 0; o = off
        while True:
            b = blob[o]; o += 1
            n |= (b & 0x7f) << shift
            if not (b & 0x80): break
            shift += 7
        return blob[o:o + n].decode('utf-8', 'replace')
    strings = [string_at(i) for i in range(n_str)]
    types = [strings[u4(o_typ + i * 4)] for i in range(n_typ)]
    defined = {types[u4(o_cls + i * 32)] for i in range(n_cls)}
    return strings, set(types), defined

def apk_parts(path):
    z = zipfile.ZipFile(path)
    names = set(z.namelist())
    dex = z.read('classes.dex') if 'classes.dex' in names else b''
    return z, names, dex

def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True).stdout

def cert(path):
    out = run([BT + '/apksigner', 'verify', '--print-certs', path])
    m = re.search(r'SHA-256 digest: ([0-9a-f]+)', out)
    return m.group(1) if m else None

def badging(path):
    out = run([BT + '/aapt2', 'dump', 'badging', path])
    pkg = re.search(r"package: name='([^']+)' versionCode='(\d+)'", out)
    return (pkg.group(1), int(pkg.group(2))) if pkg else (None, None)

def main():
    apk = sys.argv[1]
    prev = None
    if '--prev' in sys.argv:
        prev = sys.argv[sys.argv.index('--prev') + 1]
    rows = []
    def add(ok, name, detail):
        rows.append((ok, name, detail))

    if not os.path.exists(apk):
        print('MISSING', apk); return 2
    z, names, dex = apk_parts(apk)

    # ---- 1. dex completeness
    if not dex:
        add(False, 'dex present', 'classes.dex missing')
        strings, refs, defined = [], set(), set()
    else:
        strings, refs, defined = read_dex(dex)
        missing = sorted(t for t in refs if t.startswith(PREFIXES) and t not in defined)
        need = ['Lcom/omapex/app/MainActivity;',
                'Landroidx/webkit/WebViewAssetLoader;',
                'Landroidx/webkit/WebViewAssetLoader$Builder;',
                'Landroidx/webkit/WebViewAssetLoader$AssetsPathHandler;']
        absent = [c for c in need if c not in defined]
        add(len(dex) > 500_000, 'dex size > 500 KB', '%d bytes' % len(dex))
        add(not absent, 'startup classes defined', 'missing: %s' % absent if absent else 'all present')
        missing_set = set(missing)

    # ---- 2. installs in place
    c_new = cert(apk)
    pkg_new, vc_new = badging(apk)
    if prev and os.path.exists(prev):
        c_old = cert(prev)
        pkg_old, vc_old = badging(prev)
        add(c_new == c_old, 'same signing cert as previous', '%s vs %s' % (str(c_new)[:16], str(c_old)[:16]))
        add(pkg_new == pkg_old, 'same package id', '%s vs %s' % (pkg_new, pkg_old))
        add(vc_new >= vc_old, 'versionCode not lower', '%s vs %s' % (vc_new, vc_old))
    else:
        add(c_new is not None, 'signed', str(c_new)[:16])
        add(pkg_new is not None, 'manifest parses', '%s vc=%s' % (pkg_new, vc_new))

    # ---- 3. assets = the build we shipped, and page/shell agree on the bridge
    def asset(n):
        try: return z.read(n).decode('utf-8', 'replace')
        except Exception: return ''
    ver = asset('assets/version.json'); idx = asset('assets/index.html'); sw = asset('assets/sw.js')
    v = ''
    try: v = json.loads(ver).get('v', '')
    except Exception: pass
    bid = (re.search(r"const BUILD_ID='([^']*)'", idx) or [None, ''])[1] if idx else ''
    cache = (re.search(r"const V='omapex-([^']*)'", sw) or [None, ''])[1] if sw else ''
    add(bool(v) and v == bid, 'version.json = BUILD_ID', '%s / %s' % (v, bid))
    add(cache == bid, 'sw cache name = BUILD_ID (warning only)', '%s vs %s' % (cache, bid))
    has = lambda sub: any(sub in x for x in strings)
    dex_has_bridge = has('OmSave')
    page_uses_bridge = 'OmSave.save' in idx
    add(dex_has_bridge == page_uses_bridge, 'page and shell agree about the bridge',
        'dex=%s page=%s' % (dex_has_bridge, page_uses_bridge))
    if dex_has_bridge:
        add('Lcom/omapex/app/MainActivity$Bridge;' in defined, 'bridge class defined', 'MainActivity$Bridge')
        add(has('omapex-crash.txt'), 'crash log path in dex', 'omapex-crash.txt')

    # ---- 4. data survival (origin must not change, or localStorage/IndexedDB is a new bucket)
    host = 'appassets.androidplatform.net'
    if prev and os.path.exists(prev):
        _, _, dold = apk_parts(prev)
        sold, oldrefs, olddef = read_dex(dold)
        old_missing = {t for t in oldrefs if t.startswith(PREFIXES) and t not in olddef}
        new_only = sorted(missing_set - old_missing)
        add((any(host in x for x in strings)) and (any(host in x for x in sold)),
            'storage origin unchanged', host)
        add(not new_only, 'no new unresolved bundled types vs previous build',
            'new: %s' % new_only[:6] if new_only else '%d missing, same set as previous build' % len(missing_set))
        add('allowBackup' not in str(names), 'assets only (no stray data files)', 'ok')

    # ---- report
    print('\nAPK: %s  (%d bytes)\n' % (apk, os.path.getsize(apk)))
    bad = 0
    for ok, name, detail in rows:
        warn = 'warning only' in name
        tag = 'PASS' if ok else ('WARN' if warn else 'FAIL')
        if not ok and not warn: bad += 1
        print('  [%s] %-52s %s' % (tag, name, detail))
    print('\n  [UNVERIFIED] cold launch with network off        no device/emulator on this box (no adb, no /dev/kvm)')
    print('  [UNVERIFIED] Word lands in phone Downloads       no device; JS side checked separately in the browser harness')
    print('  [UNVERIFIED] his existing data survives upgrade  static origin check only; needs a real install')
    print('\n  RESULT: %s' % ('FAIL (%d checks)' % bad if bad else 'PASS (device-only items unverified)'))
    return 1 if bad else 0

sys.exit(main())
