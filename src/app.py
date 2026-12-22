import json
import queue
import shutil
import subprocess
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import colorchooser, filedialog, messagebox, ttk

import cv2
from PIL import Image, ImageOps, ImageTk

from .engine import Cropper, DEFAULT, RAMPS, THEMES, render
from .exporter import export
from .media import IMAGES, VIDEOS, Media, folder_items

BASE=Path(__file__).resolve().parents[1]
CONFIG=BASE/"config"/"settings.json"
BG="#101315"
PANEL="#191e20"
INK="#eef1ec"
MUTED="#a6b4b1"
ACCENT="#9de4c2"

def button(parent,text,action,**kwargs):
    return tk.Button(parent,text=text,command=action,bg=PANEL,fg=INK,activebackground="#35453f",
                     activeforeground=INK,bd=0,padx=12,pady=7,cursor="hand2",**kwargs)

def label(parent,text,size=10,color=INK):
    return tk.Label(parent,text=text,bg=parent.cget("bg"),fg=color,font=("Segoe UI",size),anchor="w")

def clock(t):
    return f"{int(t)//60:02d}:{int(t)%60:02d}.{int(t*10)%10}"

class Studio(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("ASCII EYES — Digital Emotions")
        self.geometry("1200x780")
        self.minsize(720,480)
        self.configure(bg=BG)
        try: saved=json.loads(CONFIG.read_text(encoding="utf-8-sig"))
        except (OSError,ValueError): saved={}
        self.s=DEFAULT.copy()
        for key,value in saved.get("settings",{}).items():
            if key in DEFAULT and type(value)==type(DEFAULT[key]): self.s[key]=value
        self.recent=saved.get("recent",[])[:12]
        self.media=None
        self.frame=None
        self.crop=Cropper()
        self.playing=self.original=self.full=self.hidden=False
        self.loop=True
        self.t=0.
        self.last=time.monotonic()
        self.index=-1
        self.art=None
        self.lines=[]
        self.settings_win=self.job=self.audio=None
        self.dirty=True
        self.ignore_seek=False
        self.library=[]
        self.toolbar=tk.Frame(self,bg=BG,padx=14,pady=8)
        self.toolbar.pack(fill="x")
        label(self.toolbar,"ASCII EYES",16).pack(side="left")
        for name,fn in [("Home",self.home),("Open",self.open_file),("Folder",self.folder),("Settings",self.settings),
                        ("Enhance",self.enhance_image),("Original",self.toggle_original),("Export",self.export_dialog),("Cinema",self.cinema)]:
            button(self.toolbar,name,fn).pack(side="left",padx=2)
        self.footer=tk.Frame(self,bg=BG)
        self.footer.pack(side="bottom",fill="x")
        self.info=label(self.footer,"",9,MUTED)
        self.info.pack(fill="x",padx=16)
        self.controls=tk.Frame(self.footer,bg=BG,padx=12,pady=5)
        self.controls.pack(fill="x")
        self.playbtn=button(self.controls,"Play",self.play)
        self.playbtn.pack(side="left")
        for name,fn in [("↺",lambda:self.seek(0)),("‹",lambda:self.step(-1)),("›",lambda:self.step(1)),("Loop",self.toggle_loop)]:
            button(self.controls,name,fn).pack(side="left")
        self.slider=ttk.Scale(self.controls,from_=0,to=1,command=self.slide)
        self.slider.pack(side="left",expand=True,fill="x",padx=12)
        self.timestamp=label(self.controls,"00:00.0")
        self.timestamp.pack(side="left")
        self.stage=tk.Canvas(self,bg="black",highlightthickness=0)
        self.stage.pack(fill="both",expand=True)
        self.stage.bind("<Configure>",lambda e:setattr(self,"dirty",True))
        self.menu=tk.Frame(self.stage,bg=BG,padx=44,pady=36)
        label(self.menu,"ASCII EYES",36).grid(row=0,column=0,columnspan=2,sticky="w")
        label(self.menu,"Digital Emotions",16,ACCENT).grid(row=1,column=0,columnspan=2,sticky="w",pady=(0,22))
        for i,(name,fn) in enumerate([("Open Image",lambda:self.open_file(IMAGES)),("Open Video",lambda:self.open_file(VIDEOS)),
                ("Open Folder",self.folder),("Start Webcam",lambda:self.load(None)),("Recent Files",self.recents),
                ("Settings",self.settings),("Exit",self.quit_app)]):
            button(self.menu,name,fn,width=15).grid(row=2+i//2,column=i%2,sticky="ew",padx=3,pady=3)
        shortcuts={"o":self.open_file,"b":self.folder,"space":self.play,"f":self.cinema,"r":lambda:self.seek(0),
                   "l":self.toggle_loop,"Up":lambda:self.adjust(10),"Down":lambda:self.adjust(-10),
                   "Left":lambda:self.seek(self.t-5),"Right":lambda:self.seek(self.t+5),"s":self.save_frame,
                   "e":self.export_dialog,"h":self.hide,"Escape":self.escape,"comma":lambda:self.step(-1),"period":lambda:self.step(1)}
        for key,fn in shortcuts.items(): self.bind("<"+key+">",lambda e,f=fn:(f(),"break")[1])
        self.protocol("WM_DELETE_WINDOW",self.quit_app)
        self.home()
        self.after(30,self.tick)

    def persist(self):
        CONFIG.parent.mkdir(exist_ok=True)
        CONFIG.write_text(json.dumps(dict(settings=self.s,recent=self.recent),indent=2),encoding="utf8")

    def stop_audio(self):
        if self.audio:
            self.audio.terminate()
            self.audio.wait()
            self.audio=None

    def sync_audio(self):
        self.stop_audio()
        if self.playing and self.media and not(self.media.photo or self.media.camera) and self.s["audio"] and shutil.which("ffplay"):
            self.audio=subprocess.Popen(["ffplay","-autoexit","-nodisp","-loglevel","quiet","-ss",str(self.t),
                "-af",f"atempo={self.s['speed']}",str(self.media.path)],creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))

    def home(self):
        self.stop_audio()
        self.playing=False
        if self.media: self.media.close()
        self.media=None
        self.crop.close()
        self.frame=self.art=None
        self.stage.delete("all")
        self.controls.pack_forget()
        self.menu.place(relx=.5,rely=.5,anchor="center")
        self.info.config(text="Select a photograph, video, folder or webcam.")

    def open_file(self,ext=None):
        ext=ext or IMAGES|VIDEOS
        path=filedialog.askopenfilename(parent=self,filetypes=[("Supported media"," ".join("*"+e for e in sorted(ext))),("All files","*.*")])
        if path:self.load(path)

    def browser(self,items,title):
        win=tk.Toplevel(self,bg=BG)
        win.title(title)
        box=tk.Listbox(win,width=68,height=18,bg=PANEL,fg=INK,selectbackground="#37634f",bd=0,font=("Segoe UI",11))
        box.pack(fill="both",expand=True,padx=12,pady=12)
        for p in items:box.insert("end",str(p))
        def select(*_):
            if box.curselection(): self.load(items[box.curselection()[0]])
        box.bind("<Double-1>",select)
        box.bind("<Return>",select)
        button(win,"Open selected",select).pack(pady=6)
    def recents(self):self.browser(self.recent,"Recent files")
    def folder(self):
        path=filedialog.askdirectory(parent=self)
        if path:
            try: items=folder_items(path)
            except OSError as exc:return messagebox.showerror("Open folder",str(exc))
            if items:self.browser(items,"Folder browser")
            else:messagebox.showinfo("Folder browser","No supported media in this folder.")
    def load(self,path):
        candidate=None
        try:
            candidate=Media(path)
            first=candidate.frame(0)
        except Exception as exc:
            if candidate:candidate.close()
            messagebox.showerror("Open media",str(exc))
            return
        self.home()
        self.menu.place_forget()
        self.controls.pack(fill="x")
        self.media=candidate
        self.frame=first
        self.crop=Cropper(not candidate.photo)
        self.index=0
        self.t=0.
        self.playing=not candidate.photo
        self.playbtn.config(text="Pause" if self.playing else "Play")
        self.last=time.monotonic()
        self.slider.config(to=self.duration())
        self.dirty=True
        if path:
            path=str(path)
            self.recent=[path]+[p for p in self.recent if p!=path][:11]
            self.persist()
        self.sync_audio()

    def duration(self):
        if not self.media:return 0.
        return 6. if self.media.photo else self.media.count/self.media.fps
    def play(self):
        if not self.media:return
        if self.t>=self.duration() and not self.media.camera:self.seek(0)
        self.playing=not self.playing
        self.last=time.monotonic()
        self.playbtn.config(text="Pause" if self.playing else "Play")
        self.sync_audio()
    def slide(self,value):
        if not self.ignore_seek:self.seek(float(value))
    def seek(self,t):
        if not self.media or self.media.camera:return
        self.t=min(max(0,t),self.duration())
        self.last=time.monotonic()
        self.crop.close()
        self.dirty=True
        self.sync_audio()
    def step(self,sign):
        if not self.media:return
        if self.playing:self.play()
        self.seek(self.t+sign/self.media.fps)
    def toggle_loop(self):
        self.loop=not self.loop
        self.dirty=True
    def adjust(self,n):
        self.s["columns"]=min(450,max(30,self.s["columns"]+n))
        self.dirty=True
    def enhance_image(self):
        for key in ['theme', 'ramp', 'columns', 'font', 'spacing', 'brightness', 'contrast', 'gamma', 'sharpness', 'adaptive', 'equalize', 'denoise', 'dither', 'invert', 'background', 'aspect']:
            self.s[key] = DEFAULT[key]
        self.original = False
        self.dirty = True
        if self.settings_win and self.settings_win.winfo_exists():
            self.settings()
            self.settings()
        self.persist()

    def toggle_original(self):
        self.original=not self.original
        self.dirty=True
    def hide(self):
        self.hidden=not self.hidden
        if self.hidden:
            self.toolbar.pack_forget()
            self.footer.pack_forget()
        else:
            self.toolbar.pack(before=self.stage,fill="x")
            self.footer.pack(before=self.stage,side="bottom",fill="x")
        self.dirty=True
    def cinema(self):
        self.full=not self.full
        self.attributes("-fullscreen",self.full)
        if self.hidden!=self.full:self.hide()
        if self.full:self.original=False
    def escape(self):
        if self.full:self.cinema()
        else:
            if self.hidden:self.hide()
            self.home()

    def tick(self):
        start=time.monotonic()
        try:
            if self.media:
                if self.playing:
                    self.t+=(start-self.last)*self.s["speed"]
                    if not self.media.camera and self.t>=self.duration():
                        if self.loop:self.seek(self.t%self.duration())
                        else:
                            self.t=self.duration()
                            self.playing=False
                            self.playbtn.config(text="Play")
                            self.stop_audio()
                i=min(self.media.count-1,int(self.t*self.media.fps))
                changed=i!=self.index or self.media.camera and self.playing
                if changed:
                    self.frame=self.media.frame(i)
                    self.index=i
                if changed or self.dirty or self.playing and self.media.photo:
                    self.draw()
                self.ignore_seek=True
                self.slider.set(self.t)
                self.ignore_seek=False
                self.timestamp.config(text=clock(self.t)+("  LIVE" if self.media.camera else " / "+clock(self.duration())))
        except Exception as exc:
            self.home()
            messagebox.showerror("Preview",str(exc))
        self.last=start
        self.after(max(1,round(1000/self.s["fps"]-(time.monotonic()-start)*1000)),self.tick)

    def draw(self):
        start=time.monotonic()
        roi,found=self.crop.region(self.frame,self.s["mode"],self.s["padding"])
        self.art,self.lines=render(roi,self.s,self.t,self.media.photo)
        img=Image.fromarray(cv2.cvtColor(self.frame,cv2.COLOR_BGR2RGB)) if self.original else self.art
        size=max(2,self.stage.winfo_width()),max(2,self.stage.winfo_height())
        self.bitmap=ImageTk.PhotoImage(ImageOps.contain(img,size,Image.Resampling.BILINEAR))
        self.stage.delete("all")
        self.stage.create_image(size[0]//2,size[1]//2,image=self.bitmap)
        self.stage.config(bg=self.s["background"])
        title=Path(self.media.path).name if self.media.path else "Webcam"
        status=self.s["mode"] if found else "Landmarks unavailable · Settings → Manual crop"
        self.info.config(text=f"{title}   /   {status}   /   {len(self.lines[0])} × {len(self.lines)} characters   /   {(time.monotonic()-start)*1000:.0f} ms   /   Loop {'on' if self.loop else 'off'}")
        self.dirty=False

    def settings(self):
        if self.settings_win and self.settings_win.winfo_exists():
            self.settings_win.destroy()
            self.settings_win=None
            return
        win=self.settings_win=tk.Toplevel(self,bg=BG)
        win.title("Studio settings")
        win.geometry("400x640")
        canvas=tk.Canvas(win,bg=BG,highlightthickness=0)
        scroll=ttk.Scrollbar(win,command=canvas.yview)
        scroll.pack(side="right",fill="y")
        canvas.pack(fill="both",expand=True)
        canvas.configure(yscrollcommand=scroll.set)
        panel=tk.Frame(canvas,bg=BG,padx=14,pady=8)
        canvas.create_window(0,0,window=panel,anchor="nw")
        panel.bind("<Configure>",lambda e:canvas.configure(scrollregion=canvas.bbox("all")))
        win.bind("<MouseWheel>",lambda e:canvas.yview_scroll(-int(e.delta/120),"units"))
        def change(k,v):
            self.s[k]=v
            self.dirty=True
            if k in ("mode","padding"):self.crop.close()
            if k in ("speed","audio"):self.sync_audio()
        for key,choices in [("mode",["Entire image or video","Eyes only","Full face"]),("theme",list(THEMES)),("ramp",list(RAMPS))]:
            row=tk.Frame(panel,bg=BG)
            row.pack(fill="x",pady=3)
            label(row,key.title()).pack(side="left")
            var=tk.StringVar(value=self.s[key])
            cb=ttk.Combobox(row,values=choices,textvariable=var,state="readonly")
            cb.pack(side="right")
            cb.bind("<<ComboboxSelected>>",lambda e,k=key,v=var:change(k,v.get()))
        for key,lo,hi,res in [("columns",30,450,1),("font",8,32,1),("spacing",0,6,1),("brightness",-100,100,1),
                ("contrast",.3,2.5,.01),("gamma",.3,3,.01),("sharpness",0,2,.05),("padding",0,.8,.01),
                ("speed",.5,2,.05),("fps",5,60,1),("aspect",.5,2,.01)]:
            row=tk.Frame(panel,bg=BG)
            row.pack(fill="x")
            label(row,{"columns":"ASCII columns","aspect":"Character aspect","fps":"Preview FPS"}.get(key,key.title())).pack(side="left")
            bar=tk.Scale(row,from_=lo,to=hi,resolution=res,orient="horizontal",bg=BG,fg=INK,
                         troughcolor=PANEL,highlightthickness=0,length=180,bd=0)
            bar.set(self.s[key])
            bar.config(command=lambda v,k=key:change(k,type(DEFAULT[k])(float(v))))
            bar.pack(side="right")
        for key in ("adaptive","equalize","denoise","dither","invert","zoom","pan","fade","transitions","distortion","shimmer","audio"):
            var=tk.BooleanVar(value=self.s[key])
            tk.Checkbutton(panel,text={"audio":"Original audio (preview needs ffplay)"}.get(key,key.title()),variable=var,command=lambda k=key,v=var:change(k,v.get()),
                    bg=BG,fg=INK,selectcolor=PANEL,activebackground=BG,activeforeground=INK).pack(anchor="w")
        def color(k):
            val=colorchooser.askcolor(self.s[k],parent=win)[1]
            if val:
                change(k,val)
                if k=="foreground":change("theme","Custom")
        for k in ("foreground","background"):button(panel,k.title()+" color",lambda k=k:color(k)).pack(fill="x",pady=2)
        button(panel,"Manual crop…",self.manual_crop).pack(fill="x")
        button(panel,"Clear manual crop",self.clear_crop).pack(fill="x")
        def reset():
            self.s=DEFAULT.copy()
            self.clear_crop()
            self.sync_audio()
            self.settings()
            self.settings()
        button(panel,"Reset to defaults",reset).pack(fill="x",pady=6)

    def clear_crop(self):
        self.crop.manual=None
        self.crop.close()
        self.dirty=True
    def manual_crop(self):
        if self.frame is None:return
        win=tk.Toplevel(self,bg=BG)
        win.title("Drag a rectangle to select the crop")
        img=ImageOps.contain(Image.fromarray(cv2.cvtColor(self.frame,cv2.COLOR_BGR2RGB)),(min(1000,self.winfo_screenwidth()-100),min(680,self.winfo_screenheight()-100)))
        bmp=ImageTk.PhotoImage(img)
        cv=tk.Canvas(win,width=img.width,height=img.height,highlightthickness=0)
        cv.pack()
        cv.bitmap=bmp
        cv.create_image(0,0,image=bmp,anchor="nw")
        start=[0,0]
        def press(e):start[:]=[e.x,e.y]
        def drag(e):
            cv.delete("rect")
            cv.create_rectangle(*start,e.x,e.y,outline=ACCENT,width=2,tags="rect")
        def finish(e):
            x,r=sorted([start[0],max(0,min(img.width,e.x))])
            y,b=sorted([start[1],max(0,min(img.height,e.y))])
            if r-x>3 and b-y>3:
                self.crop.manual=(x/img.width,y/img.height,r/img.width,b/img.height)
                if self.s["mode"]=="Entire image or video":self.s["mode"]="Eyes only"
                self.dirty=True
                win.destroy()
        cv.bind("<Button-1>",press)
        cv.bind("<B1-Motion>",drag)
        cv.bind("<ButtonRelease-1>",finish)

    def save_frame(self):
        if self.art is None:return
        path=filedialog.asksaveasfilename(defaultextension=".png",filetypes=[("PNG artwork","*.png"),("ASCII text","*.txt")])
        if path:
            try:
                if Path(path).suffix.lower()==".txt":Path(path).write_text("\n".join(self.lines),encoding="utf8")
                else:self.art.save(path,"PNG")
            except OSError as exc:messagebox.showerror("Save frame",str(exc))
    def export_dialog(self):
        if not self.media:return
        if self.media.camera:return self.save_frame()
        if self.job:return
        win=tk.Toplevel(self,bg=BG,padx=18,pady=16)
        win.title("Export artwork")
        button(win,"Save current frame · PNG / TXT",self.save_frame).pack(fill="x")
        fields={}
        def field(name,values,default):
            label(win,name).pack(fill="x",pady=(8,0))
            item=ttk.Combobox(win,values=values,state="readonly" if values else "normal")
            item.set(default)
            item.pack(fill="x")
            fields[name]=item
        presets={"Original aspect ratio":None,"Landscape":(1920,1080),"Instagram Reel":(1080,1920),"Square":(1080,1080),"Custom":None}
        field("Format",["MP4","GIF"],"MP4")
        field("Canvas",list(presets),"Original aspect ratio")
        field("Custom width × height",[],"1280x720")
        field("Frames per second",[],str(self.s["fps"]))
        field("MP4 quality · CRF (lower is finer)",[],"18")
        if self.media.photo:field("Photo duration · seconds",[],"6")
        progress=ttk.Progressbar(win,maximum=100)
        progress.pack(fill="x",pady=8)
        status=label(win,"",9,MUTED)
        status.pack(fill="x")
        def begin():
            if self.job:return
            vals=[v.get() for v in fields.values()]
            try:
                size=presets[vals[1]]
                if vals[1]=="Custom":
                    size=tuple(map(int,vals[2].lower().replace("×","x").split("x")))
                    if len(size)!=2 or any(n<2 or n>8192 or n%2 for n in size):raise ValueError("Use two even dimensions from 2 to 8192.")
                fps,q=int(vals[3]),int(vals[4])
                dur=float(vals[5]) if self.media.photo else 0
                if not 1<=fps<=120 or not 0<=q<=51 or self.media.photo and not 0<dur<=3600:raise ValueError("Check FPS (1–120), CRF (0–51), and photo duration (up to one hour).")
            except ValueError as exc:return messagebox.showerror("Export settings",str(exc),parent=win)
            folder=filedialog.askdirectory(parent=win,title="Choose export destination")
            if not folder:return
            ext="."+vals[0].lower()
            dest=filedialog.asksaveasfilename(parent=win,initialdir=folder,initialfile=Path(self.media.path).stem+"-ascii"+ext,defaultextension=ext,filetypes=[(vals[0],"*"+ext)])
            if not dest:return
            if self.playing:self.play()
            cancel=self.job=threading.Event()
            events=queue.Queue()
            args=(self.media.path,dest,self.s.copy(),size,fps,q,dur,self.crop.manual,cancel)
            def worker():
                try:events.put(("end","Export complete" if export(*args,lambda p:events.put(("progress",p))) else "Export cancelled"))
                except Exception as exc:events.put(("end",str(exc)))
            def poll():
                while not events.empty():
                    kind,v=events.get()
                    if kind=="end":
                        self.job=None
                        status.config(text=v,wraplength=300)
                        win.protocol("WM_DELETE_WINDOW",win.destroy)
                        return
                    progress["value"]=v*100
                self.after(100,poll)
            win.protocol("WM_DELETE_WINDOW",cancel.set)
            threading.Thread(target=worker,daemon=True).start()
            poll()
        button(win,"Choose destination…",begin).pack(fill="x")
        button(win,"Cancel export",lambda:self.job and self.job.set()).pack(fill="x")
    def quit_app(self):
        if self.job:
            self.job.set()
            self.after(150,self.quit_app)
            return
        self.home()
        self.persist()
        self.destroy()

