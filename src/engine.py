import math
import os
from functools import lru_cache

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
import cv2
import numpy as np
import pygame
from PIL import Image, ImageColor

DEFAULT = dict(mode="Entire image or video", theme="Original image colors", ramp="Detailed",
               columns=300, font=12, spacing=0, brightness=0, contrast=1.05, gamma=1.15,
               sharpness=.55, padding=.22, speed=1., fps=30, aspect=1., adaptive=False,
               equalize=False, denoise=False, dither=False, invert=False,
               foreground="#ffffff", background="#000000", zoom=False, pan=False,
               fade=False, transitions=False, distortion=False, shimmer=False, audio=False)
RAMPS = {"Classic": " .:-=+*#%@", "Detailed": " .'\x60^,:;Il!i~+_-?][}{1)(|/tfjrxnuvczXYUJCLQ0OZmwqpdbkhao*#MW&8%B@$",
         "Blocks": " .:ioxO0#@"}
THEMES = {"Classic monochrome":"#ffffff","Soft grayscale":"#c9cdd2","Matrix green":"#62ff8a",
          "Amber terminal":"#ffbd63","Cyan cyberpunk":"#72faff","Original image colors":None,"Rainbow":None,"Neon sunset":None,"Custom":None}


class Cropper:
    def __init__(self, video=True):
        self.mesh = None
        self.box = None
        self.manual = None
        self.video = video

    def close(self):
        if self.mesh:
            self.mesh.close()
            self.mesh = None
        self.box = None

    def region(self, frame, mode, padding):
        if mode == "Entire image or video":
            return frame, True
        h,w = frame.shape[:2]
        if self.manual:
            x,y,r,b = self.manual
            return frame[int(y*h):max(int(y*h)+1,int(b*h)),int(x*w):max(int(x*w)+1,int(r*w))], True
        if self.mesh is None:
            import mediapipe as mp
            self.mesh = mp.solutions.face_mesh.FaceMesh(static_image_mode=not self.video,
                        max_num_faces=1, refine_landmarks=True, min_detection_confidence=.45)
        small = cv2.resize(frame,(min(w,720),max(1,round(h*min(w,720)/w))))
        faces = self.mesh.process(cv2.cvtColor(small,cv2.COLOR_BGR2RGB)).multi_face_landmarks
        if faces:
            points = faces[0].landmark
            ids = [33,133,159,145,160,144,362,263,386,374,385,380,70,63,105,66,107,336,296,334,293,300] if mode=="Eyes only" else range(468)
            coords = np.array([(points[i].x*w,points[i].y*h) for i in ids])
            lo,hi=coords.min(0),coords.max(0)
            extra=(hi-lo)*padding
            target=np.r_[lo-extra,hi+extra]
            self.box=target if self.box is None else self.box*.65+target*.35
        if self.box is None:
            return frame,False
        x,y,r,b=np.clip(self.box,[0,0,1,1],[w-1,h-1,w,h]).astype(int)
        return frame[y:b,x:r],bool(faces)


@lru_cache(12)
def atlas(size, spacing, ramp):
    pygame.font.init()
    font=pygame.font.Font(pygame.font.match_font("consolas,couriernew,dejavusansmono"),size)
    font.set_bold(True)
    w=max(font.size(c)[0] for c in ramp)+spacing
    h=font.get_height()
    cells=[]
    for char in ramp:
        tile=pygame.Surface((w,h))
        tile.blit(font.render(char,True,"white"),(0,0))
        cells.append(pygame.surfarray.array3d(tile)[:,:,0].T)
    order=np.argsort([c.sum() for c in cells],kind="stable")
    return np.array(cells)[order], "".join(ramp[i] for i in order)


