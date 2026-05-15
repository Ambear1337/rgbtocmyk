#!/usr/bin/env python3
"""RGB to CMYK Converter — точная цветопередача через ICC-профили"""

import io
import os
import sys
import json
import base64
import tempfile
import webbrowser
import threading
import mimetypes
from pathlib import Path
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

from PIL import Image, ImageCms

TEMP_FILES = []


def resource_path(relative_path):
    try:
        base = sys._MEIPASS
    except Exception:
        base = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base, relative_path)


def get_profiles():
    cmyk_path = resource_path("ISOcoated_v2_300_eci.icc")
    if not os.path.exists(cmyk_path):
        cmyk_path = resource_path("icc_profiles/ISOcoated_v2_300_eci.icc")
    srgb = ImageCms.createProfile("sRGB")
    cmyk = ImageCms.getOpenProfile(cmyk_path)
    return srgb, cmyk


def convert_rgb_to_cmyk(input_path, output_path, preview_path=None):
    srgb, cmyk = get_profiles()
    img = Image.open(input_path).convert("RGB")
    intent = 1  # Relative Colorimetric
    flags = 0x1000  # Black Point Compensation
    cmyk_img = ImageCms.profileToProfile(img, srgb, cmyk, renderingIntent=intent, outputMode="CMYK", flags=flags)
    cmyk_img.save(output_path, format="TIFF", compression="none")
    if preview_path:
        preview = ImageCms.profileToProfile(cmyk_img, cmyk, srgb, renderingIntent=intent, outputMode="RGB", flags=flags)
        preview.save(preview_path, format="PNG")
    return img.size


# ─── HTTP Server ───────────────────────────────────────────────────────

class ConverterHandler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path in ("/", "/index.html"):
            self._send_html(INDEX_HTML)
        elif parsed.path == "/result":
            qs = parse_qs(parsed.query)
            fname = qs.get("file", [None])[0]
            if fname and os.path.exists(fname):
                self.send_file(fname, "image/tiff", as_attachment=True)
            else:
                self.send_error(404)
        elif parsed.path == "/preview":
            qs = parse_qs(parsed.query)
            fname = qs.get("file", [None])[0]
            if fname and os.path.exists(fname):
                self.send_file(fname, "image/png")
            else:
                self.send_error(404)
        else:
            self.send_error(404)

    def do_POST(self):
        if self.path == "/convert":
            content_len = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(content_len)
            boundary = self.headers.get("Content-Type", "").split("boundary=")[-1]
            data = self._parse_multipart(body, boundary)
            img_data = data.get("image", b"")
            if not img_data:
                self._send_json({"error": "No file uploaded"})
                return
            try:
                tmpdir = tempfile.mkdtemp(prefix="rgb2cmyk_")
                in_path = os.path.join(tmpdir, "input.png")
                out_path = os.path.join(tmpdir, "output.tiff")
                preview_path = os.path.join(tmpdir, "preview.png")
                with open(in_path, "wb") as f:
                    f.write(img_data)
                orig_size = convert_rgb_to_cmyk(in_path, out_path, preview_path)
                result_url = f"/result?file={out_path}"
                prev_url = f"/preview?file={preview_path}"
                global TEMP_FILES
                TEMP_FILES.extend([in_path, out_path, preview_path])
                self._send_json({"success": True, "url": result_url, "preview": prev_url, "size": orig_size})
            except Exception as e:
                self._send_json({"error": str(e)})
        else:
            self.send_error(404)

    def _parse_multipart(self, body, boundary):
        boundary = boundary.strip().encode()
        parts = body.split(b"--" + boundary)
        result = {}
        for part in parts:
            if b"Content-Disposition" not in part:
                continue
            header_section, _, content = part.partition(b"\r\n\r\n")
            content = content.rstrip(b"\r\n--")
            if b'name="image"' in header_section and content:
                result["image"] = content
        return result

    def _send_html(self, html):
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(html.encode("utf-8"))

    def _send_json(self, obj):
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(obj).encode("utf-8"))

    def send_file(self, path, mime, as_attachment=False):
        self.send_response(200)
        self.send_header("Content-Type", mime)
        if as_attachment:
            self.send_header("Content-Disposition", 'attachment; filename="converted_cmyk.tiff"')
        self.send_header("Content-Length", str(os.path.getsize(path)))
        self.end_headers()
        with open(path, "rb") as f:
            self.wfile.write(f.read())

    def do_HEAD(self):
        self.send_response(200)
        self.end_headers()


