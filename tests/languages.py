"""Language boundaries: temporary data only, no owner approval or data migration."""
from pathlib import Path
import hashlib
import json
import re
import secrets
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request

APP = Path(__file__).resolve().parents[1] / 'app'
sys.path.insert(0, str(APP))
import lite_defaults
import lite_i18n
import lite_manual
import lite_ai_workflow


class LanguageTests(unittest.TestCase):
    def test_manual_languages_and_legacy_links(self):
        for lang in ('vi', 'en'):
            meta = lite_manual.read(APP / 'static', '', lang)
            self.assertEqual(list(meta['chapters']), ['start', 'ai', 'information', 'data'])
            self.assertEqual(meta['missing'], [])
            for key in meta['chapters']:
                doc = lite_manual.read(APP / 'static', key, lang)
                self.assertEqual(doc['manual'], meta['manual'])
                self.assertTrue(doc['sections'])
                self.assertTrue(all(s['heading'] and s['paragraphs'] for s in doc['sections']))
                self.assertNotIn('tài liệu 02', doc['text'])
            self.assertEqual(lite_manual.read(APP / 'static', 'overview', lang)['chapter'], 'start')
        with self.assertRaises(ValueError):
            lite_manual.read(APP / 'static', '', '../en')

    def test_workflow_has_no_private_tools(self):
        for lang in ('vi', 'en'):
            text = '\n'.join(lite_ai_workflow.lines('http://127.0.0.1:12345', lang))
            for old in ('/example/', 'git_ai.py', 'ghi_nhat_ky.py', 'kiem_tra_nhanh.py'):
                self.assertNotIn(old, text)
            for field in ('X-Lite-Session', 'Idempotency-Key', 'If-Match', 'cho_lam', 'cho_duyet'):
                self.assertIn(field, text)

    def test_server_catalogs(self):
        import thong_bao
        for name in ('ai', 'tasks'):
            catalog = json.loads((APP / 'locales' / (name + '.en.json')).read_text(encoding='utf-8'))
            for key, text in catalog.items():
                tokens = r'%[sdr]|\{\w+\}'
                self.assertEqual(re.findall(tokens, thong_bao.VAN[key]), re.findall(tokens, text), key)
        self.assertEqual(lite_i18n.error_message("Thẻ đã thay đổi. Hãy đọc lại.", "en"),
                         "The task changed. Read it again.")
        self.assertEqual(lite_i18n.error_message("Nội dung tự tạo", "en"), "Nội dung tự tạo")

    def test_folder_warnings_and_error_fields(self):
        path = '/projects/Đã lưu · giữ nguyên.md'
        for lang in ('vi', 'en'):
            src = 'Không đọc được thư mục ' + path
            expected = 'Cannot read folder ' + path if lang == 'en' else src
            self.assertEqual(lite_i18n.folder_error(src, lang), expected)
            self.assertEqual(lite_i18n.error_message(path, lang), path)
        self.assertEqual(lite_i18n.error_message('Không tìm thấy công việc CV-77', 'en'), 'Task not found: CV-77')

    def test_language_normalization(self):
        self.assertEqual(lite_i18n.language('en-US'), 'en')
        self.assertEqual(lite_i18n.language('vi_VN'), 'vi')
        self.assertEqual(lite_i18n.language('fr'), 'vi')

    def test_http_language_does_not_rewrite_rule(self):
        for lang in ('vi', 'en'):
            with self.subTest(language=lang), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                ready = root / 'ready.json'
                command = [sys.executable, '-B', str(APP / 'lite_entry.py'), '--data-dir', str(root / 'workspace'), '--port', '0', '--no-browser', '--language', lang]
                checked = subprocess.run(command + ['--self-check'], capture_output=True, text=True)
                self.assertEqual(checked.returncode, 0, checked.stderr)
                rule = root / 'workspace/rules' / lite_defaults.RULE_NAME
                before = rule.read_bytes()
                expected = lite_defaults.RULE_TEXT_EN if lang == 'en' else lite_defaults.RULE_TEXT
                self.assertEqual(before.decode(), expected)
                # Existing authoritative content is preserved even if startup language changes.
                other = 'vi' if lang == 'en' else 'en'
                changed = command.copy(); changed[-1] = other
                checked = subprocess.run(changed + ['--self-check'], capture_output=True, text=True)
                self.assertEqual(checked.returncode, 0, checked.stderr)
                self.assertEqual(rule.read_bytes(), before)
                with open(root / 'server.log', 'w') as log:
                    process = subprocess.Popen(command + ['--ready-file', str(ready)], stdout=log, stderr=log)
                try:
                    for _ in range(150):
                        if ready.exists(): break
                        if process.poll() is not None: self.fail((root / 'server.log').read_text(encoding='utf-8', errors='replace'))
                        time.sleep(.05)
                    base = json.loads(ready.read_text(encoding='utf-8'))['url']
                    def get(path):
                        try: response = urllib.request.urlopen(base + path, timeout=10)
                        except urllib.error.HTTPError as exc: response = exc
                        with response: return response.status, response.read()
                    for selected in ('en', 'vi'):
                        status, raw = get('/api/lite/manual?lang=' + selected)
                        self.assertEqual(status, 200)
                        self.assertEqual(json.loads(raw)['language'], selected)
                        status, raw = get('/api/ai-start?part=phieu&lang=' + selected)
                        self.assertEqual(status, 200)
                        self.assertIn(b'Idempotency-Key', raw)
                        en = selected == 'en'
                        for mode in ('', '&gon=1', '&mode=paste', '&topic=demo&full=1'):
                            status, raw = get('/api/ai-start?lang=' + selected + mode)
                            self.assertEqual(status, 200)
                            text = raw.decode()
                            self.assertIn('## 1. Rule 0' if en else '## 1. QUY TẮC 0', text)
                            self.assertIn('plain English' if en else 'bằng tiếng Việt', text)
                            self.assertIn(expected.splitlines()[-1], text)
                            self.assertIn('part=phieu&lang=' + selected if mode == '&gon=1' else 'Idempotency-Key', text)
                        self.assertIn('No matches' if en else 'Không có', get('/api/ai-find?q=notfoundxx&lang=' + selected)[1].decode())
                        status, raw = get('/api/ai-read?id=missing&lang=' + selected)
                        self.assertEqual(status, 404)
                        self.assertIn('No item' if en else 'Không tìm', raw.decode())
                    self.assertIn('plain English' if lang == 'en' else 'bằng tiếng Việt', get('/api/ai-start')[1].decode())
                    status, raw = get('/api/tasks/999999?lang=en')
                    self.assertEqual(status, 404)
                    self.assertEqual(json.loads(raw)['error'], 'Task not found: CV-999999')
                    self.assertIn('Không tìm thấy', json.loads(get('/api/tasks/999999?lang=vi')[1])['error'])
                    for chapter, target in lite_manual.ALIASES.items():
                        status, raw = get('/api/lite/manual?chapter=' + chapter + '&lang=' + lang)
                        self.assertEqual(status, 200)
                        self.assertEqual(json.loads(raw)['chapter'], target)
                        result = lite_manual.read(APP / 'static', chapter, lang)
                        self.assertEqual(result['title'], lite_manual.read(APP / 'static', target, lang)['title'])
                    for route in ('/lite-language.js', '/lite-i18n.js', '/lite-catalog-en.js'):
                        self.assertEqual(get(route)[0], 200)
                    self.assertEqual(get('/api/lite/manual?lang=fr')[0], 400)
                    self.assertEqual(get('/api/lite/manual?lang=en&lang=vi')[0], 400)
                    # Both languages use the same task protocol and preserve user-authored text.
                    session = secrets.token_hex(32)
                    def post(path, payload, revision=None, key=None, expected=200):
                        headers = {'Origin': base, 'Content-Type': 'application/json',
                                   'X-SCM-AI-Name': 'Codex', 'X-Lite-Session': session,
                                   'Idempotency-Key': key or secrets.token_hex(16), 'X-Lite-Language': lang}
                        if revision is not None: headers['If-Match'] = '"%d"' % revision
                        request = urllib.request.Request(base + path, data=json.dumps(payload).encode(), headers=headers)
                        with urllib.request.urlopen(request, timeout=10) as response:
                            self.assertEqual(response.status, expected)
                            return json.load(response)
                    title = 'Bilingual task / Công việc mẫu'
                    payload = {'title': title, 'goal': 'Test shared core without translating user content',
                               'steps': ['Keep original content'], 'status': 'cho_lam'}
                    key = secrets.token_hex(16)
                    created = post('/api/tasks', payload, key=key, expected=201)
                    tid = created.get('id') or created['task']['id']
                    replay = post('/api/tasks', payload, key=key)
                    self.assertTrue(replay['replayed'])
                    def read_task():
                        return json.loads(get('/api/tasks/' + str(tid))[1])['task']
                    route = '/api/tasks/' + str(tid)
                    for selected in ('en', 'vi'):
                        for view in ('/api/tasks?format=text', '/api/tasks?format=text&brief=1', '/api/tasks?format=text&recent=3', route+'?format=text&full=1'):
                            status, raw = get(view + '&lang=' + selected)
                            self.assertEqual(status, 200)
                            self.assertIn(title, raw.decode())
                            self.assertIn('to do' if selected == 'en' else 'chờ làm', raw.decode().lower())
                    post(route + '/claim', {}, revision=read_task()['revision'])
                    self.assertEqual(read_task()['status'], 'dang_lam')
                    post(route + '/step', {'index': 0, 'done': True}, revision=read_task()['revision'])
                    proposal = post('/api/memory/propose', {'content': 'Sample only / Chỉ là dữ liệu mẫu', 'source_ai': 'Codex'}, expected=201)
                    self.assertEqual(proposal['entry']['status'], 'de_xuat')
                    post(route + '/handoff', {'status': 'cho_duyet',
                         'done': 'Shared task workflow passed in the selected language.',
                         'stopped_at': 'Awaiting owner review; no automatic acceptance.',
                         'next_step': 'Owner reviews the synthetic task result.', 'files_changed': [],
                         'backup': 'Temporary synthetic workspace only.'}, revision=read_task()['revision'])
                    self.assertEqual(read_task()['status'], 'cho_duyet')
                    self.assertEqual(read_task()['title'], title)
                    self.assertEqual(read_task()['steps_done'], 1)
                    self.assertEqual(rule.read_bytes(), before)
                finally:
                    process.terminate(); process.wait(timeout=10)


if __name__ == '__main__':
    unittest.main()
