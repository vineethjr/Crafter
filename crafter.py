import os,copy,queue,threading,uuid,sys
from pathlib import Path
import studio,subprocess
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
        r.geometry('560x730')
        self.settings=studio.load()
        self.apps=studio.catalogue(self.settings)
        self.ref=None
        r.minsize(555,665)
        r.option_add('*Font','{Segoe UI} 10')
        self.edit=Edit()
        self.history=[]
        self.seen={}
        self.prompt=None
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
        button(top,'My editors',self.picker)
        button(top,'Minimize',r.iconify)
        guide=row()
        button(guide,'1   Reference',lambda:self.command('reference'))
        button(guide,'2   Match style',lambda:self.command('match reference'),True)
        button(guide,'3   Preview',lambda:self.command('preview'))
        button(guide,'Save MP4',lambda:self.command('save mp4'))
        tk.Label(r,textvariable=self.status,bg=BG,fg='#acc3dd',anchor='w').pack(fill='x')
        self.check=tk.Checkbutton(r,text='Direct After Effects commands',variable=self.native,
                     bg=BG,fg=INK,selectcolor=PANEL,activebackground=BG,activeforeground=INK)
        self.check.pack(anchor='w')
        self.check.config(state='disabled')
        bar=row()
        for name,cmd in [('Add clip','add clip'),('Insert','insert'),('Music','add music'),('Undo','undo'),('Review','review')]:
            button(bar,name,lambda s=cmd:self.command(s))
        projects=row()
        button(projects,'Save session',lambda:self.session(False))
        button(projects,'Resume session',lambda:self.session(True))
        button(projects,'Clear timeline',self.clear)
        button(projects,'Cuts XML',lambda:self.command('export xml'))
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
        if '--watch' not in sys.argv and '--test' not in sys.argv: r.after(250,self.picker)

    def picker(self):
        if getattr(self,'panel',None) and self.panel.winfo_exists():
            self.panel.lift()
            return
        p=self.panel=tk.Toplevel(self.r)
        p.title('Crafter  /  My editors')
        p.configure(bg=BG,padx=22,pady=20)
        p.transient(self.r)
        def label(parent,text,size,color=INK):
            tk.Label(parent,text=text,fg=color,bg=BG,font=('Segoe UI',size),justify='left').pack(anchor='w',pady=3)
        def action(parent,text,fn,hot=False):
            tk.Button(parent,text=text,command=fn,bg=LIME if hot else PANEL,fg=BG if hot else INK,
                      relief='flat',padx=12,pady=6,cursor='hand2').pack(side='right',padx=4)
        label(p,'MY EDITORS    /    WINDOWS',9,LIME)
        label(p,'Where do you edit?',20)
        label(p,'Press + to get a voice prompt when that editor opens.\nKeep Crafter running. You can disconnect at any time.',10,'#acc3dd')
        auto=tk.BooleanVar(value=self.settings.get('auto',True))
        def set_auto():
            self.settings['auto']=auto.get()
            studio.save(self.settings)
            self.seen.clear()
        tk.Checkbutton(p,text='Also prompt for recognized video editors without +',variable=auto,
                       bg=BG,fg=INK,selectcolor=PANEL,command=set_auto).pack(anchor='w')
        body=tk.Frame(p,bg=BG)
        body.pack(fill='x',pady=14)
        def toggle(path):
            connected=self.settings.setdefault('connected',[])
            if path in connected:
                connected.remove(path)
                self.settings.setdefault('muted',[]).append(path)
                if self.editor and self.editor[2].lower()==path.lower():
                    if self.prompt:
                        self.prompt.destroy()
                        self.prompt=None
                    self.stop()
                    self.native.set(False)
                    self.check.config(state='disabled')
                    self.editor=None
            else:
                connected.append(path)
                self.settings['muted']=[x for x in self.settings.get('muted',[]) if x.lower()!=path.lower()]
            studio.save(self.settings)
            self.seen.clear()
            refresh()
        def browse():
            path=files.askopenfilename(parent=p,filetypes=[('Editor executable','*.exe')])
            if path:
                path=str(Path(path))
                self.settings.setdefault('custom',[]).append(path)
                studio.save(self.settings)
                self.apps=studio.catalogue(self.settings)
                refresh()
        def refresh():
            for child in body.winfo_children(): child.destroy()
            if not self.apps: label(body,'No known editors found. Browse for your editor below.',10)
            for path,name in self.apps.items():
                row=tk.Frame(body,bg=BG)
                row.pack(fill='x',pady=5)
                linked=path in self.settings.get('connected',[])
                action(row,'Connected  −' if linked else '＋',lambda path=path:toggle(path),not linked)
                action(row,'Open',lambda path=path:launch(path))
                label(row,name,12)
                label(row,{'After Effects':'Direct controls • experimental','DaVinci Resolve':'Import shot and send cuts'}.get(name,'Independent timeline'),9,'#acc3dd')
        def launch(path):
            if not Path(path).is_file(): return box.showerror('Editor unavailable','Locate the executable again.')
            try:
                os.startfile(path)
            except OSError as ex:
                self.say(f'Windows could not launch {Path(path).name}: {ex}. Try opening it from Start with Crafter running.')
                p.destroy()
                return
            p.destroy()
        refresh()
        foot=tk.Frame(p,bg=BG)
        foot.pack(fill='x')
        action(foot,'Continue to studio',p.destroy,True)
        action(foot,'Browse for editor',browse)


    def clear(self):
        if self.busy: return
        if self.edit.clips and box.askyesno('New timeline','Clear the current timeline? You can undo this.'):
            self.history=(self.history+[self.edit])[-40:]
            self.edit=Edit()
            self.draw()

    def session(self,restore):
        if self.busy: return
        try:
            if restore:
                edit,ref=studio.resume()
                self.history=(self.history+[self.edit])[-40:]
                self.edit,self.ref=edit,ref
                self.draw()
                self.say('Session restored. Undo returns to the previous timeline.')
            else:
                if not self.edit.clips: return self.say('Add a clip before saving.')
                if studio.SESSION.exists() and not box.askyesno('Save session','Replace the previously saved session?'): return
                studio.remember(self.edit,self.ref)
                self.say('Session saved locally. Keep your original files in place.')
        except Exception as ex: self.say(ex)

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

    def eligible(self,active):
        if not active: return False
        _,name,path=active
        def contains(key):
            return any(path.casefold()==v.casefold() for v in self.settings.get(key,[]))
        if contains('muted'): return False
        if contains('connected'): return True
        from editors import EDITORS
        return bool(self.settings.get('auto',True) and name!='Photoshop'
                    and Path(path).name.lower() in EDITORS)

    def watch(self):
        try:
            active=foreground(self.apps)
            if self.mic and self.editor and not active and self.r.focus_displayof() is None:
                self.stop()
            if not self.eligible(active) or self.busy or self.prompt is not None: return
            pid,name,path=active
            if self.seen.get(pid)==path: return
            self.seen[pid]=path
            if len(self.seen)>256: self.seen.pop(next(iter(self.seen)))
            self.ask_editor(active)
        finally:
            self.r.after(550,self.watch)

    def ask_editor(self,active):
        self.stop()
        pid,name,path=active
        self.editor=active
        ae=name=='After Effects'
        self.native.set(False)
        self.check.config(state='normal' if ae else 'disabled')
        p=self.prompt=tk.Toplevel(self.r)
        p.title('Crafter / '+name)
        p.configure(bg=BG,padx=20,pady=16)
        p.resizable(False,False)
        p.attributes('-topmost',True)
        mode='Active composition' if ae else ('Shot import and cuts' if name=='DaVinci Resolve' else 'Independent Crafter timeline')
        tk.Label(p,text='CRAFTER    /    '+name,fg=LIME,bg=BG,font=('Segoe UI',10,'bold')).pack(anchor='w')
        tk.Label(p,text='Do you need me to assist?',fg=INK,bg=BG,font=('Segoe UI',16,'bold')).pack(anchor='w',pady=8)
        tk.Label(p,text=mode,fg='#acc3dd',bg=BG).pack(anchor='w')
        buttons=tk.Frame(p,bg=BG)
        buttons.pack(anchor='w',pady=(14,0))
        def answer(choice):
            if self.prompt!=p: return
            self.prompt=None
            p.destroy()
            if choice=='Skip': return
            if getattr(self,'panel',None) and self.panel.winfo_exists(): self.panel.destroy()
            self.r.deiconify()
            self.r.lift()
            self.native.set(ae)
            self.say(name+' / '+mode)
            if choice=='Yes, start voice': self.voice()
        for label in ('Yes, start voice','Type instead','Skip'):
            hot=label.startswith('Yes')
            tk.Button(buttons,text=label,command=lambda v=label:answer(v),bg=LIME if hot else PANEL,
                      fg=BG if hot else INK,padx=9,pady=6,relief='flat').pack(side='left',padx=3)
        p.protocol('WM_DELETE_WINDOW',lambda:answer('Skip'))
        p.bind('<Escape>',lambda e:answer('Skip'))
        p.update_idletasks()
        p.geometry('+%d+%d'%(max(0,p.winfo_screenwidth()-p.winfo_reqwidth()-35),55))
        p.lift()
        p.after(30000,lambda:answer('Skip'))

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
            if s.lower().strip(' .') in ('export xml','export cuts','premiere xml','export for premiere'):
                op='xml'
                x=files.asksaveasfilename(title='Video cuts only • FCP 7 XML',defaultextension='.xml',filetypes=[('Timeline','*.xml')])
                if not x: return
            elif s=='save mp4': op,x='mp4',None
            elif s in ('resolve in','send cuts'): op,x=s,None
            else: op,x=parse(s)
            if self.native.get() and op in ('xml','open','insert','reference','match','preview','mp4','generate'):
                if not box.askyesno('Switch to studio','Use the independent Crafter timeline for this command?'): return
                self.native.set(False)
            if op=='reference':
                x=files.askopenfilename(title='Choose a reference video • analysed locally')
                if not x: return
            if op=='match' and not self.ref: return self.say('Choose a reference first. Then add your footage and match style.')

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
            if op=='mp4':
                x=files.asksaveasfilename(title='Shareable H.264 + AAC',defaultextension='.mp4',filetypes=[('Video','*.mp4')])
                if not x: return
            if op=='export':
                x=files.asksaveasfilename(title='Lossless H.264 + PCM • choose a new filename',defaultextension='.mkv',filetypes=[('Matroska','*.mkv')])
                if not x: return
            if op=='send cuts' and not box.askyesno('Resolve','Import sources and create a new timeline with cuts only?'): return
            if op=='generate':
                x=s
                if not x: return
            if op in ('preview','export','mp4'): self.stop()
            self.busy=True
            self.say('Working  /  '+op)
            threading.Thread(target=self.work,args=(op,x),daemon=True).start()
        except Exception as ex: self.say(ex)

    def work(self,op,x):
        e=copy.deepcopy(self.edit)
        new=None
        try:
            if op=='xml':
                from editors import timeline_xml
                msg=timeline_xml(e,x)
            elif op=='reference':
                self.ref=studio.reference(x)
                msg=f"Reference  /  {self.ref['duration']:.1f}s • {len(self.ref['shots'])} estimated shots. Add footage and say ‘match reference’."
            elif op=='match':
                msg=studio.rough(e,self.ref)
                new=e
            elif op=='review': msg=e.review()
            elif op=='send cuts': msg=send_to_resolve(e)
            elif op in ('preview','export','mp4'):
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

