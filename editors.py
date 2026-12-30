import os,sys,json,subprocess,uuid,ctypes
from pathlib import Path

EDITORS={'resolve.exe':'DaVinci Resolve','afterfx.exe':'After Effects','adobe premiere pro.exe':'Premiere Pro',
         'capcut.exe':'CapCut','blender.exe':'Blender','shotcut.exe':'Shotcut','kdenlive.exe':'Kdenlive',
         'openshot-qt.exe':'OpenShot','wondershare filmora.exe':'Filmora','clipchamp.exe':'Clipchamp',
         'photoshop.exe':'Photoshop','vegas200.exe':'VEGAS Pro','fusion.exe':'Fusion'}


def foreground(apps=None):
    user=ctypes.windll.user32
    k=ctypes.windll.kernel32
    pid=ctypes.c_ulong()
    user.GetForegroundWindow.restype=ctypes.c_void_p
    user.GetWindowThreadProcessId(ctypes.c_void_p(user.GetForegroundWindow()),ctypes.byref(pid))
    k.OpenProcess.restype=ctypes.c_void_p
    handle=ctypes.c_void_p(k.OpenProcess(4096,False,pid.value))
    if not handle: return None
    try:
        name=ctypes.create_unicode_buffer(2048)
        size=ctypes.c_ulong(2048)
        if k.QueryFullProcessImageNameW(handle,0,name,ctypes.byref(size)):
            key=Path(name.value).name.lower()
            if apps:
                for path,label in apps.items():
                    if path.lower()==name.value.lower(): return pid.value,label,name.value
            if key in EDITORS: return pid.value,EDITORS[key],name.value
    finally: k.CloseHandle(handle)


def after_effects(exe,op,x):
    if op not in ('cut','trim','ratio','title','instance','grade','music','review','export'):
        raise ValueError('Use the Crafter timeline for this command.')
    script=Path(__file__).with_name('bridge.jsx').read_text(encoding='utf-8-sig')
    script=script.replace('/*COMMAND*/',json.dumps([op,x]))
    subprocess.Popen([exe,'-s',script],creationflags=0x08000000)


def resolve():
    base=Path(os.environ['PROGRAMDATA'])/'Blackmagic Design/DaVinci Resolve/Support/Developer/Scripting/Modules'
    sys.path.insert(0,str(base))
    import DaVinciResolveScript as api
    app=api.scriptapp('Resolve')
    if not app: raise ValueError('Resolve scripting unavailable. Check external scripting support.')
    project=app.GetProjectManager().GetCurrentProject()
    if not project: raise ValueError('Open a Resolve project.')
    return project


def send_to_resolve(edit):
    pool=resolve().GetMediaPool()
    items={}
    info=[]
    for c in edit.clips:
        if c.path not in items:
            imported=pool.ImportMedia([c.path])
            if not imported: raise ValueError('Could not import '+Path(c.path).name)
            items[c.path]=imported[0]
        info.append(dict(mediaPoolItem=items[c.path],startFrame=round(c.start*c.fps),
                         endFrame=round((c.start+c.length)*c.fps)-1))
    name='Crafter '+uuid.uuid4().hex[:8]
    if not info or not pool.CreateTimelineFromClips(name,info):
        raise ValueError('Could not build the timeline. Check the Resolve media pool.')
    return 'Created '+name+' in Resolve (cuts only).'
