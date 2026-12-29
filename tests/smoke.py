"""Offline smoke test. Only writes to a temporary workspace."""
from pathlib import Path
import http.cookiejar, json, subprocess, sys, tempfile, time, urllib.request, urllib.error
app = Path(__file__).resolve().parents[1] / 'app'
py = [sys.executable, '-B']
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    data = root / 'test'
    ready = root / 'ready.json'
    cmd = py + [str(app/'lite_entry.py'),'--data-dir',str(data),'--no-browser','--port','0']
    subprocess.run(cmd+['--self-check'], check=True)
    repo = data/'projects'/'example'
    repo.mkdir(parents=True)
    def git(*args):
        return subprocess.check_output(['git','-C',str(repo),*args],text=True).strip()
    git('init','-q')
    (repo/'sample.txt').write_text('one')
    git('add','sample.txt')
    git('-c','user.name=PNS','-c','user.email=test@example.invalid','commit','-qm','first')
    work = py+[str(app/'lite_worktree.py'),str(repo),'CV-1']
    path = Path(subprocess.check_output(work,text=True).strip())
    (path/'sample.txt').write_text('two')
    for task in ('CV-1','../bad'):
        assert subprocess.run(work[:-1]+[task], stderr=subprocess.DEVNULL).returncode
    assert (repo/'sample.txt').read_text()=='one' and (path/'sample.txt').read_text()=='two'
    print('Worktree OK')
    proc=subprocess.Popen(cmd+['--ready-file',str(ready)])
    try:
        for i in range(200):
            if ready.is_file() and ready.stat().st_size:break
            if proc.poll() is not None:raise RuntimeError('startup failed')
            time.sleep(.1)
        url=json.loads(ready.read_bytes())['url']
        ui=urllib.request.build_opener(urllib.request.ProxyHandler({}),urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        def request(route, headers=None, expected=200, body=None):
            req=urllib.request.Request(url+route,headers=headers or {},data=body)
            try:r=ui.open(req,timeout=10)
            except urllib.error.HTTPError as e:r=e
            with r:
                print(route,r.status)
                assert r.status==expected
                return r.read()
        request('/api/tasks/git/repos',expected=403)
        import re
        page=request('/').decode()
        assert not re.search(r'''(?:src|href)=['"]https?:''', page)
        for route in sorted(set(re.findall(r'(?:src|href)="(/[^"?]+)',page))):
            request(route)
        for route in ['/api/flow-events','/api/flow-layout','/api/phone-access','/api/backup/system','/api/chrome-hub','/api/tasks/notify']:
            request(route,expected=404)
        for route in ['/api/activity','/api/activity/count','/api/activity/latest','/api/ai-activity','/api/backups','/api/backup-settings','/api/storage/usage']:
            request(route)
        for route in ['/api/lite/settings','/api/tasks','/api/memory/profile','/api/ai-start?gon=1']:
            request(route)
        assert not json.loads(request('/api/lite/manual'))['missing']
        assert b'example' in request('/api/tasks/git/repos')
        assert b'first' in request('/api/tasks/git/log?repo=example')
        request('/api/tasks/git/repos',{'X-SCM-AI-Name':'Test'},403)
        assert json.loads(request('/api/tasks/git/info?repo=example'))['total']==1
        request('/api/tasks/git/info?repo=..',expected=400)
        headers={'Origin':url,'Content-Type':'application/json'}
        ai={**headers,'X-SCM-AI-Name':'Test'}
        proposal=json.loads(request('/api/memory/propose',ai,201,b'{"content":"Use concise test reports","actor":"Test"}'))
        assert proposal['ok']
        request('/api/memory/profile/approve',ai,403,b'{}')
        request('/api/agent/merge',headers,404,b'{}')
        request('/api/tasks/git/log',headers,405,b'{}')
        for lang in ('vi','en'):
            local = {**headers, 'X-Lite-Language':lang}
            agent = {**ai, 'X-Lite-Language':lang}
            request('/api/lite/settings', agent, 403)
            request('/api/memory/profile/approve', agent, 403, b'{}')
            request('/api/tasks/git/repos', agent, 403)
            request('/api/lite/settings', local)
            name = 'PNS example / Bản thử ' + lang
            request('/api/tasks', local, 201, json.dumps({'title':name,'actor':'PNS','goal':'Test'}).encode())
            board = request('/api/tasks?format=text&brief=1', local).decode()
            assert name in board and ('Summary:' if lang == 'en' else 'Tóm tắt:') in board
            error = json.loads(request('/api/lite/settings', local, 400, b'{"unexpected":true}'))
            assert error['error'] == ('Only profile fields are accepted.' if lang == 'en' else 'Chỉ nhận thông tin hồ sơ.')
        assert b'PNS example' in request('/api/tasks')
        request('/api/backup/full',headers,201,b'{}')
        name=json.loads(request('/api/backups'))['backups'][0]['filename']
        assert json.loads(request('/api/backups/verify?name='+name))['ok']
        assert git('status','--porcelain')==''
    finally:
        proc.terminate()
        proc.wait(timeout=10)
