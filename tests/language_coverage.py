"""Static translation audit. A nonzero exit blocks claiming complete English support."""
from pathlib import Path
from html.parser import HTMLParser
import json
import re
import sys

root = Path(__file__).resolve().parents[1]
static = root / 'app/static'


class Labels(HTMLParser):
    def __init__(self):
        super().__init__()
        self.stack = []
        self.missing = []
        self.checked = 0

    def check(self, text, attrs, key):
        if not text or not re.search('[À-žẠ-ỹ]', text):
            return
        self.checked += 1
        if not attrs.get(key) or attrs[key].strip() == text.strip():
            self.missing.append((self.getpos()[0], key, text.strip()[:60]))

    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        for name in ('title', 'placeholder', 'aria-label'):
            self.check(fields.get(name), fields, 'data-en-' + name)
        if tag not in ('area','base','br','col','embed','hr','img','input','link','meta','source','track','wbr'):
            self.stack.append((tag, fields))

    def handle_endtag(self, tag):
        if self.stack and self.stack[-1][0] == tag:
            self.stack.pop()

    def handle_data(self, data):
        if self.stack and self.stack[-1][0] not in ('script','style'):
            self.check(data, self.stack[-1][1], 'data-en')

labels = Labels()
labels.feed((static / 'index.html').read_text(encoding='utf-8'))

source = dict((key, json.loads('"' + value + '"')) for key, value in re.findall(
    r'^  (\w+): "((?:\\.|[^"\\])*)",?$', (static / 'chu.js').read_text(encoding='utf-8'), re.M))
english = json.loads((root / 'app/locales/ui.en.json').read_text(encoding='utf-8'))
referenced = set()
for path in static.glob('*.js'):
    if path.name != 'chu.js':
        script = path.read_text(encoding='utf-8')
        referenced.update(re.findall(r'CHU\.(\w+)', script))
        for alias in re.findall(r'const (\w+)\s*=\s*window\.CHU;', script):
            referenced.update(re.findall(r'\b' + re.escape(alias) + r'\.(\w+)', script))
missing = sorted(key for key in referenced if key in source and key not in english)
unknown = sorted(set(english) - set(source))
unknown_references = sorted(referenced - set(source))
placeholders = re.compile(r'\{[A-Za-z_][A-Za-z_0-9]*\}|%[A-Za-z][A-Za-z_0-9]*')
bad = sorted(key for key in english if key in source and
             set(placeholders.findall(source[key])) != set(placeholders.findall(english[key])))
report = {'html_labels': labels.checked, 'missing_html': labels.missing, 'declared': len(source), 'referenced': len(referenced), 'translated': len(english),
          'missing_referenced': len(missing), 'unknown': unknown, 'unknown_references': unknown_references, 'placeholder_mismatches': bad,
          'remaining_keys': missing,
          'limits': 'Static references do not prove runtime coverage. Hardcoded UI and API text need a separate audit.'}
print(json.dumps(report, ensure_ascii=False, indent=2))
sys.exit(bool(labels.missing or missing or unknown or unknown_references or bad))
