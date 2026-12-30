"""Local editor catalogue and reference-guided rough cuts."""
import os, json, re, subprocess
from pathlib import Path
from dataclasses import replace
from editors import EDITORS
from engine import run, probe
import numpy as np

SETTINGS=Path(os.environ['LOCALAPPDATA'])/'Crafter'/'preferences.json'


def save(settings):
    SETTINGS.parent.mkdir(exist_ok=True,parents=True)
    temp=SETTINGS.with_suffix('.tmp')
    temp.write_text(json.dumps(settings),encoding='utf8')
    temp.replace(SETTINGS)


def load():
    try: return json.loads(SETTINGS.read_text(encoding='utf8'))
    except (OSError,ValueError): return {}


def catalogue(settings):
    roots=[Path(os.environ[k]) for k in ('ProgramFiles','ProgramFiles(x86)','LOCALAPPDATA') if k in os.environ]
    paths=set(settings.get('custom',[]))
    for base in roots:
        for pattern in ['Blackmagic Design/DaVinci Resolve/Resolve.exe','Adobe/Adobe After Effects*/Support Files/AfterFX.exe',
                        'Adobe/Adobe Premiere Pro*/Adobe Premiere Pro.exe','Adobe/Adobe Photoshop*/Photoshop.exe',
                        'CapCut/Apps/CapCut.exe','CapCut/Apps/*/CapCut.exe','Programs/CapCut/CapCut.exe',
                        'Programs/VN/VN.exe','VN/VN.exe','Programs/InShot/InShot.exe','Adobe/Adobe Premiere */Adobe Premiere.exe',
                        'Programs/Alight Motion/Alight Motion.exe','Blender Foundation/Blender*/blender.exe','Shotcut/shotcut.exe',
                        'kdenlive/bin/kdenlive.exe','OpenShot Video Editor/openshot-qt.exe',
                        'Wondershare/*/Wondershare Filmora.exe','VEGAS/VEGAS Pro*/vegas*.exe']:
            paths.update(str(p) for p in base.glob(pattern))
    return {p:EDITORS.get(Path(p).name.lower(),Path(p).stem) for p in sorted(paths) if Path(p).is_file()}


def samples(c,rate=4):
    raw=run('ffmpeg','-v','error','-ss',str(c.start),'-i',c.path,'-t',str(min(c.length,90)),
            '-an','-vf',f'fps={rate},scale=64:36,format=rgb24','-f','rawvideo','-')
    data=np.frombuffer(raw,np.uint8).reshape(-1,36,64,3).astype(np.float32)
    if len(data)<2: raise ValueError('Use clips at least one second long.')
    luma=data@np.array([.299,.587,.114],np.float32)
    motion=np.abs(np.diff(luma,axis=0)).mean((1,2))
    return data,luma,motion


def reference(path):
    clip=probe(path)
    data,y,m=samples(clip)
    end=min(90,clip.length)
    cuts=[0.]
    for i in np.flatnonzero(m>max(24,np.median(m)*3.5)):
        t=(i+1)/4
        if t-cuts[-1]>=.75 and end-t>=.75: cuts.append(t)
    cuts.append(end)
    return dict(ratio=clip.width/clip.height,duration=end,shots=np.diff(cuts).tolist(),
                light=float(y.mean()),contrast=float(y.std()),color=float(data.std(axis=3).mean()))


def rough(edit,ref):
    if not edit.clips: raise ValueError('Add your own footage first.')
    if len(edit.clips)>40: raise ValueError('Choose up to 40 source shots per rough cut.')
    target=min(edit.duration,ref['duration'])
    source=list(edit.clips)
    stats=[samples(c) for c in source]
    # Preserve each input once when possible. Split long sources at reference beats.
    allocation=[]
    remaining=target
    for d in ref['shots']:
        if remaining<.01: break
        allocation.append(min(d,remaining))
        remaining-=allocation[-1]
    if len(allocation)<len(source):
        allocation=[c.length*target/edit.duration for c in source]
    result=[]
    used=[0.]*len(source)
    idx=0
    for need in allocation:
        for _ in range(len(source)):
            if need<.001: break
            j=idx%len(source)
            idx+=1
            c=source[j]
            d=min(c.length-used[j],need)
            if d<.001: continue
            result.append((j,d))
            used[j]+=d
            need-=d
    if len(result)>48: raise ValueError('Too many cuts. Use a shorter reference.')
    edits=[]
    for j,d in result:
        c=source[j]
        data,y,m=stats[j]
        count=sum(k==j for k,_ in result)
        extra=max(0,c.length-used[j])/count
        start=sum(k.length for k in edits if getattr(k,'_index',None)==j)
        start+=extra*sum(getattr(k,'_index',None)==j for k in edits)
        # Favour clear, well exposed action within this chronological window.
        score=y.std((1,2))*.45+np.minimum(np.r_[0,m],25)-np.abs(y.mean((1,2))-125)*.25
        n=max(1,round(d*4))
        lo,hi=round(start*4),min(round((start+extra)*4),len(score)-n)
        if hi>lo:
            values=np.convolve(score,np.ones(n)/n,'valid')[lo:hi+1]
            start=max(start,min(start+extra,(lo+int(np.argmax(values)))/4))
        item=replace(c,start=c.start+min(start,c.length-d),length=d)
        item._index=j
        edits.append(item)
    for item in edits: del item._index
    edit.clips=edits
    edit.cursor=len(edits)
    edit.ratio=ref['ratio']
    light,contrast,color=np.mean([(y.mean(),y.std(),data.std(axis=3).mean()) for data,y,_ in stats],axis=0)
    edit.look=(float(np.clip((ref['light']-light)/255,-.10,.10)),float(np.clip(ref['contrast']/max(contrast,1),.85,1.18)),float(np.clip(ref['color']/max(color,1),.75,1.35)))
    return f'Built {len(edits)} shots • {edit.duration:.1f}s. Preview the crop and pacing. Undo restores your footage.'


SESSION=SETTINGS.with_name('session.json')


def remember(edit,reference_profile):
    from dataclasses import asdict
    SESSION.parent.mkdir(parents=True,exist_ok=True)
    temp=SESSION.with_suffix('.tmp')
    temp.write_text(json.dumps(dict(edit=asdict(edit),ref=reference_profile)),encoding='utf8')
    temp.replace(SESSION)


def resume():
    from engine import Edit,Clip
    if not SESSION.exists(): raise ValueError('Save a session first.')
    saved=json.loads(SESSION.read_text(encoding='utf8'))
    state=saved['edit']
    state['clips']=[Clip(**c) for c in state['clips']]
    edit=Edit(**state)
    for path in [c.path for c in edit.clips]+([edit.music] if edit.music else []):
        if not Path(path).is_file(): raise ValueError('Missing source: '+path)
    return edit,saved['ref']
