
const el = id => document.getElementById(id);
const art = el("art");
const ctx = art.getContext("2d");
const video = el("video");
const sample = document.createElement("canvas");
const sampleCtx = sample.getContext("2d", {willReadFrequently:true});
const glyphSheet = document.createElement("canvas");
const glyphCtx = glyphSheet.getContext("2d", {willReadFrequently:true});
const font = "bold 12px monospace";
const cw = 8, ch = 12;
const ramps = {
  Detailed: " .'^,:;Il!i~+_-?][}{1)(|/tfjrxnuvczXYUJCLQ0OZmwqpdbkhao*#MW&8%B@$",
  Classic: " .:-=+*#%@", Blocks: " .:ioxO0#@"
};
const defaults = {theme:"Original colors", ramp:"Detailed", density:220, brightness:0,
  contrast:1.05, gamma:1.15, sharpness:.55, invert:false, motion:false, crop:"full"};
let source = null, sourceKind = "", href = "", camera = null, files = [], fileIndex = 0;
let original = false, crop = null, lines = [], lastFrame = 0, dirty = true;
let glyphs = [], builtRamp = "", palette = new Map(), recorder = null, recordCanvas = null;
const clamp = (v, min, max) => Math.min(max, Math.max(min,v));
const status = message => { el("status").textContent = message; };
function controls(available) {
  for (const id of ["original","png","txt","record"]) el(id).disabled = !available;
}
function reset() {
  for (const [key,value] of Object.entries(defaults)) {
    if (typeof value === "boolean") el(key).checked = value;
    else el(key).value = value;
  }
  original = false;
  crop = null;
  syncControls();
}
function syncControls() {
  for (const key of ["density","brightness","contrast","gamma","sharpness"]) el(key+"Val").value = el(key).value;
  el("original").textContent = original ? "Show ASCII" : "Original";
  el("cropGuide").hidden = el("crop").value !== "manual";
  el("stage").classList.toggle("selecting", original && el("crop").value === "manual");
  dirty = true;
}
for (const key of Object.keys(defaults)) el(key).addEventListener("input", () => {
  if (key==="crop" && el("crop").value==="manual") original=true;
  syncControls();
});
el("clearCrop").onclick=()=>{crop=null;el("crop").value="full";original=false;syncControls()};
el("reset").onclick=reset;
function releaseSource() {
  if (recorder && recorder.state !== "inactive") recorder.stop();
  video.pause();
  video.removeAttribute("src");
  video.srcObject = null;
  if(camera) camera.getTracks().forEach(t=>t.stop());
  camera=null;
  if(href) URL.revokeObjectURL(href);
  href="";
  source=null;
  sourceKind="";
  original=false;
  crop=null;
  el("crop").value="full";
  el("empty").hidden=false;
  art.hidden=true;
  el("playback").hidden=true;
  controls(false);
  syncControls();
}
function ready(item,kind,name) {
  source=item;sourceKind=kind;
  el("filename").textContent=name;
  el("empty").hidden=true;
  art.hidden=false;
  controls(true);
  el("playback").hidden=kind!=="video";
  el("next").hidden=files.length<2;
  dirty=true;
}
let loadId=0;
async function openFile(file) {
  if(!file) return;
  const id=++loadId;
  releaseSource();
  status("Opening "+file.name+"…");
  href=URL.createObjectURL(file);
  try {
    const isVideo=file.type.startsWith("video/") || /\.(mp4|mov|mkv|webm|avi|m4v)$/i.test(file.name);
    if(isVideo) {
      video.muted=false;video.loop=el("loop").checked;video.src=href;
      await new Promise((resolve,reject)=>{
        video.onloadeddata=resolve;
        video.onerror=()=>reject(new Error("This video format is unavailable in your browser. Try an MP4."));
      });
      if(id!==loadId)return;
      ready(video,"video",file.name);
      el("seek").max=Number.isFinite(video.duration)?video.duration:1;
      el("play").textContent="Play";
      status("Press Play to animate");
    } else {
      const img = new Image();
      img.src=href;
      await img.decode();
      if(id!==loadId)return;
      ready(img,"photo",file.name);
      status("Image loaded");
    }
  } catch(error) {
    if(id===loadId){releaseSource();status(error.message);}
  }
}
function selectFiles(list){
  files=Array.from(list);
  fileIndex=0;
  openFile(files[0]);
}
for (const id of ["open","choose"]) el(id).onclick=()=>el("file").click();
el("file").onchange=e=>{selectFiles(e.target.files);e.target.value=""};
el("next").onclick=()=>{fileIndex=(fileIndex+1)%files.length;openFile(files[fileIndex])};
el("stage").ondragover=e=>{e.preventDefault();el("stage").classList.add("drag")};
el("stage").ondragleave=()=>el("stage").classList.remove("drag");
el("stage").ondrop=e=>{e.preventDefault();el("stage").classList.remove("drag");selectFiles(e.dataTransfer.files)};
el("camera").onclick=async()=>{
  const id=++loadId;
  releaseSource();
  files=[];
  try{
    if(!navigator.mediaDevices?.getUserMedia)throw new Error("Camera needs a secure HTTPS connection.");
    const stream=await navigator.mediaDevices.getUserMedia({video:{facingMode:"user"},audio:false});
    if(id!==loadId){stream.getTracks().forEach(t=>t.stop());return;}
    camera=stream;video.muted=true;video.srcObject=stream;
    await video.play();
    ready(video,"camera","Live camera");
    el("camera").textContent="Restart camera";
  }catch(error){if(id===loadId){releaseSource();status(error.message)}}
};
el("original").onclick=()=>{original=!original;syncControls()};
el("fullscreen").onclick=async()=>{
  const stage=el("stage");
  try{
    if(document.fullscreenElement)await document.exitFullscreen();
    else if(stage.requestFullscreen)await stage.requestFullscreen();
    else{stage.classList.toggle("mobile-full");el("fullscreen").textContent=stage.classList.contains("mobile-full")?"Exit fullscreen":"Fullscreen"}
  }catch{status("Fullscreen is unavailable on this browser.")}
};
el("stage").addEventListener("click",()=>{if(el("stage").classList.contains("mobile-full")){el("stage").classList.remove("mobile-full");el("fullscreen").textContent="Fullscreen"}});
el("play").onclick=async()=>{if(sourceKind!=="video")return;try{if(video.paused)await video.play();else video.pause();}catch(e){status(e.message)}};
video.onplay=()=>{el("play").textContent="Pause"};
video.onpause=()=>{el("play").textContent="Play"};
el("restart").onclick=()=>{video.currentTime=0;dirty=true};
el("loop").onchange=()=>{video.loop=el("loop").checked};
el("seek").oninput=()=>{video.currentTime=Number(el("seek").value);dirty=true};
video.onseeked=()=>{dirty=true};
function timeLabel(t){const secs=Math.floor(t||0);return Math.floor(secs/60)+":"+String(secs%60).padStart(2,"0")}

