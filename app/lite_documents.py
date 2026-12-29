"""Local owner actions. Accept only document IDs, never a path from the UI."""
import base64
import json
import os
from pathlib import Path
import subprocess
import sys

def pick_images():
    if sys.platform != 'darwin':
        raise ValueError
    script = """
    const app = Application.currentApplication();
    app.includeStandardAdditions = true;
    let paths = [];
    try {
      paths = app.chooseFile({withPrompt:"Chọn tối đa 3 ảnh PNG hoặc JPEG",
        ofType:["public.png","public.jpeg"],multipleSelectionsAllowed:true}).map(p=>p.toString());
    } catch(e) { if(e.errorNumber !== -128) throw e; }
    JSON.stringify(paths)
    """
    result = subprocess.run(['/usr/bin/osascript','-l','JavaScript','-e',script],
                            capture_output=True, text=True, check=True, timeout=180)
    paths = json.loads(result.stdout)
    if not isinstance(paths,list) or len(paths)>3:
        raise ValueError
    images = []
    for name in paths:
        path = Path(name)
        if path.is_symlink() or not path.is_file():
            raise ValueError
        with path.open('rb') as src:
            raw = src.read(8*1024*1024+1)
        if len(raw)>8*1024*1024:
            raise ValueError
        if raw.startswith(b'\x89PNG\r\n\x1a\n'):
            mime = 'image/png'
        elif raw.startswith(b'\xff\xd8\xff'):
            mime = 'image/jpeg'
        else:
            raise ValueError
        images.append(dict(type=mime, data=base64.b64encode(raw).decode('ascii')))
    return images
