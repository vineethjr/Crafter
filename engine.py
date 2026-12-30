"""Non-destructive edit decisions. Times are seconds on the output timeline."""
import json, re, subprocess, tempfile
from dataclasses import dataclass, field, replace
from pathlib import Path
from fractions import Fraction
import numpy as np


def run(*args, cwd=None):
    p = subprocess.run(args, capture_output=True, cwd=cwd, creationflags=0x08000000)
    if p.returncode:
        raise ValueError(p.stderr.decode(errors='replace')[-450:])
    return p.stdout


@dataclass
class Clip:
    path: str
    start: float
    length: float
    width: int
    height: int
    fps: float
    audio: bool


def probe(path):
    data = json.loads(run('ffprobe','-v','error','-show_streams','-show_format','-of','json',path))
    v = next((s for s in data['streams'] if s['codec_type']=='video' and not s['disposition']['attached_pic']),None)
    if not v:
        raise ValueError('Choose a video.')
    w,h = v['width'],v['height']
    if any(s.get('rotation',0)%180 for s in v.get('side_data_list',[])):
        w,h = h,w
    return Clip(str(Path(path).resolve()),0,float(v.get('duration') or data['format']['duration']),
                w,h,float(Fraction(v['avg_frame_rate'] if v['avg_frame_rate']!='0/0' else '30')),
                any(s['codec_type']=='audio' for s in data['streams']))


def parse(raw):
    s = raw.lower().strip(' .!?')
    text = re.search(r'\btext\s+(?:like\s+|saying\s+)?(.+?)(?:\s+at the end.*)?$',raw.strip(' .!?'),re.I)
    if text:
        return 'title',text[1].strip(' "\'')
    if re.search(r"\b(don't|never|not|cancel|dont)\b",s):
        raise ValueError('Skipped negative command.')
    for i,word in enumerate('zero one two three four five six seven eight nine ten eleven twelve'.split()+['sixteen','twenty','thirty','ninth','tenth']):
        s = re.sub(r'\b'+word+r'\b',str(i if i<13 else [16,20,30,9,10][i-13]),s)
    if 'reference' in s:
        return ('match' if re.search('match|like|apply|use|copy|follow|style',s) else 'reference'),None
    if 'vertical' in s or 'portrait' in s: return 'ratio',9/16
    if 'landscape' in s or 'horizontal' in s: return 'ratio',16/9
    if 'square' in s: return 'ratio',1
    if 'generate' in s: return 'generate',raw
    if 'beat' in s: return 'beats',None
    if 'song' in s or 'music' in s or 'add audio' in s: return 'music',None
    if 'overlay' in s and ('show' in s or 'available' in s): return 'list',None
    for key,words in dict(undo=['undo'],stars=['star'],vignette=['vignette'],clear=['remove overlay'],
                          grade=['grading','grade'],instance=['instanc','duplicate'],
                          review=['analys','analyz','review'],preview=['preview'],export=['export'],
                          insert=['insert'],open=['open video','add clip'],stop=['stop listening']).items():
        if any(w in s for w in words): return key,None
    ratio = re.search(r'\b(9|16|1)\s*(?:by|to|:|x)\s*(16|9|1)\b',s)
    if ratio and (ratio[1],ratio[2]) in [('9','16'),('16','9'),('1','1')]:
        return 'ratio',int(ratio[1])/int(ratio[2])
    t = re.search(r'\d+(?:\.\d+)?',s)
    if t and float(t[0])>0 and 'minute' not in s:
        for op,pattern in [('fit','fit|suitable|unnecessary|highlight'),('trim','trim|first'),('cut','cut|split')]:
            if re.search(pattern,s): return op,float(t[0])
    raise ValueError('Try “cut at 9 seconds”, “trim to 10 seconds” or “show overlays”.')