function buildGlyphs() {
  const ramp=el("ramp").value;
  if(builtRamp===ramp)return;
  builtRamp=ramp;
  palette.clear();
  glyphSheet.width=cw;glyphSheet.height=ch;
  glyphCtx.font=font;glyphCtx.textBaseline="middle";glyphCtx.fillStyle="white";
  glyphs=Array.from(ramps[ramp],char=>{
    glyphCtx.clearRect(0,0,cw,ch);
    glyphCtx.fillText(char,0,ch/2);
    const data=glyphCtx.getImageData(0,0,cw,ch).data;
    let coverage=0;
    for(let i=3;i<data.length;i+=4)coverage+=data[i];
    return {char,coverage};
  }).sort((a,b)=>a.coverage-b.coverage);
}
function glyphIndex(tone) {
  const target=tone*glyphs[glyphs.length-1].coverage;
  let low=0,high=glyphs.length-1;
  while(low<high){
    const mid=(low+high)>>1;
    if(target>(glyphs[mid].coverage+glyphs[mid+1].coverage)/2)low=mid+1;
    else high=mid;
  }
  return low;
}
function hsv(h,s,v) {
  const channel=n=>{const k=(n+h/60)%6;return v-v*s*Math.max(0,Math.min(k,4-k,1))};
  return [channel(5),channel(3),channel(1)];
}
function inkColor(r,g,b,tone,phase,theme) {
  let rgb;
  const fixed={"Monochrome":[255,255,255],"Matrix green":[100,255,142],
    "Amber terminal":[255,190,99],"Cyan cyberpunk":[110,250,255]};
  if(theme==="Original colors"){
    const peak=Math.max(1,r,g,b);
    rgb=[r,g,b].map(value=>255*(.12+.88*value/peak));
  }else if(theme==="Rainbow"){
    rgb=hsv(phase*359,.75,255);
  }else if(theme==="Neon sunset"){
    const colors=[[65,220,255],[150,90,255],[255,75,180],[255,184,70]];
    const p=phase*3, i=Math.min(2,Math.floor(p));
    rgb=colors[i].map((value,c)=>value+(colors[i+1][c]-value)*(p-i));
  }else rgb=fixed[theme]||fixed.Monochrome;
  const blend=theme==="Rainbow"||theme==="Neon sunset"?.20+.50*tone*tone:0;
  return rgb.map(value=>Math.min(255,Math.round((value+(255-value)*blend)/32)*32));
}
function getAtlas(rgb) {
  const key=rgb.join(",");
  if(palette.has(key))return palette.get(key);
  const atlas=document.createElement("canvas");
  atlas.width=cw*glyphs.length;atlas.height=ch;
  const g=atlas.getContext("2d");
  g.font=font;g.textBaseline="middle";g.fillStyle="rgb("+key+")";
  glyphs.forEach((glyph,i)=>g.fillText(glyph.char,i*cw,ch/2));
  palette.set(key,atlas);
  return atlas;
}
function sourceRegion(){
  const w=source.videoWidth||source.naturalWidth,h=source.videoHeight||source.naturalHeight;
  if(!w||!h)return null;
  const rect=el("crop").value==="manual"&&crop?crop:[0,0,1,1];
  return {w,h,x:rect[0]*w,y:rect[1]*h,rw:rect[2]*w,rh:rect[3]*h};
}
function render(now,forceAscii=false) {
  const region=sourceRegion();
  if(!region)return;
  const {w,h,x,y,rw,rh}=region;
  if(original&&!forceAscii){
    const scale=Math.min(1,1800/Math.max(w,h));
    art.width=Math.max(1,Math.round(w*scale));art.height=Math.max(1,Math.round(h*scale));
    ctx.drawImage(source,0,0,art.width,art.height);
    return;
  }
  buildGlyphs();
  const density=Number(el("density").value);
  const columns=Math.max(8,Math.min(density,Math.floor(2048/cw),Math.floor(2048*rw/rh/cw)));
  const rows=Math.max(1,Math.round(columns*rh/rw*cw/ch));
  sample.width=columns;sample.height=rows;
  if(sourceKind==="photo"&&el("motion").checked){
    const scale=.94+.03*Math.sin(now/1200);
    const sw=columns*scale,sh=rows*scale;
    sampleCtx.fillStyle="#000";sampleCtx.fillRect(0,0,columns,rows);
    sampleCtx.drawImage(source,x,y,rw,rh,(columns-sw)/2,(rows-sh)/2,sw,sh);
  }else sampleCtx.drawImage(source,x,y,rw,rh,0,0,columns,rows);
  const data=sampleCtx.getImageData(0,0,columns,rows).data;
  const light=new Float32Array(columns*rows);
  for(let i=0;i<light.length;i++)light[i]=(data[i*4]*.2126+data[i*4+1]*.7152+data[i*4+2]*.0722)/255;
  if(art.width!==columns*cw||art.height!==rows*ch){art.width=columns*cw;art.height=rows*ch}
  ctx.fillStyle="#000";ctx.fillRect(0,0,art.width,art.height);
  const brightness=Number(el("brightness").value)/100, contrast=Number(el("contrast").value);
  const gamma=1/Number(el("gamma").value), sharpness=Number(el("sharpness").value), invert=el("invert").checked;
  const theme=el("theme").value;
  lines=[];
  for(let row=0;row<rows;row++){
    let line="";
    for(let col=0;col<columns;col++){
      const i=row*columns+col;
      const average=(light[row*columns+Math.max(0,col-1)]+light[row*columns+Math.min(columns-1,col+1)]+light[Math.max(0,row-1)*columns+col]+light[Math.min(rows-1,row+1)*columns+col])/4;
      const value=light[i]+sharpness*(light[i]-average);
      let tone=Math.pow(clamp((value-.5)*contrast+.5+brightness,0,1),gamma);
      if(invert)tone=1-tone;
      const index=glyphIndex(tone);
      const glyph=glyphs[index];
      line+=glyph.char;
      if(glyph.coverage===0)continue;
      const phase=.65*col/Math.max(1,columns-1)+.35*row/Math.max(1,rows-1);
      const rgb=inkColor(data[i*4],data[i*4+1],data[i*4+2],tone,phase,theme);
      const atlas=getAtlas(rgb);
      ctx.drawImage(atlas,index*cw,0,cw,ch,col*cw,row*ch,cw,ch);
    }
    lines.push(line);
  }
  if(recordCanvas)fit(recordCanvas,art);
  if(!recorder)status(columns+" × "+rows+" characters · "+theme);
}
function loop(now) {
  requestAnimationFrame(loop);
  if(!source)return;
  const playing=sourceKind==="camera"||(sourceKind==="video"&&!video.paused)||(sourceKind==="photo"&&el("motion").checked);
  if(dirty||(playing&&now-lastFrame>=55)){
    try{
      render(now,Boolean(recordCanvas));
      dirty=false;lastFrame=now;
      if(sourceKind==="video"){
        el("seek").value=video.currentTime;
        el("timestamp").textContent=timeLabel(video.currentTime)+" / "+timeLabel(video.duration);
      }
    }catch(error){dirty=false;status(error.message)}
  }
}
requestAnimationFrame(loop);
let cropStart=null,cropBox=null;
function point(e){
  const bound=art.getBoundingClientRect();
  return [clamp((e.clientX-bound.left)/bound.width,0,1),clamp((e.clientY-bound.top)/bound.height,0,1)];
}
art.onpointerdown=e=>{
  if(!original||el("crop").value!=="manual")return;
  cropStart=point(e);
  art.setPointerCapture(e.pointerId);
  cropBox=document.createElement("div");cropBox.className="crop-box";
  el("stage").append(cropBox);
};
art.onpointermove=e=>{
  if(!cropStart)return;
  const p=point(e),bound=art.getBoundingClientRect(),stage=el("stage").getBoundingClientRect();
  Object.assign(cropBox.style,{left:(bound.left-stage.left+Math.min(p[0],cropStart[0])*bound.width)+"px",
    top:(bound.top-stage.top+Math.min(p[1],cropStart[1])*bound.height)+"px",
    width:Math.abs(p[0]-cropStart[0])*bound.width+"px",height:Math.abs(p[1]-cropStart[1])*bound.height+"px"});
};
art.onpointerup=e=>{
  if(!cropStart)return;
  const p=point(e),w=Math.abs(p[0]-cropStart[0]),h=Math.abs(p[1]-cropStart[1]);
  if(w>.02&&h>.02){crop=[Math.min(p[0],cropStart[0]),Math.min(p[1],cropStart[1]),w,h];original=false;syncControls()}
  cropStart=null;cropBox.remove();cropBox=null;
};
art.onpointercancel=()=>{if(cropBox)cropBox.remove();cropBox=null;cropStart=null};

