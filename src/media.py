from pathlib import Path
import cv2
import numpy as np

IMAGES={".jpg",".jpeg",".png",".webp",".bmp"}
VIDEOS={".mp4",".mov",".avi",".mkv",".webm"}

def folder_items(path):
    return sorted((p for p in Path(path).iterdir() if p.is_file() and p.suffix.lower() in IMAGES|VIDEOS),key=lambda p:p.name.casefold())

class Media:
    def __init__(self,path):
        self.path=path
        self.camera=path is None
        self.photo=not self.camera and Path(path).suffix.lower() in IMAGES
        self.cap=None
        self.fps=30.
        self.count=1
        self.next_index=0
        if self.photo:
            self.image=cv2.imdecode(np.fromfile(path,dtype=np.uint8),cv2.IMREAD_COLOR)
            if self.image is None: raise ValueError("This image could not be decoded.")
        else:
            self.cap=cv2.VideoCapture(0 if self.camera else str(path))
            if not self.cap.isOpened():
                self.close()
                raise ValueError("Cannot open camera or video.")
            fps=self.cap.get(cv2.CAP_PROP_FPS)
            self.fps=fps if 0<fps<=300 else 30.
            self.count=max(1,int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT)))
    def frame(self,index):
        if self.photo: return self.image
        if not self.camera and index!=self.next_index:
            self.cap.set(cv2.CAP_PROP_POS_FRAMES,index)
        ok,image=self.cap.read()
        self.next_index=index+1
        if not ok: raise EOFError("No readable frame.")
        return image
    def close(self):
        if self.cap is not None: self.cap.release()