def find_free_port():
    import socket
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def start_server():
    port = find_free_port()
    server = HTTPServer(("127.0.0.1", port), ConverterHandler)
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    return port


# ─── Web UI ────────────────────────────────────────────────────────────

INDEX_HTML = r"""<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>RGB → CMYK Converter</title>
<style>
* { box-sizing:border-box; margin:0; padding:0 }
body {
  font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;
  background:#f0f2f5; display:flex; justify-content:center; align-items:flex-start;
  min-height:100vh; padding:20px;
}
.card {
  background:#fff; border-radius:16px; box-shadow:0 4px 24px rgba(0,0,0,.1);
  padding:40px 40px 48px; max-width:960px; width:100%; text-align:center;
}
h1 { font-size:24px; margin-bottom:8px; color:#1a1a2e }
.subtitle { color:#666; margin-bottom:28px; font-size:14px }
.drop-zone {
  border:2px dashed #c4c4c4; border-radius:12px; padding:40px 20px;
  cursor:pointer; transition:all .25s; background:#fafafa;
  position:relative;
}
.drop-zone:hover, .drop-zone.dragover {
  border-color:#4a6cf7; background:#f0f4ff;
}
.drop-zone.has-image { border-color:#22c55e; background:#f0fdf4; padding:20px }
.drop-zone-icon { font-size:40px; margin-bottom:12px; color:#999 }
.drop-zone-text { color:#555; font-size:15px }
.drop-text-action { color:#4a6cf7; font-weight:600; cursor:pointer }
.drop-zone-hint { color:#999; font-size:12px; margin-top:8px }
.drop-zone input[type=file] { display:none }
.preview-wrap { display:none; margin-top:16px }
.preview-wrap.show { display:block }
.preview-wrap img {
  max-width:100%; max-height:320px; border-radius:8px;
  box-shadow:0 2px 8px rgba(0,0,0,.1);
}
.file-info { margin-top:10px; font-size:13px; color:#666; word-break:break-all }
.btn-convert {
  display:none; margin-top:24px; width:100%; padding:16px;
  background:linear-gradient(135deg,#4a6cf7,#6c3bf1); color:#fff;
  border:none; border-radius:10px; font-size:17px; font-weight:600;
  cursor:pointer; transition:transform .15s,box-shadow .15s;
}
.btn-convert:hover { transform:translateY(-1px); box-shadow:0 4px 16px rgba(74,108,247,.4) }
.btn-convert:active { transform:translateY(0) }
.btn-convert.loading { pointer-events:none; opacity:.7 }
.btn-convert.show { display:block }
.progress { display:none; margin-top:16px; align-items:center; gap:12px }
.progress.show { display:flex }
.progress-bar { flex:1; height:6px; background:#e5e7eb; border-radius:3px; overflow:hidden }
.progress-bar-fill { height:100%; width:0; background:linear-gradient(90deg,#4a6cf7,#6c3bf1); border-radius:3px; transition:width .3s }
.progress-text { font-size:13px; color:#666; white-space:nowrap }
.result { display:none }
.result.show { display:block }
.error { display:none; margin-top:16px; padding:14px; background:#fef2f2; border-radius:10px; border:1px solid #fecaca; color:#991b1b; font-size:14px }
.error.show { display:block }
.info-row { display:flex; justify-content:center; gap:24px; margin-top:10px; font-size:13px; color:#999 }
.info-row span { display:flex; align-items:center; gap:4px }
.lang-bar { display:flex; justify-content:flex-end; gap:4px; margin-bottom:16px }
.lang-btn {
  padding:4px 12px; border:1px solid #d0d5e0; border-radius:6px;
  background:transparent; color:#888; cursor:pointer; font-size:12px; font-weight:600;
  transition:all .15s;
}
.lang-btn:hover { border-color:#4a6cf7; color:#4a6cf7 }
.lang-btn.active { background:#4a6cf7; border-color:#4a6cf7; color:#fff }

/* Before/after slider */
.compare-wrap { display:none; margin-top:20px; position:relative }
.compare-wrap.show { display:block }
.compare-header {
  display:flex; align-items:center; justify-content:center; gap:10px; margin-bottom:10px;
}
.compare-label { font-size:14px; font-weight:600; color:#333 }
.btn-expand {
  display:inline-flex; align-items:center; justify-content:center;
  width:30px; height:30px; border:none; border-radius:6px; background:transparent;
  color:#888; cursor:pointer; font-size:16px; line-height:1; transition:all .15s;
  flex-shrink:0;
}
.btn-expand:hover { background:#e8ecf8; color:#4a6cf7 }
.compare-container {
  position:relative; width:100%; overflow:hidden; border-radius:10px;
  box-shadow:0 2px 16px rgba(0,0,0,.18); user-select:none; cursor:ew-resize;
  background:#eee; transition:border-radius .2s;
}

/* Expanded overlay */
.compare-expanded {
  position:fixed; inset:20px; z-index:1000;
  display:flex; flex-direction:column; align-items:stretch;
  margin-top:0; border-radius:14px;
  box-shadow:0 8px 48px rgba(0,0,0,.35);
  animation:fadeIn .2s ease;
}
.compare-expanded .compare-header { padding-top:4px; justify-content:space-between }
.compare-expanded .compare-label { font-size:15px }
.compare-expanded .btn-expand {
  width:32px; height:32px; background:#fff; color:#555; font-size:18px;
  box-shadow:0 1px 6px rgba(0,0,0,.2); border-radius:50%;
}
.compare-expanded .btn-expand:hover { background:#fef2f2; color:#dc2626 }
.compare-expanded .compare-container {
  flex:1; border-radius:8px; overflow:hidden; display:flex;
}
.compare-expanded .compare-container img {
  object-fit:contain; align-self:flex-start;
}
.compare-expanded-backdrop {
  position:fixed; inset:0; background:rgba(0,0,0,.45); z-index:999;
  animation:fadeIn .2s ease;
}
@keyframes fadeIn { from{opacity:0} to{opacity:1} }

.compare-container img {
  display:block; width:100%; height:auto; pointer-events:none;
}
.compare-before {
  position:absolute; top:0; left:0; height:100%;
  overflow:hidden; z-index:2;
}
.compare-before img {
  display:block; height:auto; max-width:none;
  position:absolute; top:0; left:0;
  /* width: set dynamically by JS to match container */
}
.compare-handle {
  position:absolute; top:0; bottom:0; left:50%; width:3px;
  background:#fff; z-index:3; pointer-events:none;
  box-shadow:0 0 8px rgba(0,0,0,.4);
}
.compare-handle::before {
  content:''; position:absolute; top:50%; left:50%; transform:translate(-50%,-50%);
  width:36px; height:36px; border-radius:50%; background:#fff;
  box-shadow:0 2px 8px rgba(0,0,0,.3);
}
.compare-handle::after {
  content:'\21C4'; position:absolute; top:50%; left:50%;
  transform:translate(-50%,-50%); font-size:18px; color:#333;
  line-height:1;
}
.compare-labels {
  position:absolute; top:12px; left:0; right:0; z-index:4;
  display:flex; justify-content:space-between; padding:0 16px;
  pointer-events:none; font-size:13px; font-weight:600;
  text-transform:uppercase; letter-spacing:.5px;
}
.compare-labels span {
  background:rgba(0,0,0,.55); color:#fff; padding:4px 14px;
  border-radius:6px; backdrop-filter:blur(4px);
}

/* Download section */
.download-section {
  display:none; margin-top:20px; padding:24px; background:#f0fdf4;
  border-radius:12px; border:1px solid #bbf7d0;
}
.download-section.show { display:block }
.download-section .icon { font-size:28px; margin-bottom:8px }
.download-section .text { font-size:15px; color:#166534; margin-bottom:12px; font-weight:500 }
.btn-download {
  display:inline-block; padding:10px 28px;
  background:#22c55e; color:#fff; border:none; border-radius:8px;
  font-size:15px; font-weight:600; cursor:pointer; text-decoration:none;
  transition:background .2s;
}
.btn-download:hover { background:#16a34a }
</style>
</head>
<body>
<div class="card">
  <div class="lang-bar">
    <button class="lang-btn active" data-lang="ru">RU</button>
    <button class="lang-btn" data-lang="en">EN</button>
  </div>
  <h1>RGB → CMYK Converter</h1>
  <p class="subtitle" data-i18n="subtitle">Сохраняет качество, цветопередачу и размер изображения</p>

  <div class="drop-zone" id="dropZone">
    <div class="drop-zone-icon" id="dropIcon">🖼</div>
    <div class="drop-zone-text" id="dropText">
      <span data-i18n="dropText">Перетащите изображение или </span>
      <span class="drop-text-action" data-i18n="chooseFile">выберите файл</span>
    </div>
    <div class="drop-zone-hint" data-i18n="dropHint">Поддерживаются: PNG, JPG, BMP, TIFF</div>
    <input type="file" id="fileInput" accept="image/png,image/jpeg,image/bmp,image/tiff">
    <div class="preview-wrap" id="previewWrap">
      <img id="preview" alt="preview">
      <div class="file-info" id="fileInfo"></div>
    </div>
  </div>

  <button class="btn-convert" id="btnConvert" data-i18n="btnConvert">🔄 Конвертировать в CMYK</button>

  <div class="progress" id="progress">
    <div class="progress-bar"><div class="progress-bar-fill" id="progressFill"></div></div>
    <div class="progress-text" id="progressText" data-i18n="progressConverting">Конвертация...</div>
  </div>

  <div class="result" id="result">
    <div class="compare-wrap" id="compareWrap">
      <div class="compare-header">
        <div class="compare-label" data-i18n="compareLabel">Сравнение: RGB (оригинал) vs CMYK (после конвертации)</div>
        <button class="btn-expand" id="btnExpand" data-i18n-title="expand">⛶</button>
      </div>
      <div class="compare-container" id="compareContainer">
        <img id="compareAfter" alt="CMYK preview">
        <div class="compare-before" id="compareBefore">
          <img id="compareBeforeImg" alt="RGB original">
        </div>
        <div class="compare-labels">
          <span>RGB</span>
          <span>CMYK</span>
        </div>
        <div class="compare-handle" id="compareHandle"></div>
      </div>
      <div class="info-row" style="margin-top:12px">
        <span id="resultSize">📐 —</span>
        <span id="resultFormat" data-i18n="tiffUncompressed">💾 TIFF (без сжатия)</span>
        <span id="resultProfile">🎯 ISO Coated v2 300%</span>
      </div>
    </div>

    <div class="download-section" id="downloadSection">
      <div class="icon">✅</div>
      <div class="text" data-i18n="downloadText">Готово! CMYK-файл сохранён без потери качества</div>
      <a class="btn-download" id="downloadLink" download="converted_cmyk.tiff" data-i18n="downloadBtn">📥 Скачать CMYK (TIFF)</a>
    </div>
  </div>

  <div class="error" id="error"></div>
</div>

<script>
// I18n
var LANG={
  ru:{
    subtitle:"Сохраняет качество, цветопередачу и размер изображения",
    dropText:"Перетащите изображение или ",
    chooseFile:"выберите файл",
    dropHint:"Поддерживаются: PNG, JPG, BMP, TIFF",
    btnConvert:"🔄 Конвертировать в CMYK",
    progressConverting:"Конвертация...",
    progressDone:"Готово!",
    compareLabel:"Сравнение: RGB (оригинал) vs CMYK (после конвертации)",
    downloadText:"Готово! CMYK-файл сохранён без потери качества",
    downloadBtn:"📥 Скачать CMYK (TIFF)",
    tiffUncompressed:"💾 TIFF (без сжатия)",
    errorFormat:"Неверный формат. Используйте PNG, JPG, BMP или TIFF.",
    errorConn:"Ошибка соединения: ",
    expand:"Развернуть",
    collapse:"Свернуть",
    size:"📐 ",
    px:" px"
  },
  en:{
    subtitle:"Preserves quality, color accuracy and image size",
    dropText:"Drop an image or ",
    chooseFile:"choose file",
    dropHint:"Supported: PNG, JPG, BMP, TIFF",
    btnConvert:"🔄 Convert to CMYK",
    progressConverting:"Converting...",
    progressDone:"Done!",
    compareLabel:"Comparison: RGB (original) vs CMYK (converted)",
    downloadText:"Done! CMYK file saved with lossless quality",
    downloadBtn:"📥 Download CMYK (TIFF)",
    tiffUncompressed:"💾 TIFF (uncompressed)",
    errorFormat:"Invalid format. Use PNG, JPG, BMP or TIFF.",
    errorConn:"Connection error: ",
    expand:"Expand",
    collapse:"Collapse",
    size:"📐 ",
    px:" px"
  }
};
var currentLang='ru';

function applyLang(lang){
  currentLang=lang;
  var t=LANG[lang];
  document.querySelectorAll('[data-i18n]').forEach(function(el){
    var key=el.getAttribute('data-i18n');
    if(t[key])el.textContent=t[key];
  });
  document.querySelectorAll('[data-i18n-title]').forEach(function(el){
    var key=el.getAttribute('data-i18n-title');
    if(t[key])el.title=t[key];
  });
  document.querySelectorAll('.lang-btn').forEach(function(btn){
    btn.classList.toggle('active',btn.getAttribute('data-lang')===lang);
  });
  document.documentElement.lang=lang;
  var sz=resultSize.getAttribute('data-size');
  if(sz)resultSize.textContent=t.size+sz+t.px;
  var fmt=resultFormat;
  if(fmt)fmt.textContent=t.tiffUncompressed;
  localStorage.setItem('rgb2cmyk_lang',lang);
}

document.querySelectorAll('.lang-btn').forEach(function(btn){
  btn.addEventListener('click',function(){applyLang(this.getAttribute('data-lang'));});
});
var savedLang=localStorage.getItem('rgb2cmyk_lang');
if(savedLang)applyLang(savedLang);

const dropZone=document.getElementById('dropZone');
const fileInput=document.getElementById('fileInput');
const previewWrap=document.getElementById('previewWrap');
const preview=document.getElementById('preview');
const fileInfo=document.getElementById('fileInfo');
const dropIcon=document.getElementById('dropIcon');
const dropText=document.getElementById('dropText');
const btnConvert=document.getElementById('btnConvert');
const progress=document.getElementById('progress');
const progressFill=document.getElementById('progressFill');
const progressText=document.getElementById('progressText');
const result=document.getElementById('result');
const compareWrap=document.getElementById('compareWrap');
const compareContainer=document.getElementById('compareContainer');
const compareBefore=document.getElementById('compareBefore');
const compareBeforeImg=document.getElementById('compareBeforeImg');
const compareAfter=document.getElementById('compareAfter');
const compareHandle=document.getElementById('compareHandle');
const downloadSection=document.getElementById('downloadSection');
const downloadLink=document.getElementById('downloadLink');
const error=document.getElementById('error');
const resultSize=document.getElementById('resultSize');
const btnExpand=document.getElementById('btnExpand');

let currentFile=null;
let originalDataUrl=null;
let isDragging=false;
let sliderInited=false;
let expanded=false;

['dragenter','dragover'].forEach(e=>{dropZone.addEventListener(e,ev=>{ev.preventDefault();dropZone.classList.add('dragover')})});
['dragleave','drop'].forEach(e=>{dropZone.addEventListener(e,ev=>{ev.preventDefault();dropZone.classList.remove('dragover')})});
dropZone.addEventListener('drop',ev=>{const f=ev.dataTransfer.files[0];if(f)handleFile(f)});
dropZone.addEventListener('click',()=>fileInput.click());
fileInput.addEventListener('change',()=>{if(fileInput.files[0])handleFile(fileInput.files[0])});

function handleFile(f){
  if(!f.type.match(/image\/(png|jpeg|bmp|tiff?)/i)&&!f.name.match(/\.(png|jpe?g|bmp|tiff?)$/i)){
    showError(LANG[currentLang].errorFormat);return;
  }
  currentFile=f;error.classList.remove('show');result.classList.remove('show');
  const reader=new FileReader();
  reader.onload=e=>{
    originalDataUrl=e.target.result;
    preview.src=e.target.result;dropZone.classList.add('has-image');previewWrap.classList.add('show');
    dropIcon.style.display='none';dropText.textContent=f.name;
    const mb=(f.size/1024/1024).toFixed(2);
    fileInfo.textContent=f.name+' ('+mb+' MB)';btnConvert.classList.add('show');
  };
  reader.readAsDataURL(f);
}

btnConvert.addEventListener('click',async()=>{
  if(!currentFile)return;
  btnConvert.classList.add('loading');btnConvert.classList.remove('show');
  result.classList.remove('show');error.classList.remove('show');
  progress.classList.add('show');progressFill.style.width='30%';progressText.textContent=LANG[currentLang].progressConverting;
  const form=new FormData();form.append('image',currentFile);
  try{
    const resp=await fetch('/convert',{method:'POST',body:form});
    const data=await resp.json();progressFill.style.width='100%';progressText.textContent=LANG[currentLang].progressDone;
    if(data.error){showError(data.error);return;}
    setTimeout(()=>{
      progress.classList.remove('show');progressFill.style.width='0%';
      compareAfter.src=data.preview+'&t='+Date.now();
      compareBeforeImg.src=originalDataUrl;
      var t=LANG[currentLang];resultSize.setAttribute('data-size',data.size[0]+' × '+data.size[1]);resultSize.textContent=t.size+data.size[0]+' × '+data.size[1]+t.px;resultFormat.textContent=t.tiffUncompressed;
      downloadLink.href=data.url;
      result.classList.add('show');compareWrap.classList.add('show');downloadSection.classList.add('show');
      btnConvert.classList.remove('loading');
      sliderInited=false;
      initSlider();
    },500);
  }catch(e){showError(LANG[currentLang].errorConn+e.message);btnConvert.classList.remove('loading');progress.classList.remove('show')}
});

function initSlider(){
  if(sliderInited)return;
  sliderInited=true;
  const container=compareContainer;
  const before=compareBefore;
  const handle=compareHandle;
  const beforeImg=compareBeforeImg;

  function syncWidth(){
    var w=container.clientWidth;
    beforeImg.style.width=w+'px';
  }

  function setPos(pct){
    pct=Math.max(0,Math.min(100,pct));
    before.style.width=pct+'%';
    handle.style.left=pct+'%';
  }

  function posFromEvent(e){
    var rect=container.getBoundingClientRect();
    var x=(e.touches?e.touches[0].clientX:e.clientX)-rect.left;
    return (x/rect.width)*100;
  }

  function onMove(e){
    if(!isDragging)return;
    e.preventDefault();
    setPos(posFromEvent(e));
  }

  function onStart(e){
    isDragging=true;
    container.classList.add('dragging');
    setPos(posFromEvent(e));
  }

  function onEnd(){
    isDragging=false;
    container.classList.remove('dragging');
  }

  compareAfter.onload=function(){
    syncWidth();
    setPos(50);
  };
  if(compareAfter.complete)syncWidth();

  window.addEventListener('resize',syncWidth);
  setPos(50);
  container.addEventListener('mousedown',onStart);
  document.addEventListener('mousemove',onMove);
  document.addEventListener('mouseup',onEnd);
  container.addEventListener('touchstart',onStart,{passive:true});
  document.addEventListener('touchmove',onMove,{passive:false});
  document.addEventListener('touchend',onEnd);
}

// Expand/collapse
var backdrop=null;
btnExpand.addEventListener('click',function toggle(){
  expanded=!expanded;
  if(expanded){
    backdrop=document.createElement('div');
    backdrop.className='compare-expanded-backdrop';
    document.body.appendChild(backdrop);
    compareWrap.classList.add('compare-expanded');
    btnExpand.textContent='✕';
    btnExpand.title=LANG[currentLang].collapse;
    document.body.style.overflow='hidden';
    backdrop.addEventListener('click',toggle);
  }else{
    compareWrap.classList.remove('compare-expanded');
    if(backdrop){backdrop.remove();backdrop=null}
    btnExpand.textContent='⛶';
    btnExpand.title=LANG[currentLang].expand;
    document.body.style.overflow='';
  }
  var w=compareContainer.clientWidth;
  compareBeforeImg.style.width=w+'px';
});

function showError(msg){error.textContent=msg;error.classList.add('show');btnConvert.classList.remove('loading');btnConvert.classList.add('show');progress.classList.remove('show')}
</script>
</body>
</html>"""


# ─── Main ──────────────────────────────────────────────────────────────

def safe_print(text):
    try:
        print(text)
    except UnicodeEncodeError:
        print(text.encode("ascii", "replace").decode())


def main():
    port = start_server()
    url = f"http://127.0.0.1:{port}"
    safe_print("=========================================")
    safe_print("  RGB -> CMYK Converter")
    safe_print(f"  Open: {url}")
    safe_print("  Close this window to exit")
    safe_print("=========================================")
    webbrowser.open(url)
    try:
        while True:
            import time
            time.sleep(3600)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