function makeExportCanvas() {
  const canvas=document.createElement("canvas");
  const presets={landscape:[1920,1080],reel:[1080,1920],square:[1080,1080]};
  const dims=presets[el("size").value]||[Math.max(2,art.width),Math.max(2,art.height)];
  [canvas.width,canvas.height]=dims;
  return canvas;
}
function fit(canvas,sourceCanvas){
  const output=canvas.getContext("2d");
  const scale=Math.min(canvas.width/sourceCanvas.width,canvas.height/sourceCanvas.height);
  const w=sourceCanvas.width*scale,h=sourceCanvas.height*scale;
  output.fillStyle="#000";output.fillRect(0,0,canvas.width,canvas.height);
  output.drawImage(sourceCanvas,(canvas.width-w)/2,(canvas.height-h)/2,w,h);
}
function download(blob,ext){
  const url=URL.createObjectURL(blob);
  const a=document.createElement("a");a.href=url;a.download="ascii-eyes."+ext;
  document.body.append(a);a.click();a.remove();
  setTimeout(()=>URL.revokeObjectURL(url),30000);
}
function prepareExport(){
  if(!source)return false;
  original=false;syncControls();render(performance.now(),true);return true;
}
el("png").onclick=()=>{
  if(!prepareExport())return;
  const canvas=makeExportCanvas();fit(canvas,art);
  canvas.toBlob(blob=>{if(blob)download(blob,"png")},"image/png");
};
el("txt").onclick=()=>{if(prepareExport())download(new Blob([lines.join("\n")],{type:"text/plain"}),"txt")};
el("record").onclick=async()=>{
  if(recorder&&recorder.state!=="inactive"){recorder.stop();return;}
  if(!prepareExport())return;
  if(!window.MediaRecorder||!art.captureStream){status("Video recording is unavailable in this browser.");return}
  try{
    recordCanvas=makeExportCanvas();fit(recordCanvas,art);
    const stream=recordCanvas.captureStream(24);
    const formats=["video/mp4","video/webm;codecs=vp9","video/webm"];
    const mime=formats.find(type=>MediaRecorder.isTypeSupported(type));
    recorder=new MediaRecorder(stream,mime?{mimeType:mime}:undefined);
    const chunks=[];
    recorder.ondataavailable=e=>{if(e.data.size)chunks.push(e.data)};
    recorder.onstop=()=>{
      const type=recorder.mimeType||chunks[0]?.type||"video/webm";
      const ext=type.includes("mp4")?"mp4":"webm";
      download(new Blob(chunks,{type}),ext);
      stream.getTracks().forEach(t=>t.stop());recorder=null;recordCanvas=null;
      el("record").textContent="Record animation";status("Recording saved");
    };
    recorder.start(250);el("record").textContent="■ Stop & save";status("Recording artwork…");
    if(sourceKind==="video"&&video.paused)await video.play();
    if(sourceKind==="photo"){el("motion").checked=true;dirty=true}
  }catch(error){recordCanvas=null;status(error.message)}
};
document.addEventListener("keydown",e=>{
  if(["INPUT","SELECT","BUTTON"].includes(e.target.tagName))return;
  if(e.key.toLowerCase()==="o")el("file").click();
  if(e.key.toLowerCase()==="s"&&source)el("png").click();
  if(e.key.toLowerCase()==="f")el("fullscreen").click();
  if(e.code==="Space"&&sourceKind==="video"){e.preventDefault();el("play").click()}
});
reset();

