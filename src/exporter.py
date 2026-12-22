import os
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageOps
import imageio_ffmpeg
from .media import Media
from .engine import Cropper, render


def fit(image,size,background):
    artwork=ImageOps.contain(image,size,Image.Resampling.LANCZOS)
    canvas=Image.new("RGB",size,background)
    canvas.paste(artwork,((size[0]-artwork.width)//2,(size[1]-artwork.height)//2))
    return canvas


def export(path,dest,s,size,fps,quality,duration,manual,cancel,progress):
    media=Media(path)
    crop=Cropper(not media.photo)
    crop.manual=manual
    proc=None
    tmp=None
    try:
        frame=media.frame(0)
        roi,_=crop.region(frame,s["mode"],s["padding"])
        if size is None:
            size=(max(2,roi.shape[1]//2*2),max(2,roi.shape[0]//2*2))
        duration=duration if media.photo else media.count/media.fps
        count=max(1,round(duration*fps))
        dest=Path(dest)
        fd,tmp=tempfile.mkstemp(dir=dest.parent,suffix=dest.suffix)
        os.close(fd)
        args=[imageio_ffmpeg.get_ffmpeg_exe(),"-hide_banner","-loglevel","error","-y","-f","rawvideo",
              "-pix_fmt","rgb24","-s",f"{size[0]}x{size[1]}","-r",str(fps),"-i","pipe:0"]
        if dest.suffix.lower()==".mp4":
            if s["audio"] and not media.photo:
                args+=["-i",str(path),"-map","0:v","-map","1:a?","-c:a","aac"]
            args+=["-c:v","libx264","-preset","veryfast","-crf",str(quality),"-pix_fmt","yuv420p","-movflags","+faststart"]
        else:
            args+=["-loop","0"]
        with tempfile.TemporaryFile() as log:
            proc=subprocess.Popen(args+[tmp],stdin=subprocess.PIPE,stderr=log,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
            last=0
            for i in range(count):
                if cancel.is_set(): return False
                t=i/fps
                index=min(media.count-1,int(t*media.fps))
                if index!=last:
                    frame=media.frame(index)
                    roi,_=crop.region(frame,s["mode"],s["padding"])
                    last=index
                img,_=render(roi,s,t,media.photo)
                try:
                    proc.stdin.write(fit(img,size,s["background"]).tobytes())
                except BrokenPipeError:
                    log.seek(0)
                    raise RuntimeError(log.read().decode(errors="replace") or "Encoder closed.")
                progress((i+1)/count)
            proc.stdin.close()
            if proc.wait():
                log.seek(0)
                raise RuntimeError(log.read().decode(errors="replace"))
        if cancel.is_set(): return False
        os.replace(tmp,dest)
        return True
    finally:
        if proc and proc.poll() is None:
            proc.kill()
            proc.wait()
        if proc and proc.stdin and not proc.stdin.closed:
            proc.stdin.close()
        if tmp and os.path.exists(tmp): os.unlink(tmp)
        crop.close()
        media.close()

