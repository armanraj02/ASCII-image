import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

import cv2
import numpy as np
from PIL import Image
from matplotlib import get_data_path

from src.app import Studio
from src.engine import Cropper,DEFAULT,render
from src.exporter import export
from src.media import Media,folder_items

class StudioChecks(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.pic=self.root/"gradient.png"
        self.clip=self.root/"motion.avi"
        self.frame=np.repeat(np.tile(np.arange(160,dtype=np.uint8),(96,1))[:,:,None],3,axis=2)
        cv2.imwrite(str(self.pic),self.frame)
        writer=cv2.VideoWriter(str(self.clip),cv2.VideoWriter_fourcc(*"MJPG"),10,(160,96))
        for i in range(12):writer.write(np.roll(self.frame,i*3,1))
        writer.release()
        self.s=dict(DEFAULT,columns=60,font=10)
    def test_sources_and_detection(self):
        self.assertEqual(len(folder_items(self.root)),2)
        media=Media(self.clip)
        self.assertFalse(np.array_equal(media.frame(1),media.frame(10)))
        media.close()
        detector=Cropper(False)
        self.addCleanup(detector.close)
        self.assertIs(detector.region(self.frame,"Entire image or video",0)[0],self.frame)
        self.assertFalse(detector.region(self.frame,"Eyes only",.2)[1])
        face=cv2.imread(str(Path(get_data_path())/"sample_data"/"grace_hopper.jpg"))
        eyes,ok=detector.region(face,"Eyes only",.2)
        self.assertTrue(ok)
        self.assertLess(eyes.shape[0],face.shape[0]/3)
        detector.manual=(.25,.25,.75,.75)
        self.assertEqual(detector.region(self.frame,"Eyes only",0)[0].shape[:2],(48,80))
        with self.assertRaises(ValueError):Media(self.root/"invalid.mp4")
    def test_exports(self):
        image,lines=render(self.frame,self.s)
        self.assertGreater(len(set("".join(lines))),3)
        for suffix,path in [(".mp4",self.clip),(".gif",self.pic)]:
            dest=self.root/("art"+suffix)
            self.assertTrue(export(path,dest,self.s,(192,192),10,20,.5,None,threading.Event(),lambda p:None))
            if suffix==".gif":
                with Image.open(dest) as im:self.assertEqual(im.n_frames,5)
            else:
                m=Media(dest)
                self.assertEqual(m.count,12)
                frame=m.frame(0)
                self.assertEqual(frame.shape[:2],(192,192))
                self.assertLess(frame[0].mean(),3)
                m.close()
        stop=threading.Event()
        stop.set()
        dest=self.root/"cancel.mp4"
        self.assertFalse(export(self.pic,dest,self.s,(160,96),5,20,1,None,stop,lambda p:None))
        self.assertFalse(dest.exists())
    def test_gui(self):
        with patch("src.app.CONFIG",self.root/"config.json"):
            studio=Studio()
            try:
                studio.update()
                with patch("src.app.filedialog.askopenfilename",return_value=str(self.pic)):studio.open_file()
                studio.update_idletasks()
                studio.draw()
                self.assertTrue(studio.media.photo)
                for ext in ("png","txt"):
                    dest=self.root/("save."+ext)
                    with patch("src.app.filedialog.asksaveasfilename",return_value=str(dest)):studio.save_frame()
                    self.assertGreater(dest.stat().st_size,20)
                studio.adjust(10)
                self.assertGreater(studio.s["columns"],DEFAULT["columns"])
                studio.settings()
                self.assertTrue(studio.settings_win.winfo_exists())
                studio.settings()
                studio.cinema()
                studio.update()
                self.assertTrue(studio.attributes("-fullscreen"))
                studio.escape()
                with patch("src.app.filedialog.askopenfilename",return_value=str(self.clip)):studio.open_file()
                studio.seek(.5)
                studio.tick()
                self.assertEqual(studio.index,5)
                with patch("src.app.filedialog.askdirectory",return_value=str(self.root)),patch.object(studio,"browser") as browser:
                    studio.folder()
                    self.assertIn(self.clip,browser.call_args.args[0])
            finally:studio.quit_app()

