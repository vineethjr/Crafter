"""Real Tk dialogs and foreground polling. Editor identities in the matrix are fixtures."""
import sys,unittest,tkinter as tk
from pathlib import Path
from unittest.mock import patch
import crafter,editors


class PopupTests(unittest.TestCase):
    def setUp(self):
        self.root=tk.Tk()
        self.root.withdraw()
        with patch.object(sys,'argv',['crafter.py','--test']),patch.object(crafter.studio,'load',return_value={}):
            self.app=crafter.App(self.root)
        self.app.voice=lambda: self.fail('Unexpected microphone activation')

    def tearDown(self):
        for token in self.root.tk.call('after','info'): self.root.after_cancel(token)
        self.root.destroy()

    def tick(self,path,pid=9):
        label=editors.EDITORS.get(Path(path).name.lower(),'Other')
        with patch.object(crafter,'foreground',return_value=(pid,label,path)):
            self.app.watch()
        self.root.update_idletasks()
        return self.app.prompt

    def dismiss(self,p,text='Skip'):
        next(b for row in p.winfo_children() for b in row.winfo_children() if b['text']==text).invoke()

    def test_popup_matrix(self):
        for path in ['CapCut.exe','Adobe Premiere Pro.exe','AfterFX.exe','Resolve.exe','VN.exe','InShot.exe','Alight Motion.exe']:
            with self.subTest(path=path):
                p=self.tick(path)
                self.assertTrue(p.winfo_viewable())
                self.assertIn(editors.EDITORS[path.lower()],p.title())
                self.assertIsNone(self.app.mic)
                self.dismiss(p)
                self.assertIsNone(self.tick(path))
                self.dismiss(self.tick(path,99))

    def test_explicit_connections(self):
        self.assertIsNone(self.tick('Unrelated.exe'))
        self.app.settings={'auto':False,'connected':['Custom.exe']}
        self.assertIsNone(self.tick('CapCut.exe'))
        self.dismiss(self.tick('custom.exe'),'Type instead')
        self.app.settings={'muted':['capcut.exe']}
        self.assertIsNone(self.tick('CapCut.exe'))

    def test_real_foreground(self):
        self.app.apps={sys.executable:'Test editor'}
        self.app.settings={'auto':False,'connected':[sys.executable]}
        test=tk.Toplevel(self.root)
        test.title('Crafter foreground test')
        test.geometry('300x80')
        test.update()
        test.focus_force()
        test.update()
        actual=editors.foreground(self.app.apps)
        if not actual or actual[1]!='Test editor':
            self.skipTest('Desktop focus is unavailable')
        self.app.watch()
        self.root.update()
        self.assertTrue(self.app.prompt.winfo_viewable())
        self.dismiss(self.app.prompt)
