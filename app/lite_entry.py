"""S Core Lite by PNS Works. Local source edition."""
import argparse
import json
import os
from pathlib import Path
import sys
import threading
from contextlib import closing
from urllib.parse import urlparse,parse_qs

def configure(root=None):
    if root is None:
        base=Path.home()/'Library/Application Support' if sys.platform=='darwin' else Path(os.environ.get('LOCALAPPDATA',Path.home()/'.local/share'))
        root=base/'PNSWorks'/'SCoreLite'
    import lite_storage
    os.environ['LITE_SESSION_ROOT']=str(Path(root).resolve())
    marker=Path(root)/'lite-install.json'
    if marker.is_file() and json.loads(marker.read_bytes()).get('separate') and not (Path(root)/'lite-data-location.json').is_file():
        raise ValueError('Thiếu đường dẫn kho dữ liệu. Không tạo kho trống trong thư mục cài.')
    root=lite_storage.follow(root)
    import shutil
    legacy=root/'data/backups'
    if legacy.is_dir() and not (root/'backups').exists():shutil.copytree(legacy,root/'backups')
    import lite_layout
    workspace=lite_layout.initialize(root)
    # Use fixed isolated locations, never inherited Mac workspace settings.
    env={
        'S_CORE_LITE_DATA':str(root),
        'S_CORE_LITE_WORKSPACE_ROOT':str(workspace),
        'S_CORE_LITE_PROJECTS_DIR':str(workspace/'projects'),
        'S_CORE_LITE_PROJECTS_REGISTRY':str(workspace/'projects_registry.json'),
        'S_CORE_LITE_REGISTRY_PATH':str(workspace/'ai_registry.json'),
        'S_CORE_LITE_LOCK_DIR':str(root/'data/locks'),
        'S_CORE_LITE_BRAND_CORE':'S Core Lite',
        'S_CORE_LITE_BRAND_CORE_SLUG':'s-core-lite',
        'S_CORE_LITE_BRAND_CORE_MGR':'S Core Lite',
        'S_CORE_LITE_BRAND_CORE_MGR_SLUG':'s-core-lite',
        'S_CORE_LITE_CORE_PROJECT_ID':'s-core-lite',
        'S_CORE_LITE_KEYCHAIN_PREFIX':'s-core-lite',
        'S_CORE_LITE_DB_FILENAME':'s_core_lite.db',
        'S_CORE_LITE_AGENT_RUNNER':'0',
        'S_CORE_LITE_NOTIFY':'0',
        'S_CORE_LITE_NOTIFY_DRYRUN':'1',
        'S_CORE_LITE_SECRET_WATCH':'0',
    }
    env['S_CORE_LITE_GIT_REPO']=str(workspace)
    env['S_CORE_LITE_WORKTREE_DIR']=str(root/'ai-runs')
    os.environ.update(env)
    return root,workspace

