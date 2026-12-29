"""Verify tracked assets. Optionally compare with a local lucide-static tarball."""
import base64
import hashlib
import json
from pathlib import Path
import re
import sys
import tarfile
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / 'app/static'
MANIFEST = ROOT / 'notices/assets.json'


def geometry(svg):
    # Symbol wrappers inherit stroke and fill from the page.
    # Keep all drawing attributes and child order, ignore XML formatting.
    return [[node.tag.split('}')[-1], sorted(node.attrib.items())]
            for node in ET.fromstring(svg).iter()][1:]


def fingerprint(svg):
    return hashlib.sha256(json.dumps(geometry(svg)).encode()).hexdigest()


def verify():
    manifest = json.loads(MANIFEST.read_text(encoding='utf-8'))
    if not all(entry['icons'] for entry in manifest['symbols'].values()):
        raise ValueError('Missing symbol reference')
    for name, checksum in manifest['brand'].items():
        if hashlib.sha256((STATIC / name).read_bytes()).hexdigest() != checksum:
            raise ValueError(name)
    symbols = re.findall(r'<symbol\b.*?</symbol>', (STATIC / 'index.html').read_text(encoding='utf-8'), re.S)
    found = {ET.fromstring(raw).attrib['id']: fingerprint(raw) for raw in symbols}
    expected = {key: value['geometry'] for key, value in manifest['symbols'].items()}
    if found != expected or len(found) != len(symbols):
        raise ValueError('Unexpected, changed or duplicate SVG symbols')
    print(f"Verified {len(found)} symbols and {len(manifest['brand'])} brand files")
    if len(sys.argv) == 2:
        source = Path(sys.argv[1])
        integrity = 'sha512-' + base64.b64encode(hashlib.sha512(source.read_bytes()).digest()).decode()
        if integrity != manifest['integrity']:
            raise ValueError('Unexpected package digest')
        with tarfile.open(source) as archive:
            for key, entry in manifest['symbols'].items():
                for name in entry['icons']:
                    icon = archive.extractfile('package/icons/' + name + '.svg').read()
                    if fingerprint(icon) != found[key]:
                        raise ValueError(key)
        print('Matched ' + manifest['package'])


if __name__ == '__main__':
    verify()
