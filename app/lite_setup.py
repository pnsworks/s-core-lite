"""First-run owner settings; independent from the original machine profile."""
import json,os,tempfile
from pathlib import Path
FIELDS={'owner':80,'call_name':80,'addressing':80,'role':160,'intro':2000}
def settings(root):
    p=Path(root)/'data/owner.json'
    if not p.exists():return {'configured':False,'owner':'','call_name':'','addressing':'','role':'','intro':''}
    return {'configured':True,**json.loads(p.read_text(encoding='utf-8'))}
def save(root,data,choice=None):
    previous=settings(root)
    if choice is None:
        choice=previous.get('choice','existing' if previous['configured'] else 'pending')
    if choice not in ('pending','sample','empty','existing'):
        raise ValueError('Lựa chọn không hợp lệ.')
    result={k:str(data.get(k) or '').strip() for k in FIELDS}
    for k,n in FIELDS.items():
        if len(result[k])>n:raise ValueError('Thông tin quá dài: '+k)
    result['choice']=choice
    target=Path(root)/'data/owner.json'
    fd,tmp=tempfile.mkstemp(dir=target.parent,prefix='.owner-')
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:
            json.dump(result,f,ensure_ascii=False);f.flush();os.fsync(f.fileno())
        os.replace(tmp,target)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
    return settings(root)
