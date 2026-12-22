import subprocess
import tempfile
import threading
import unittest
from pathlib import Path

import imageio_ffmpeg
from src.engine import DEFAULT
from src.exporter import export


class AudioChecks(unittest.TestCase):
    def test_preserve_original_audio(self):
        ffmpeg=imageio_ffmpeg.get_ffmpeg_exe()
        with tempfile.TemporaryDirectory() as tmp:
            source=Path(tmp)/"tone.mp4"
            dest=Path(tmp)/"ascii.mp4"
            subprocess.run([ffmpeg,"-v","error","-f","lavfi","-i","testsrc=size=160x90:rate=8",
                            "-f","lavfi","-i","sine=frequency=440","-t","1","-c:v","libx264",
                            "-pix_fmt","yuv420p","-c:a","aac",str(source)],check=True)
            self.assertTrue(export(source,dest,dict(DEFAULT,audio=True,columns=44),(160,90),8,18,
                                   1,None,threading.Event(),lambda value:None))
            audio=subprocess.check_output([ffmpeg,"-v","error","-i",str(dest),"-map","0:a:0",
                "-t","0.5","-ar","8000","-ac","1","-f","s16le","pipe:1"])
            self.assertEqual(len(audio),8000)
            self.assertGreater(len(set(audio)),32)

