import os,sys,json,subprocess,uuid,ctypes
from pathlib import Path

EDITORS={'resolve.exe':'DaVinci Resolve','afterfx.exe':'After Effects','adobe premiere pro.exe':'Premiere Pro',
         'capcut.exe':'CapCut','blender.exe':'Blender','shotcut.exe':'Shotcut','kdenlive.exe':'Kdenlive',
         'openshot-qt.exe':'OpenShot','wondershare filmora.exe':'Filmora','clipchamp.exe':'Clipchamp',
         'photoshop.exe':'Photoshop','vegas200.exe':'VEGAS Pro','fusion.exe':'Fusion',
         'vn.exe':'VN','vn video editor.exe':'VN','inshot.exe':'InShot','alight motion.exe':'Alight Motion',
         'alightmotion.exe':'Alight Motion','premiere.exe':'Premiere Pro','adobe premiere.exe':'Premiere Pro',
         'filmora.exe':'Filmora','videopad.exe':'VideoPad','powerdirector.exe':'PowerDirector',
         'lightworks.exe':'Lightworks','losslesscut.exe':'LosslessCut','avidemux.exe':'Avidemux',
         'avidmediacomposer.exe':'Media Composer','videoeditor.exe':'Video editor'}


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

def timeline_xml(edit,destination):
    """FCP 7 interchange. Only straight cuts on matching constant-rate footage."""
    from xml.etree.ElementTree import Element,SubElement,ElementTree
    from engine import probe
    if not edit.clips: raise ValueError('Add footage first.')
    first=edit.clips[0]
    fps=first.fps
    base=round(fps)
    ntsc=abs(base*1000/1001-fps)<.002
    if not ntsc and abs(fps-base)>.002:
        raise ValueError('Use constant frame rate footage for XML.')
    if any(abs(c.fps-fps)>.002 for c in edit.clips):
        raise ValueError('Use matching frame rates for XML.')
    def add(parent,key,value):
        node=SubElement(parent,key)
        node.text=str(value)
    def rate(parent):
        v=SubElement(parent,'rate')
        add(v,'timebase',base)
        add(v,'ntsc','TRUE' if ntsc else 'FALSE')
    def geometry(parent,c):
        item=SubElement(parent,'samplecharacteristics')
        rate(item)
        add(item,'width',c.width)
        add(item,'height',c.height)
        add(item,'pixelaspectratio','square')
    root=Element('xmeml',version='5')
    seq=SubElement(root,'sequence',id='sequence-1')
    add(seq,'name','Crafter rough cut')
    rate(seq)
    add(seq,'duration',round(edit.duration*fps))
    video=SubElement(SubElement(seq,'media'),'video')
    geometry(SubElement(video,'format'),first)
    track=SubElement(video,'track')
    elapsed=0.
    files={}
    for i,c in enumerate(edit.clips,1):
        a=round(elapsed*fps)
        elapsed+=c.length
        b=round(elapsed*fps)
        if b<=a: raise ValueError('Shot shorter than a frame.')
        if c.path not in files: files[c.path]=probe(c.path)
        full=files[c.path]
        start=round(c.start*fps)
        length=round(full.length*fps)
        if start+b-a>length+1: raise ValueError('Source range exceeded.')
        start=max(0,min(start,length-(b-a)))
        node=SubElement(track,'clipitem',id='clipitem-'+str(i))
        add(node,'name',Path(c.path).name)
        add(node,'duration',length)
        rate(node)
        for key,value in [('start',a),('end',b),('in',start),('out',start+b-a)]:
            add(node,key,value)
        f=SubElement(node,'file',id='file-'+str(i))
        add(f,'name',Path(c.path).name)
        add(f,'pathurl',Path(c.path).resolve().as_uri())
        rate(f)
        add(f,'duration',length)
        geometry(SubElement(SubElement(f,'media'),'video'),c)
    with open(destination,'xb') as out:
        ElementTree(root).write(out,encoding='utf-8',xml_declaration=True)
    return 'Video-only cuts saved. Import the XML in your editor. Keep source files in place.'
