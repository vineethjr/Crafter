import tempfile, unittest
from engine import *


class Tests(unittest.TestCase):
    def test_commands(self):
        for phrase,expected in [
            ('cut that video at the 9th second',('cut',9)),
            ('trim to the first ten seconds',('trim',10)),
            ('make it nine by sixteen',('ratio',9/16)),
            ('add the text like MADE BY VJR at the end of the video',('title','MADE BY VJR')),
            ('make the video suitable to 30 seconds',('fit',30)),
            ('show me the available overlays',('list',None)),
            ('select the stars overlay',('stars',None)),
            ('cut according to the beat of the audio',('beats',None))]:
            self.assertEqual(parse(phrase),expected)

    def test_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            src=p/'a sample.mp4'
            run('ffmpeg','-v','error','-f','lavfi','-i','testsrc2=size=640x480:rate=30:duration=4',
                '-f','lavfi','-i','anullsrc=d=4',src)
            silent=p/'silent.mp4'
            run('ffmpeg','-v','error','-i',src,'-an','-c:v','copy',silent)
            audio=p/'pulse.wav'
            run('ffmpeg','-v','error','-f','lavfi','-i',r'aevalsrc=if(lt(mod(t\,0.5)\,0.05)\,0.4*sin(440*2*PI*t)\,0):d=6',audio)
            e=Edit()
            e.apply('open',src)
            e.apply('cut',2)
            self.assertEqual(e.clips[1].start,2)
            e.apply('insert',silent)
            e.apply('trim',5)
            e.apply('fit',4)
            self.assertAlmostEqual(e.duration,4)
            e.apply('music',str(audio))
            e.apply('beats')
            for cmd in ['select stars overlay','make it 9:16','add colour grading','add text MADE BY VJR']:
                e.apply(*parse(cmd))
            self.assertIn('crop',e.review())
            for preview in [True,False]:
                out=e.render(p/('preview.mp4' if preview else 'final.mkv'),preview)
                v=probe(out)
                self.assertTrue(v.audio)
                self.assertAlmostEqual(v.width/v.height,9/16,2)
                self.assertAlmostEqual(v.length,e.duration,delta=.08)
                with self.assertRaises(ValueError): e.render(out,preview)


if __name__=='__main__': unittest.main()
