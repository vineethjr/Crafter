import os,copy,queue,threading,uuid,sys
from pathlib import Path
import tkinter as tk
from tkinter import filedialog as files,messagebox as box
from engine import Edit,parse,probe
from editors import foreground,after_effects,send_to_resolve,resolve

BG='#11141b'
INK='#eef2fc'
LIME='#bafa79'
PANEL='#232a37'


class App:
    def __init__(self,r):
        self.r=r
        r.title('Crafter   /   Video assistant')
        r.configure(bg=BG,padx=20,pady=16)
        r.geometry('510x585')
        r.minsize(480,540)
        r.option_add('*Font','{Segoe UI} 10')
        self.edit=Edit()
        self.history=[]
        self.seen={}
        self.editor=None
        self.mic=None
        self.busy=False
        self.events=queue.Queue()
        self.native=tk.BooleanVar()
        self.status=tk.StringVar(value='Watching for editors  /  microphone off')
        def row():
            frame=tk.Frame(r,bg=BG)
            frame.pack(fill='x',pady=5)
            return frame
        def button(parent,text,action,accent=False):
            b=tk.Button(parent,text=text,command=action,relief='flat',bd=0,padx=10,pady=7,
                        fg=BG if accent else INK,bg=LIME if accent else PANEL,cursor='hand2')
            b.pack(side='left',padx=(0,6))
            return b
        top=row()
        tk.Label(top,text='crafter',font=('Segoe UI',23,'bold'),fg=LIME,bg=BG).pack(side='left',padx=(0,24))
        self.toggle=button(top,'Start voice',self.voice,True)
        button(top,'Minimize',r.iconify)
        tk.Label(r,textvariable=self.status,bg=BG,fg='#acc3dd',anchor='w').pack(fill='x')
        self.check=tk.Checkbutton(r,text='Direct After Effects commands',variable=self.native,
                     bg=BG,fg=INK,selectcolor=PANEL,activebackground=BG,activeforeground=INK)
        self.check.pack(anchor='w')
        self.check.config(state='disabled')
        bar=row()
        for name,cmd in [('Add clip','add clip'),('Insert','insert'),('Music','add music'),('Undo','undo'),('Review','review')]:
            button(bar,name,lambda s=cmd:self.command(s))
        self.line=tk.Canvas(r,height=60,bg=PANEL,highlightthickness=0)
        self.line.pack(fill='x',pady=6)
        self.line.bind('<Configure>',lambda e:self.draw())
        self.line.bind('<Button-1>',self.choose)
        self.log=tk.Text(r,bg=BG,fg=INK,wrap='word',height=8,relief='flat',spacing3=5,state='disabled')
        self.log.pack(fill='both',expand=True)
        self.say('Add footage or read the current Resolve shot. Click a shot to insert after it. Try “cut at 9 seconds” or “show overlays”.')
        self.input=tk.Entry(r,bg=PANEL,fg=INK,insertbackground=LIME,relief='flat')
        self.input.pack(fill='x',ipady=10,pady=5)
        self.input.bind('<Return>',lambda e:self.submit())
        bar=row()
        button(bar,'Run',self.submit,True)
        button(bar,'Preview',lambda:self.command('preview'))
        button(bar,'Export',lambda:self.command('export'))
        button(bar,'Resolve in',lambda:self.command('resolve in'))
        button(bar,'Send cuts',lambda:self.command('send cuts'))
        r.protocol('WM_DELETE_WINDOW',self.close)
        self.poll()
        r.after(750,self.watch)

    def say(self,msg):
        self.log.config(state='normal')
        self.log.insert('end',str(msg)+'\n')
        self.log.see('end')
        self.log.config(state='disabled')

    def draw(self):
        line=self.line
        line.delete('all')
        e=self.edit
        line.create_text(10,13,text=f'CRAFTER    /    {len(e.clips)} shots    {e.duration:.2f}s    {e.overlay}   {"Music" if e.music else ""}',anchor='w',fill=INK)
        x=0
        for i,c in enumerate(e.clips,1):
            end=x+line.winfo_width()*c.length/e.duration
            line.create_rectangle(x,28,end,58,fill=LIME if i==e.cursor else '#99b8ee',outline=BG)
            if end-x>24: line.create_text((x+end)/2,43,text=str(i),fill=BG)
            x=end

    def choose(self,event):
        if self.busy: return
        t=event.x*self.edit.duration/self.line.winfo_width()
        for i,c in enumerate(self.edit.clips,1):
            t-=c.length
            if t<=0:
                self.edit.cursor=i
                self.say(f'{i}  {Path(c.path).name}   {c.start:.2f} to {c.start+c.length:.2f}s')
                self.draw()
                break

    def watch(self):
        active=foreground()
        if self.editor and self.mic and active is None and self.r.state()=='iconic':
            self.stop()
        if active and active[0] not in self.seen and not self.busy:
            pid,name,path=active
            self.seen[pid]=name
            self.stop()
            self.editor=active
            ae=name=='After Effects'
            self.native.set(ae)
            self.check.config(state='normal' if ae else 'disabled')
            self.r.deiconify()
            self.r.lift()
            mode='Direct composition mode' if ae else 'Crafter timeline'
            if box.askyesno('Crafter  /  '+name,'Do you need me to assist?\n\n'+mode+' • Yes starts local microphone input.',parent=self.r):
                self.say(name+'  /  '+mode)
                self.voice()
            else: self.r.iconify()
        self.r.after(850,self.watch)

    def stop(self):
        if self.mic: self.mic.set()
        self.mic=None
        self.status.set('Watching for editors  /  microphone off')
        self.toggle.config(text='Start voice')

    def close(self):
        if self.busy or self.edit.clips:
            if not box.askyesno('Exit Crafter','Discard session and close? Wait for any export before exiting.'): return
        self.stop()
        self.r.destroy()

    def voice(self):
        if self.mic: return self.stop()
        self.mic=token=threading.Event()
        self.toggle.config(text='Stop voice')
        self.status.set('Loading Whisper base...')
        def worker():
            try:
                from voice import listen
                listen(token,lambda kind,value:self.events.put((token,kind,value)))
            except Exception as ex: self.events.put((token,'error',str(ex)))
        threading.Thread(target=worker,daemon=True).start()

    def poll(self):
        while not self.events.empty():
            token,kind,value=self.events.get()
            if token and token!=self.mic: continue
            if kind=='status': self.status.set(value)
            elif kind=='heard':
                if self.busy: self.say('Busy. Repeat when ready.')
                else: self.command(value)
            elif kind=='error':
                self.stop()
                self.say('Voice unavailable: '+value)
            else:
                self.busy=False
                new,msg=value
                if new:
                    self.history=(self.history+[self.edit])[-40:]
                    self.edit=new
                self.draw()
                self.say(msg)
        self.r.after(80,self.poll)

    def submit(self):
        s=self.input.get()
        self.input.delete(0,'end')
        if s: self.command(s)

    def command(self,s):
        self.say('› '+s)
        try:
            if self.busy: return self.say('Wait for the current operation.')
            op,x=(s,None) if s in ('resolve in','send cuts') else parse(s)
            if op=='stop': return self.stop()
            if op=='list': return self.say('Crafter overlays   ✦ Stars   /   Vignette   /   Remove overlay')
            if op=='music':
                import re
                words=re.search(r'add (?:the )?(.+?) song',s.lower())
                if words:
                    tokens=words[1].split()
                    hits=[p for p in (Path.home()/'Music').rglob('*') if p.suffix.lower() in ('.mp3','.m4a','.flac','.wav','.ogg') and all(t in p.stem.lower() for t in tokens)]
                    if len(hits)==1 and box.askyesno('Use local song?',str(hits[0])): x=str(hits[0])
            if op in ('open','insert','music') and not x:
                x=files.askopenfilename(title='Choose local music' if op=='music' else 'Choose footage')
                if not x: return
            if self.native.get():
                if not box.askyesno('After Effects',f'Send {op} {x or ""} to the active composition?'): return
                after_effects(self.editor[2],op,x)
                return self.say('Sent to After Effects. Verify there. Use Ctrl+Z there to undo.')
            if op=='undo':
                if self.history: self.edit=self.history.pop()
                return self.draw()
            if op=='export':
                x=files.asksaveasfilename(title='Lossless H.264 + PCM • choose a new filename',defaultextension='.mkv',filetypes=[('Matroska','*.mkv')])
                if not x: return
            if op=='send cuts' and not box.askyesno('Resolve','Import sources and create a new timeline with cuts only?'): return
            if op=='generate':
                x=s
                if not x: return
            self.busy=True
            self.say('Working  /  '+op)
            threading.Thread(target=self.work,args=(op,x),daemon=True).start()
        except Exception as ex: self.say(ex)

    def work(self,op,x):
        e=copy.deepcopy(self.edit)
        new=None
        try:
            if op=='review': msg=e.review()
            elif op=='send cuts': msg=send_to_resolve(e)
            elif op in ('preview','export'):
                if op=='preview':
                    import tempfile
                    x=Path(tempfile.gettempdir())/('Crafter-'+uuid.uuid4().hex+'.mp4')
                path=e.render(x,op=='preview')
                msg='Saved '+str(path)
                if op=='preview': os.startfile(str(path))
            else:
                if op=='generate':
                    from scene import generate
                    x=generate(x)
                if op=='resolve in':
                    item=resolve().GetCurrentTimeline().GetCurrentVideoItem()
                    clip=probe(item.GetMediaPoolItem().GetClipProperty('File Path'))
                    clip.start=item.GetLeftOffset()/clip.fps
                    clip.length=item.GetDuration()/clip.fps
                    e.clips.append(clip)
                    e.cursor=len(e.clips)
                else: e.apply(op,x)
                msg='Applied '+op+'  /  '+str(x or '')
                new=e
        except Exception as ex: msg='Could not finish: '+str(ex)
        self.events.put((None,'done',(new,msg)))


if __name__=='__main__':
    root=tk.Tk()
    app=App(root)
    if '--watch' in sys.argv: root.iconify()
    root.mainloop()