def render(frame,s,t=0.,photo=False):
    masks,ramp=atlas(int(s["font"]),int(s["spacing"]),RAMPS[s["ramp"]])
    _,ch,cw=masks.shape
    h,w=frame.shape[:2]
    # Motion takes place inside a padded canvas so the complete photograph stays visible.
    if photo and (s["zoom"] or s["pan"]):
        scale=.95+.025*math.sin(t*.8) if s["zoom"] else .95
        mat=cv2.getRotationMatrix2D((w/2,h/2),0,scale)
        if s["pan"]:
            mat[0,2]+=w*.01*math.sin(t)
        frame=cv2.warpAffine(frame,mat,(w,h))
    cols=max(8,min(int(s["columns"]),round(2500/cw),round(2500*w/h/cw)))
    rows=max(1,min(600,round(cols*h/w*cw/ch*s["aspect"])))
    color=cv2.resize(frame,(cols,rows),interpolation=cv2.INTER_AREA)
    gray=cv2.cvtColor(color,cv2.COLOR_BGR2GRAY)
    if s["denoise"] and min(gray.shape)>=3:
        gray=cv2.medianBlur(gray,3)
    if s["equalize"]:
        gray=cv2.addWeighted(gray,.55,cv2.equalizeHist(gray),.45,0)
    if s["adaptive"]:
        gray=cv2.addWeighted(gray,.55,cv2.createCLAHE(2.,(8,8)).apply(gray),.45,0)
    values=gray.astype(np.float32)/255
    values+=s["sharpness"]*(values-cv2.GaussianBlur(values,(0,0),1))
    values=np.clip((values-.5)*s["contrast"]+.5+s["brightness"]/255,0,1)**(1/s["gamma"])
    if photo:
        if s["fade"]: values*=.63+.37*math.cos(t*math.pi/3)
        if s["shimmer"]: values*=1+.035*math.sin(t*2)
        if s["transitions"]: values+=.016*math.sin(t*3)
        if s["distortion"]:
            line=int(t*8)%rows
            values[line]=np.roll(values[line],1)
    if s["invert"]: values=1-values
    if s["dither"]:
        pattern=np.array([[-.375,.125],[.375,-.125]])
        values+=np.tile(pattern,((rows+1)//2,(cols+1)//2))[:rows,:cols]/(len(ramp)-1)
    # Match brightness to measured ink coverage, including the gaps between glyphs.
    coverage = masks.mean(axis=(1, 2))
    thresholds = (coverage[1:] + coverage[:-1]) / (2 * max(1, coverage[-1]))
    tone = np.clip(values, 0, 1)
    idx = np.searchsorted(thresholds, tone).astype(np.uint8)
    alpha=masks[idx].transpose(0,2,1,3).reshape(rows*ch,cols*cw)
    bg=ImageColor.getrgb(s["background"])
    if s["theme"] in ("Original image colors","Rainbow","Neon sunset"):
        if s["theme"]=="Original image colors":
            # Glyph density already carries luminance. Lift the ink while retaining hue.
            rgb = cv2.cvtColor(color, cv2.COLOR_BGR2RGB).astype(np.float32)
            peak = rgb.max(axis=2, keepdims=True)
            chroma = rgb / np.maximum(peak, 1)
            chroma[peak[:, :, 0] == 0] = 1
            cell_colors = np.rint(255 * (.12 + .88 * chroma)).astype(np.uint8)
        else:
            y,x=np.mgrid[:rows,:cols]
            phase=x/max(1,cols-1)*.65+y/max(1,rows-1)*.35
            if s["theme"]=="Rainbow":
                hsv=np.empty((rows,cols,3),np.uint8)
                hsv[:,:,0]=np.rint(phase*179).astype(np.uint8)
                hsv[:,:,1]=190
                hsv[:,:,2]=255
                cell_colors=cv2.cvtColor(hsv,cv2.COLOR_HSV2RGB)
            else:
                stops=np.array([[65,220,255],[150,90,255],[255,75,180],[255,184,70]])
                cell_colors=np.stack([np.interp(phase,np.linspace(0,1,len(stops)),stops[:,c]) for c in range(3)],axis=2).astype(np.uint8)
            # Lighten highlights so blue and violet areas keep facial detail.
            blend = (.20 + .50 * tone ** 2)[:, :, None]
            cell_colors = np.rint(cell_colors + (255 - cell_colors) * blend).astype(np.uint8)
        size = (cols * cw, rows * ch)
        ink = Image.fromarray(cell_colors).resize(size, Image.Resampling.NEAREST)
        image = Image.new("RGB", size, bg)
        image.paste(ink, mask=Image.fromarray(alpha))
    else:
        fg=ImageColor.getrgb(THEMES[s["theme"]] or s["foreground"])
        palette=np.rint(np.linspace(bg,fg,256)).astype(np.uint8)
        image=Image.frombytes("P",(alpha.shape[1],alpha.shape[0]),alpha.tobytes())
        image.putpalette(palette.tobytes())
        image=image.convert("RGB")
    letters=np.frombuffer(ramp.encode("ascii"),dtype=np.uint8)[idx]
    lines=[row.tobytes().decode("ascii") for row in letters]
    return image,lines