def main():
    parser=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument('--data-dir',help='Explicit isolated data directory for tests')
    parser.add_argument('--port',type=int,default=None)
    parser.add_argument('--language', choices=('vi', 'en'), default='vi', help='Initial display and new-workspace rule language; existing rules are preserved')
    parser.add_argument('--no-browser',action='store_true')
    parser.add_argument('--self-check',action='store_true')
    parser.add_argument('--ready-file',help='Write runtime address for automated testing')
    args=parser.parse_args()
    explicit_port = args.port is not None
    if not explicit_port:
        args.port = 18777
    root,workspace=configure(args.data_dir)
    import lite_instance
    import lite_data_version
    import lite_version
    instance=lite_instance.acquire(root,args.no_browser)
    if instance is None:return
    database_was_absent=not (root/'data/s_core_lite.db').exists()
    lite_data_version.check(root)
    import lite_defaults
    lite_defaults.initialize(root, args.language)
    os.environ['S_CORE_PORT']=str(args.port)
    import lite_projects
    import lite_setup
    import lite_storage
    import lite_workspace
    import server as core
    if database_was_absent:
        connection=core.connect();connection.close()
        lite_data_version.rebuilt_database_metadata(root)
    core.ALLOWED_TYPES={'Skill'}
    assert core.DATA.resolve()==(root/'data').resolve()
    assert core.WORKSPACE_ROOT.resolve()==workspace
    if args.self_check:
        with core.connect() as con:
            assert con.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
        print(json.dumps({'ok':True,'data':str(core.DATA),'workspace':str(workspace),'agent_runner':False,'language':args.language}))
        return
    request_lock=threading.RLock()
    restart_needed=[False]
    import lite_folders
    import lite_samples
    def pick_destination():
        dest=lite_storage.select_folder()
        return dest

    folder_plan=[None]
    chosen_folder=[None]
    disabled=('/api/agent/','/api/chrome-hub','/api/memory/mcp-clients',
              '/api/phone-access','/api/mcp','/api/tools/','/api/ai-members','/api/ai-registry',
              '/api/tasks/ai-members','/api/tasks/assistant','/api/tasks/notify','/api/backup/system')
    import lite_i18n
    class Handler(core.Handler):
        def send_json(self, data, status=200):
            if status >= 400 and isinstance(data, dict) and 'error' in data:
                try:
                    lang = lite_i18n.request_language(self, args.language)
                except ValueError:
                    lang = args.language
                data = {**data, 'error': lite_i18n.error_message(data['error'], lang)}
            return super().send_json(data, status)

        def owner_session(self):
            if self.headers.get("X-SCM-AI-Name") or self.headers.get("X-SCM-Memory-Channel"):return False
            return core.memory_access.is_admin(self,core)
        def permitted(self):
            host=self.headers.get('Host','')
            if not core.is_local(self) or host not in ('127.0.0.1:'+str(self.server.server_port),'localhost:'+str(self.server.server_port)):
                self.send_json({'error':'Host not allowed'},403); return False
            path=urlparse(self.path).path
            if '/rule0-approval/' in path:
                if not self.verify_origin():return False
                if not self.owner_session():
                    self.send_json({'error':'UI session required'},403);return False
            if path not in lite_projects.PATHS and path.startswith(disabled):
                self.send_json({'error':'Chức năng này không có trong S Core Lite.'},404); return False
            return True
        def verify_origin(self):
            origin=self.headers.get('Origin','')
            expected={'http://127.0.0.1:'+str(self.server.server_port),'http://localhost:'+str(self.server.server_port)}
            if origin not in expected:
                if urlparse(self.path).path in ('/api/memory/propose','/api/memory/profile/propose'):
                    self.close_connection=True
                    self.send_json({'error':'Đề xuất không cần quyền quản trị. Gửi lại với Origin: http://' + self.headers['Host']},403)
                    return False
                self.send_json({'error':'Origin not allowed'},403); return False
            return True
        def do_GET(self):
            if not self.permitted(): return
            path=urlparse(self.path).path
            try: lang = lite_i18n.request_language(self, args.language)
            except ValueError as exc: return self.send_json({'error': str(exc)}, 400)
            if path == '/lite-language.js':
                raw = ('window.LITE_DEFAULT_LANGUAGE=' + json.dumps(args.language) +
                       ';window.LITE_EVENTS_EN=Object.freeze(' + json.dumps(lite_i18n.EVENTS_EN) + ');').encode()
                return self.send_file_bytes(raw, 'text/javascript; charset=utf-8')
            if path == '/lite-catalog-en.js':
                catalog = json.loads((Path(__file__).parent / 'locales/ui.en.json').read_text(encoding='utf-8'))
                raw = ('window.LITE_EN=Object.freeze(' + json.dumps(catalog, ensure_ascii=True) + ');').encode()
                return self.send_file_bytes(raw, 'text/javascript; charset=utf-8')
            if path == '/lite-i18n.js':
                return self.send_file(core.STATIC / path[1:], 'text/javascript; charset=utf-8')
            if path == '/api/lite/languages':
                return self.send_json({'languages': {'vi': 'Tiếng Việt', 'en': 'English'}, 'default': args.language, 'language': lang})
            if path.startswith('/api/tasks/git') and not self.owner_session():
                return self.send_json({'error':'UI session required'},403)
            if path=='/api/lite/project':
                if not self.owner_session(): return self.send_json({'error':'UI session required'},403)
                try:
                    pid=parse_qs(urlparse(self.path).query).get('id',[''])[0]
                    with request_lock: result=lite_workspace.read(core,root,pid)
                    return self.send_json(result)
                except ValueError as exc:return self.send_json({'error':str(exc)},400)
            if path=='/api/lite/manual':
                import lite_manual
                query=parse_qs(urlparse(self.path).query,keep_blank_values=True)
                try:
                    if set(query) <= {'chapter', 'lang'} and all(len(v) == 1 for v in query.values()):
                        return self.send_json(lite_manual.read(core.STATIC,query.get('chapter',[''])[0], lang))
                except (ValueError,OSError):pass
                return self.send_json({'error':'Không có chương hoặc thiếu tệp hướng dẫn.'},404)
            if path=='/api/lite/learning-prompt':
                from package_samples import learning_prompt
                return self.send_json({'text':learning_prompt('http://127.0.0.1:'+str(self.server.server_port), lang)})
            if path=='/api/lite/settings':
                if not self.owner_session():return self.send_json({'error':'UI session required'},403)
                with request_lock, closing(core.connect()) as con:
                    phase=lite_samples.state(con).get('phase','')
                    welcome=not con.execute("SELECT 1 FROM app_settings WHERE key IN ('lite_user_guide_v1','lite_manual_seen')").fetchone()
                return self.send_json({'welcomeGuide':welcome,'version':lite_version.VERSION,'samplePhase':phase,**lite_setup.settings(root),'root':str(root),'workspace':str(workspace),'platform':sys.platform})
            if path=='/api/agent/projects':
                with request_lock: return self.send_json(lite_projects.list_projects())
            if path=='/lite-setup.js': return self.send_file(core.STATIC/'lite-setup.js','text/javascript; charset=utf-8')
            if path=='/lite.js': return self.send_file(core.STATIC/'lite.js','text/javascript; charset=utf-8')
            if path=='/lite.css': return self.send_file(core.STATIC/'lite.css','text/css; charset=utf-8')
            if path=='/api/lite/status':
                return self.send_json({'product':'S Core Lite','data':str(core.DATA),'workspace':str(workspace),'agent_runner':False,'language':lang})
            self.display_language = lang
            with request_lock: return super().do_GET()
        def do_POST(self):
            if not self.permitted(): return
            path=urlparse(self.path).path
            if path in ('/api/lite/manual-seen','/api/lite/pick-images'):
                if not self.verify_origin():return
                if not self.owner_session() or core.has_ai_auth_signal(self.headers):
                    return self.send_json({'error':'UI session required'},403)
                import lite_documents, subprocess
                try:
                    data=self.read_json()
                    if data!={}:raise ValueError
                    elif path.endswith('/manual-seen'):
                        with request_lock, closing(core.connect()) as con:
                            con.execute("INSERT OR IGNORE INTO app_settings(key,value,updated_at) VALUES ('lite_manual_seen','1',CURRENT_TIMESTAMP)")
                            con.commit()
                    else:
                        return self.send_json({'images':lite_documents.pick_images()})
                    return self.send_json({'ok':True})
                except (OSError,ValueError,subprocess.SubprocessError):
                    return self.send_json({'error':'Không mở được tệp đã chọn.'},400)
            if path=='/api/lite/samples':
                if not self.verify_origin():return
                if not self.owner_session() or core.has_ai_auth_signal(self.headers):
                    return self.send_json({'error':'UI session required'},403)
                try:
                    data=self.read_json()
                    if not isinstance(data,dict) or set(data)-{'confirm'}:
                        raise ValueError('Yêu cầu dọn mẫu không hợp lệ.')
                    with request_lock:
                        if restart_needed[0]:
                            raise ValueError('Chờ Lite mở lại.')
                        result=lite_samples.cleanup(core,root,data.get('confirm'))
                    return self.send_json(result)
                except (ValueError,OSError,RuntimeError) as exc:return self.send_json({'error':str(exc)},400)
            if path=='/api/lite/folders':
                try: lang = lite_i18n.request_language(self, args.language)
                except ValueError as exc: return self.send_json({'error':str(exc)},400)
                if not self.verify_origin():return
                if not self.owner_session() or core.has_ai_auth_signal(self.headers):
                    return self.send_json({'error':'UI session required'},403)
                try:
                    data=self.read_json()
                    with request_lock:
                        if data in ({'preview':'current'}, {'preview':'suggested'}, {'preview':'choose'}):
                            folder_plan[0]=None
                            dest=None
                            if data['preview']=='choose':
                                dest=pick_destination()
                                if not dest:return self.send_json({'cancelled':True})
                            elif data['preview']=='suggested':
                                dest=lite_folders.suggestion(Path.home(),sys.platform=='win32')
                            result=lite_folders.setup(core,root,dest)
                            result['fixed']=False
                            if not result['errors']:folder_plan[0]=(dest,result['revision'])
                        else:
                            pending=folder_plan[0]
                            folder_plan[0]=None
                            if not pending or data!={'confirm':pending[1]}:
                                raise ValueError('Cần xem trước lại trước khi xác nhận.')
                            if restart_needed[0]:
                                raise ValueError('Chờ Lite mở lại hoặc cập nhật xong.')
                            result=lite_folders.setup(core,root,*pending)
                            if result.get('transfer'):restart_needed[0]=True
                    if result.get('errors'):
                        result = {**result, 'errors': [lite_i18n.folder_error(e, lang) for e in result['errors']]}
                    self.send_json(result)
                    if result.get('transfer'):threading.Thread(target=self.server.shutdown,daemon=True).start()
                    return
                except (ValueError,OSError,RuntimeError) as exc:return self.send_json({'error':str(exc)},400)
            if path in ('/api/lite/open-folder','/api/lite/select-folder'):
                if not self.verify_origin():return
                if not self.owner_session():return self.send_json({'error':'UI session required'},403)
                try:
                    if self.read_json()!={}:raise ValueError('Không nhận đường dẫn từ trình duyệt.')
                    if path.endswith('/open-folder'):
                        if sys.platform=='win32':os.startfile(str(root))
                        elif sys.platform=='darwin':
                            import subprocess
                            subprocess.Popen(['/usr/bin/open',str(root)])
                        else:raise ValueError('Chưa hỗ trợ hệ điều hành này.')
                        return self.send_json({'ok':True})
                    dest=pick_destination()
                    if not dest:return self.send_json({'cancelled':True})
                    with request_lock:
                        result=lite_storage.preview(root,dest)
                        chosen_folder[0]=dest
                    return self.send_json(result)
                except (ValueError,OSError) as exc:return self.send_json({'error':str(exc)},400)
            if path in ('/api/lite/relocate' ,'/api/lite/project','/api/lite/handoff'):
                if not self.verify_origin():return
                if not self.owner_session():return self.send_json({'error':'UI session required'},403)
                try:
                    with request_lock:
                        data=self.read_json()
                        if path.endswith('/relocate'):
                            dest=chosen_folder[0]
                            if not dest or data!={'root':str(dest)}:raise ValueError('Chọn lại thư mục trước khi chuyển.')
                            chosen_folder[0]=None
                            lite_storage.preview(root,dest)
                            result=lite_storage.relocate(core,root,dest)
                            restart_needed[0]=True
                        elif path.endswith('/handoff'):result={'text':lite_workspace.handoff(core,root,str(data.get('project') or ''))}
                        else:result=lite_workspace.write(core,root,str(data.get('project') or ''),data)
                    self.send_json(result)
                    if restart_needed[0]:threading.Thread(target=self.server.shutdown,daemon=True).start()
                    return
                except (ValueError,OSError) as exc:return self.send_json({'error':str(exc)},400)
            if path=='/api/lite/settings':
                if not self.verify_origin(): return
                if not self.owner_session(): return self.send_json({'error':'UI session required'},403)
                try:
                    data=self.read_json()
                    if core.has_ai_auth_signal(self.headers,data):return self.send_json({'error':'UI session required'},403)
                    with request_lock:
                        if not isinstance(data,dict):raise ValueError('Kiểm tra hồ sơ.')
                        if set(data)-set(lite_setup.FIELDS):raise ValueError('Chỉ nhận thông tin hồ sơ.')
                        with closing(core.connect()) as con:
                            phase=lite_samples.state(con).get('phase','')
                        result={**lite_setup.save(root,data),'samplePhase':phase,"root":str(root),"workspace":str(workspace),'platform':sys.platform}
                    return self.send_json(result)
                except (ValueError,OSError,RuntimeError) as exc: return self.send_json({'error':str(exc)},400)
            if path in lite_projects.PATHS:
                if not self.verify_origin(): return
                if not self.owner_session():
                    return self.send_json({'error':'UI session required'},403)
                try:
                    with request_lock: result=lite_projects.update(path,self.read_json())
                    return self.send_json(result)
                except ValueError as exc: return self.send_json({'error':str(exc)},400)
            if path=='/api/lite/exit':
                if not self.verify_origin(): return
                if not self.owner_session():
                    return self.send_json({'error':'UI session required'},403)
                self.send_json({'ok':True})
                threading.Thread(target=self.server.shutdown,daemon=True).start()
                return
            try: self.display_language = lite_i18n.request_language(self, args.language)
            except ValueError as exc: return self.send_json({'error': str(exc)}, 400)
            with request_lock: return super().do_POST()
        def do_PUT(self):
            if self.permitted():
                try: self.display_language = lite_i18n.request_language(self, args.language)
                except ValueError as exc: return self.send_json({'error': str(exc)}, 400)
                with request_lock: return super().do_PUT()
        def do_DELETE(self):
            if self.permitted():
                try: self.display_language = lite_i18n.request_language(self, args.language)
                except ValueError as exc: return self.send_json({'error': str(exc)}, 400)
                with request_lock: return super().do_DELETE()
    # Do not start Mac watchers, AI runner, MCP reconnects or secret scans.
    class LiteHTTPServer(core.LocalHTTPServer):
        # Windows SO_REUSEADDR can share a live listener with another instance.
        allow_reuse_address = os.name != 'nt'
    try: listener=LiteHTTPServer(('127.0.0.1',args.port),Handler)
    except OSError:
        if explicit_port:raise
        listener=LiteHTTPServer(('127.0.0.1',0),Handler)
    with listener as http:
        try:
            lite_defaults.retire_sample_guide(core)
        except (OSError, ValueError, lite_defaults.sqlite3.Error) as exc:
            print('Chưa chuyển được hướng dẫn mẫu:',type(exc).__name__)
        os.environ['S_CORE_PORT']=str(http.server_port)
        url='http://127.0.0.1:'+str(http.server_port)
        if args.ready_file:
            Path(args.ready_file).write_text(json.dumps({'url':url,'pid':os.getpid(),'data':str(core.DATA),'version':lite_version.VERSION,'platform':lite_version.platform_id(),'schema':lite_data_version.current(root)}), encoding='utf-8')
        (root/'runtime.json').write_text(json.dumps({'port':http.server_port,'pid':os.getpid()}))
        print('S Core Lite:',url,flush=True)
        if not args.no_browser: lite_instance.open_window(url)
        try: http.serve_forever()
        except KeyboardInterrupt: pass
    if instance:instance.close()
    if restart_needed[0]:
        import subprocess
        command=[sys.executable,*sys.argv[1:]] if getattr(sys,'frozen',False) else [sys.executable,*sys.argv]
        subprocess.Popen(command,env={**os.environ,'PYINSTALLER_RESET_ENVIRONMENT':'1'})
if __name__=='__main__':
    main()