def energy_peaks(path,duration):
    data = run('ffmpeg','-v','error','-i',path,'-t',str(duration),'-vn','-ac','1','-ar','8000','-f','f32le','-')
    x = np.frombuffer(data,np.float32)
    e = np.mean(x[:len(x)//160*160].reshape(-1,160)**2,axis=1)
    if len(e)<10: return []
    d = np.diff(np.sqrt(e),prepend=0)
    peaks = []
    for i in np.flatnonzero(d>max(.005,np.percentile(d,94))):
        if i>15 and (not peaks or i*.02-peaks[-1]>.35):
            peaks.append(i*.02)
    return peaks


@dataclass
class Edit:
    clips: list = field(default_factory=list)
    ratio: float = 0
    overlay: str = ''
    title: str = ''
    music: str = ''
    look: tuple = ()
    grade: bool = False
    fades: bool = False
    cursor: int = 0

    @property
    def duration(self):
        return sum(c.length for c in self.clips)

    def apply(self,op,x=None):
        a=self.clips
        total=self.duration
        if op in ('open','insert','generate'):
            pos=len(a) if op=='open' else self.cursor
            a.insert(pos,probe(x))
            self.cursor=pos+1
            return
        if not a: raise ValueError('Add a video first.')
        if op in ('ratio','music','title'): setattr(self,op,x)
        elif op=='grade': self.grade=True
        elif op in ('stars','vignette','clear'): self.overlay='' if op=='clear' else op
        elif op=='instance':
            a.insert(self.cursor,replace(a[self.cursor-1]))
            self.cursor+=1
        elif op in ('cut','trim'):
            if not 0<x<total: raise ValueError('Time must be inside the timeline.')
            for i,c in enumerate(a):
                if x<=c.length+1e-7:
                    self.cursor=i+1
                    if x<c.length-1e-7:
                        a[i:i+1]=[replace(c,length=x),replace(c,start=c.start+x,length=c.length-x)]
                    if op=='trim': del a[i+1:]
                    break
                x-=c.length
        elif op=='fit':
            if x>total: raise ValueError('Add more footage to reach that duration.')
            for c in a:
                length=c.length*x/total
                c.start+=(c.length-length)/2
                c.length=length
        elif op=='beats':
            if not self.music or len(a)<2: raise ValueError('Add local music and at least two shots.')
            peaks=energy_peaks(self.music,total)
            end=0
            for c in a[:-1]:
                options=[t for t in peaks if end+c.length*.5<t<=end+c.length]
                if not options: raise ValueError('No strong onset near a cut. Try another track or longer shots.')
                c.length=options[-1]-end
                end=options[-1]
            self.fades=True
        else: raise ValueError('Unsupported action.')

    def review(self):
        tips=[f'{self.duration:.2f}s | {len(self.clips)} shots']
        if not self.clips: return 'Add a video first.'
        for i,c in enumerate(self.clips[:12]):
            data=run('ffmpeg','-v','error','-ss',str(c.start),'-i',c.path,'-t',str(min(c.length,6)),
                     '-vf','fps=3,scale=64:36,format=gray','-f','rawvideo','-')
            frames=np.frombuffer(data,np.uint8).reshape(-1,2304).astype(float)
            if len(frames):
                if frames.mean()<55: tips.append(f'Shot {i+1} looks dark. Lift shadows.')
                if frames.mean()>210: tips.append(f'Shot {i+1} is bright. Reduce highlights.')
                if len(frames)>6 and np.abs(np.diff(frames,axis=0)).mean()<2:
                    tips.append(f'Shot {i+1} has little movement. Try a shorter hold.')
            if self.ratio and abs(c.width/c.height-self.ratio)>.2:
                tips.append(f'Check the centre crop in shot {i+1} for clipped faces.')
        if not self.music and not any(c.audio for c in self.clips): tips.append('Silent timeline. Consider a voiceover.')
        if max(c.length for c in self.clips)>8: tips.append('Try breaking up the longest shot with a cutaway.')
        return '\n'.join(tips+['Play a preview to check pacing and title readability.'])

    def render(self,out,preview=False):
        if not self.clips: raise ValueError('Add a video first.')
        first=self.clips[0]
        ratio=self.ratio or first.width/first.height
        h=min(first.height,round(first.width/ratio))
        if preview: h=min(h,540)
        if len(self.clips)>48: raise ValueError('Export up to 48 shots per batch.')
        w,h=max(2,round(h*ratio/2)*2),max(2,h//2*2)
        fps=min(first.fps,30) if preview else first.fps
        args=['ffmpeg','-v','error','-nostdin','-n']
        graph=[]
        links=''
        for i,c in enumerate(self.clips):
            d=c.length
            args+=['-ss',str(c.start),'-t',str(d),'-i',c.path]
            vf=f'[{i}:v:0]setpts=PTS-STARTPTS,fps={fps},scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},setsar=1,format=yuv420p'
            if self.fades:
                f=min(.12,d/4)
                vf+=f',fade=in:d={f},fade=out:st={d-f}:d={f}'
            graph.append(vf+f'[v{i}]')
            af=f'[{i}:a:0]asetpts=PTS-STARTPTS,aresample=48000' if c.audio else 'anullsrc=r=48000:cl=stereo'
            graph.append(af+f',aformat=channel_layouts=stereo,apad,atrim=duration={d}[a{i}]')
            links+=f'[v{i}][a{i}]'
        n=len(self.clips)
        graph.append(links+f'concat=n={n}:v=1:a=1[video][sound]')
        effects=['null']
        if self.look:
            b,c,s=self.look
            effects.append(f'eq=brightness={b}:contrast={c}:saturation={s}')
        if self.grade: effects.append('eq=contrast=1.07:saturation=1.15:brightness=0.015')
        if self.overlay=='vignette': effects.append('vignette')
        if self.overlay=='stars':
            for i in range(19):
                effects.append(f"drawtext=fontfile=font.ttf:text='*':fontsize={max(12,w//28)}:fontcolor=white:x={((i*73+17)%101)*w//101}:y={((i*47+5)%103)*h//103}:alpha='0.55+0.45*sin(4*t+{i})'")
        if self.title:
            size=max(8,min(w//10,int(w*1.4/len(self.title))))
            effects.append(f"drawtext=fontfile=font.ttf:textfile=title.txt:expansion=none:fontcolor=white:fontsize={size}:x=(w-tw)/2:y=h*0.76:box=1:boxcolor=black@0.55:boxborderw=6:enable='gte(t,{max(0,self.duration-3)})'")
        graph.append('[video]'+','.join(effects)+'[v]')
        if self.music:
            args+=['-i',self.music]
            graph.append(f'[{n}:a:0]volume=0.4[bg];[sound][bg]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.96[a]')
        else: graph.append('[sound]anull[a]')
        import shutil,os
        out=Path(out).resolve()
        if out.exists(): raise ValueError("Output already exists.")
        with tempfile.TemporaryDirectory() as tmp:
            if self.title or self.overlay=='stars':
                shutil.copy(Path(os.environ['WINDIR'])/'Fonts/arial.ttf',Path(tmp)/'font.ttf')
                (Path(tmp)/'title.txt').write_text(self.title,encoding='utf8')
            run(*args,'-filter_complex',';'.join(graph),'-map','[v]','-map','[a]','-c:v','libx264',
                '-preset','ultrafast' if preview else 'medium','-crf','25' if preview else ('16' if out.suffix.lower()=='.mp4' else '0'),
                '-c:a','aac' if preview or out.suffix.lower()=='.mp4' else 'pcm_s24le','-t',str(self.duration),str(out),cwd=tmp)
        return out

