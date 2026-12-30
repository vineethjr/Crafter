"""Original animated interlude, or a user-configured local generator."""
import math,os,re,subprocess,uuid,sys
from pathlib import Path


def generate(prompt):
    folder=Path.home()/'Videos'/'Crafter'
    folder.mkdir(parents=True,exist_ok=True)
    path=folder/(uuid.uuid4().hex+'.mp4')
    plugin=os.getenv('CRAFTER_GENERATOR')
    if plugin:
        subprocess.run([sys.executable,plugin,prompt,str(path)],check=True)
        return str(path)
    if not re.search(r'\bboy\b.*\bwall\b',prompt,re.I):
        raise ValueError('Built-in scene: boy facing a wall. Set CRAFTER_GENERATOR for other scenes.')
    from PIL import Image,ImageDraw
    base=Image.new('RGB',(1280,720),'#42606a')
    d=ImageDraw.Draw(base)
    for y in range(610):
        v=int(25*y/610)
        d.line((0,y,1280,y),fill=(57+v,79+v,92+v))
    d.polygon([(220,0),(1130,0),(835,610),(0,610),(0,455)],fill='#e5b989')
    for x in [430,850]:
        d.line((x,0,x-295,610),fill='#8c7871',width=16)
    d.line((70,311,990,311),fill='#8c7871',width=18)
    d.rectangle((0,610,1280,720),fill='#283646')
    d.rectangle((0,594,1280,610),fill='#192c38')
    d.ellipse((410,630,745,672),fill='#162536')
    with subprocess.Popen(['ffmpeg','-v','error','-n','-f','rawvideo','-pix_fmt','rgb24',
                           '-s','1280x720','-r','24','-i','-','-pix_fmt','yuv420p','-crf','16',str(path)],
                          stdin=subprocess.PIPE,creationflags=0x08000000) as proc:
        for frame in range(96):
            im=base.copy()
            d=ImageDraw.Draw(im)
            t=frame/24
            for i in range(36):
                x=300+(i*137)%525+8*math.sin(t+i)
                y=(i*113-12*t)%570
                d.ellipse((x,y,x+3,y+3),fill='#fff0cb')
            dy=round(3*math.sin(t*2))
            for x in [619,666]:
                d.rounded_rectangle((x-17,493,x+17,640),9,fill='#192537')
                d.rounded_rectangle((x-23,630,x+23,653),9,fill='#101624')
                d.rectangle((x-22,646,x+22,651),fill='#ebd9bd')
            d.rounded_rectangle((575,367+dy,710,508),35,fill='#aa492e')
            d.rounded_rectangle((595,367+dy,690,519),16,fill='#db6334')
            d.ellipse((595,354+dy,691,423+dy),fill='#ad402a')
            x=643+round(6*math.sin(t))
            d.ellipse((x-55,293+dy,x+55,365+dy),fill='#a65b40')
            d.ellipse((x-51,255+dy,x+51,363+dy),fill='#1b1a25')
            for i in range(7):
                a=i*.47
                u=x-39*math.cos(a)
                v=303+dy-37*math.sin(a)
                d.ellipse((u-17,v-18,u+17,v+18),fill='#1b1a25')
            zoom=round(frame*.45)
            proc.stdin.write(im.crop((zoom,zoom*9//16,1280-zoom,720-zoom*9//16)).resize(im.size).tobytes())
        proc.stdin.close()
        if proc.wait(): raise ValueError('Could not render the interlude.')
    return str(path)
