"""Offline product guide. Localized presentation, stable chapter identifiers."""
import json
from pathlib import Path
import sys
from lite_version import VERSION

REVISION = '2026.12.29-2'
CHAPTERS = {
    'start': 'Bắt đầu', 'ai': 'Làm việc với AI',
    'information': 'Tài liệu và Bộ nhớ AI', 'data': 'Dữ liệu và sao lưu',
}
# Preserve old links without carrying the former PDF line breaks into the UI.
ALIASES = {
    'overview': 'start', 'windows': 'start', 'mac': 'start', 'first': 'start',
    'board': 'start', 'sections': 'information', 'storage': 'data', 'folders': 'data',
    'backups': 'data', 'troubleshooting': 'data', 'permission': 'ai', 'projects': 'information',
    'card': 'ai', 'progress': 'ai', 'new': 'ai', 'manage': 'ai', 'handoff': 'ai',
    'docs': 'information', 'memory': 'information', 'help': 'ai',
}


def read(directory, chapter, lang='vi'):
    if lang not in ('vi', 'en'):
        raise ValueError('Supported languages: vi, en')
    source = Path(directory) / 'manual' / (lang + '.json')
    guide = json.loads(source.read_text(encoding='utf-8'))
    meta = dict(version=VERSION, manual=REVISION, platform=sys.platform, language=lang)
    if not chapter:
        return dict(meta, chapters={k: guide[k]['title'] for k in CHAPTERS if k in guide},
                    missing=[k for k in CHAPTERS if k not in guide or not guide[k].get('sections')])
    key = ALIASES.get(chapter, chapter)
    if key not in CHAPTERS or key not in guide:
        raise ValueError('Unknown guide chapter')
    entry = guide[key]
    text = '\n\n'.join([entry['title'], *[part for s in entry['sections'] for part in [s['heading'], *s['paragraphs']]]])
    return dict(meta, chapter=key, title=entry['title'], sections=entry['sections'], text=text)
