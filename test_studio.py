import unittest,tempfile,sys
from pathlib import Path
from engine import Edit,probe,run,parse
import studio


class StudioTests(unittest.TestCase):
    def test_reference(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)
            src=p/'raw.mp4'
            ref=p/'style.mp4'
            run('ffmpeg','-v','error','-f','lavfi','-i','testsrc2=s=480x360:d=7:r=30',src)
            run('ffmpeg','-v','error','-f','lavfi','-i','color=black:s=180x320:d=2','-f','lavfi','-i','color=white:s=180x320:d=2','-filter_complex','[0:v][1:v]concat=n=2:v=1:a=0',ref)
            profile=studio.reference(ref)
            self.assertEqual(profile['shots'],[2,2])
            self.assertEqual(parse('make it like my reference')[0],'match')
            e=Edit()
            e.apply('open',src)
            studio.rough(e,profile)
            self.assertEqual(len(e.clips),2)
            self.assertGreaterEqual(e.clips[1].start,e.clips[0].start+2)
            from unittest.mock import patch
            with patch.object(studio,'SESSION',p/'save.json'):
                studio.remember(e,profile)
                recovered,profile2=studio.resume()
                self.assertEqual(profile,profile2)
                self.assertEqual(recovered.clips,e.clips)
            from editors import timeline_xml
            import xml.etree.ElementTree as xml
            timeline_xml(e,p/'cuts.xml')
            tree=xml.parse(p/'cuts.xml')
            self.assertEqual([int(n.text) for n in tree.findall('.//clipitem/end')],[60,120])
            self.assertEqual(tree.findtext('.//pathurl'),src.resolve().as_uri())
            with self.assertRaises(FileExistsError): timeline_xml(e,p/'cuts.xml')
            result=probe(e.render(p/'share.mp4'))
            self.assertAlmostEqual(result.length,4,delta=.08)
            self.assertAlmostEqual(result.width/result.height,9/16,delta=.01)

    def test_picker(self):
        import crafter, tkinter as tk
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as folder, patch.object(studio,'SETTINGS',Path(folder)/'preferences.json'):
            root=tk.Tk()
            root.withdraw()
            app=crafter.App(root)
            app.apps={'example.exe':'Example'}
            app.picker()
            def buttons(w):
                for child in w.winfo_children():
                    if isinstance(child,tk.Button): yield child
                    yield from buttons(child)
            for key,expected in [('＋',['example.exe']),('Connected  −',[])]:
                next(b for b in buttons(app.panel) if b['text']==key).invoke()
                self.assertEqual(studio.load()['connected'],expected)
            root.destroy()
