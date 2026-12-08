#!/bin/sh
# بيبني bundle.zip (نسخة الموقع كاملة) + bundle.json اللي التطبيق بيقارن ويحمّل منه.
# يتشغل قبل كل push:  sh make_bundle.sh
set -e
cd "$(dirname "$0")"
rm -f bundle.zip bundle.json
zip -q -9 -r bundle.zip index.html version.json manifest.json oauth-return.html sw.js icons assets -x '*.DS_Store'
V=$(python3 -c "import json;print(json.load(open('version.json',encoding='utf-8'))['v'])")
SHA=$(sha256sum bundle.zip | cut -d' ' -f1)
SZ=$(wc -c < bundle.zip | tr -d ' ')
python3 - "$V" "$SHA" "$SZ" > bundle.json <<'PY'
import json,sys
v,sha,sz=sys.argv[1],sys.argv[2],int(sys.argv[3])
print(json.dumps({"v":v,"file":"bundle.zip","sha256":sha,"bytes":sz},ensure_ascii=False,indent=1))
PY
echo "bundle.zip $SZ bytes  v=$V  sha256=$SHA"
