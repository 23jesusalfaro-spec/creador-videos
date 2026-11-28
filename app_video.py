#!/usr/bin/env python3
"""Creador de Videos 3D — app web local (http://127.0.0.1:5070)"""
import html as H, re, shutil, subprocess, sys, threading, time, uuid, webbrowser
from pathlib import Path
from flask import Flask, request, jsonify, send_file, Response

BASE = Path(__file__).resolve().parent
TRABAJOS = BASE / "trabajos"
TRABAJOS.mkdir(exist_ok=True)
PLANTILLA = BASE / "pro3d.html"
LOCK = threading.Lock()
jobs = {}
app = Flask(__name__)

FORMAS = {
    "nudo": "new THREE.TorusKnotGeometry(1.1, 0.36, 320, 56)",
    "esfera": "new THREE.SphereGeometry(1.5, 96, 96)",
    "anillo": "new THREE.TorusGeometry(1.3, 0.45, 96, 240)",
    "cubo": "new THREE.BoxGeometry(2, 2, 2)",
}
RESOLUCIONES = {"1280x720", "1920x1080", "1080x1920", "1080x1080"}


def dur_auto(d, normal):
    m = re.search(r"VIDEO_DURATION\s*=\s*([0-9.]+)", d.get("codigo") or "")
    if m:
        try:
            return max(2, min(300, int(-(-float(m.group(1)) // 1))))
        except Exception:
            pass
    return normal


def leer(d):
    def num(k, dflt, lo, hi):
        try:
            v = int(float(d.get(k, dflt)))
        except Exception:
            v = dflt
        return max(lo, min(hi, v))

    def col(k, dflt):
        v = d.get(k) or ""
        return v if re.fullmatch(r"#[0-9a-fA-F]{6}", v) else dflt

    res = d.get("res", "1280x720")
    if res not in RESOLUCIONES:
        res = "1280x720"
    forma = d.get("forma", "nudo")
    if forma not in FORMAS:
        forma = "nudo"
    return dict(
        titulo=(d.get("titulo") or "")[:80],
        codigo=(d.get("codigo") or "")[:400000],
        sub=(d.get("sub") or "")[:120],
        color=col("color", "#ff5a1f"),
        fondo=col("fondo", "#05060a"),
        forma=forma,
        res=tuple(int(x) for x in res.split("x")),
        dur=dur_auto(d, num("dur", 8, 2, 300)),
        fps=num("fps", 30, 24, 60),
    )


def preparar_codigo(c):
    c = c.strip()
    m = re.search(r"(<!DOCTYPE\s+html.*?</html>)", c, re.S | re.I)
    if m:
        c = m.group(1)
    else:
        c = re.sub(r"^```[a-zA-Z]*\s*|\s*```$", "", c).strip()
    if "<html" not in c.lower() and "<body" not in c.lower():
        c = ('<!DOCTYPE html><html><head><meta charset="utf-8"><style>'
             'html,body{margin:0;height:100%;overflow:hidden}</style></head><body>' + c + '</body></html>')
    srcs = "".join(re.findall(r"<script[^>]*src=[^>]*>", c, re.I))
    usa_three = "THREE." in c
    ya_three = re.search("three", srcs, re.I) or "importmap" in c or "import *" in c or "import {" in c
    if usa_three and not ya_three:
        if re.search("<script", c, re.I):
            c = re.sub("<script", '<script src="three.min.js"></script><script', c, count=1, flags=re.I)
        else:
            c = c.replace("</body>", '<script src="three.min.js"></script></body>', 1)
    return c


def construir_html(p):
    if p.get("codigo", "").strip():
        return preparar_codigo(p["codigo"])
    s = PLANTILLA.read_text(encoding="utf-8")
    s = s.replace("TU TÍTULO", H.escape(p["titulo"])).replace("ULTRA PRO · 3D", H.escape(p["sub"]))
    c = p["color"]
    r, g, b = int(c[1:3], 16), int(c[3:5], 16), int(c[5:7], 16)
    s = s.replace("0xff5a1f", "0x" + c[1:])
    s = s.replace("rgba(255,120,40,.7)", f"rgba({r},{g},{b},.7)")
    s = s.replace("#05060a", p["fondo"]).replace("0x05060a", "0x" + p["fondo"][1:])
    s = s.replace(FORMAS["nudo"], FORMAS[p["forma"]])
    extra = (".titulo{font-size:min(56px,6.5vw)!important;padding:0 5%;box-sizing:border-box}"
             ".sub{font-size:min(18px,2.4vw)!important}")
    return s.replace("</style>", extra + "</style>", 1)


def trabajar(jid, p, audio):
    j = jobs[jid]
    d = TRABAJOS / jid
    out = d / "video.mp4"
    w, h = p["res"]
    cmd = [sys.executable, "-u", str(BASE / "html_to_video.py"), str(d / "index.html"),
           "-o", str(out), "-d", str(p["dur"]), "--fps", str(p["fps"]),
           "--ancho", str(w), "--alto", str(h), "--escala", "1"]
    if audio:
        cmd += ["--audio", str(audio)]
    with LOCK:  # un render a la vez
        j["estado"] = "renderizando"
        j["t0"] = time.time()
        ok = False
        try:
            proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    text=True, bufsize=1)
            for line in proc.stdout:
                j["log"] = (j["log"] + line)[-3000:]
                m = re.search(r"Frame\s+(\d+)/(\d+)", line)
                if m:
                    j["pct"] = int(m.group(1)) * 100 // int(m.group(2))
            proc.wait()
            ok = proc.returncode == 0 and out.exists()
        except Exception as e:
            j["log"] += str(e)
        j["estado"] = "listo" if ok else "error"
        if ok:
            j["pct"] = 100


@app.get("/")
def index():
    return Response(INDEX, mimetype="text/html")


@app.get("/three.min.js")
def three():
    return send_file(BASE / "three.min.js", mimetype="application/javascript")


@app.get("/preview")
def preview():
    s = construir_html(leer(request.args)).replace('src="three.min.js"', 'src="/three.min.js"')
    return Response(s, mimetype="text/html")


@app.post("/preview")
def preview_post():
    s = construir_html(leer(request.form)).replace('src="three.min.js"', 'src="/three.min.js"')
    return Response(s, mimetype="text/html")


@app.post("/render")
def render():
    p = leer(request.form)
    jid = uuid.uuid4().hex[:8]
    d = TRABAJOS / jid
    d.mkdir()
    (d / "index.html").write_text(construir_html(p), encoding="utf-8")
    shutil.copy(BASE / "three.min.js", d / "three.min.js")
    audio = None
    f = request.files.get("audio")
    if f and f.filename:
        ext = Path(f.filename).suffix.lower()
        if ext in (".mp3", ".wav", ".m4a", ".aac", ".ogg"):
            audio = d / ("audio" + ext)
            f.save(audio)
    jobs[jid] = {"estado": "en cola", "pct": 0, "log": "", "t0": time.time()}
    threading.Thread(target=trabajar, args=(jid, p, audio), daemon=True).start()
    return jsonify(id=jid)


@app.get("/estado/<jid>")
def estado(jid):
    j = jobs.get(jid)
    if not j:
        return jsonify(estado="error", pct=0, log="No existe el trabajo", eta=None), 404
    eta = None
    if j["estado"] == "renderizando" and j["pct"] > 0:
        el = time.time() - j["t0"]
        eta = int(el / j["pct"] * (100 - j["pct"]))
    return jsonify(estado=j["estado"], pct=j["pct"], log=j["log"], eta=eta)


@app.get("/video/<jid>")
def video(jid):
    f = TRABAJOS / jid / "video.mp4"
    if not re.fullmatch(r"[0-9a-f]{8}", jid) or not f.exists():
        return "No encontrado", 404
    dl = request.args.get("d") == "1"
    return send_file(f, mimetype="video/mp4", as_attachment=dl, download_name=f"mi_video_{jid}.mp4")


INDEX = r"""<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8"><title>Creador de Videos 3D</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
*{box-sizing:border-box}
body{margin:0;background:#0d0f16;color:#e8eaf2;font:15px/1.4 system-ui,Arial,sans-serif;display:flex;min-height:100vh}
aside{width:340px;padding:22px;background:#141824;border-right:1px solid #232a3b;overflow:auto}
main{flex:1;padding:22px;display:flex;flex-direction:column;align-items:center;gap:16px}
h1{font-size:20px;margin:0 0 18px}
label{display:block;margin:14px 0 5px;font-size:12px;letter-spacing:.08em;text-transform:uppercase;color:#8f9ab5}
input[type=text],select,input[type=number],input[type=file]{width:100%;padding:9px 10px;border-radius:8px;border:1px solid #2b3349;background:#0d0f16;color:#fff}
textarea{width:100%;padding:9px 10px;border-radius:8px;border:1px solid #2b3349;background:#0d0f16;color:#9fe3b5;font:12px monospace;resize:vertical}
input[type=color]{width:100%;height:38px;border:1px solid #2b3349;border-radius:8px;background:#0d0f16;padding:2px}
.fila{display:flex;gap:10px}.fila>div{flex:1}
button{width:100%;margin-top:22px;padding:14px;border:0;border-radius:10px;background:linear-gradient(135deg,#ff6a2a,#ff3d71);color:#fff;font-size:16px;font-weight:700;cursor:pointer}
button:disabled{opacity:.5;cursor:wait}
#caja{width:100%;display:flex;justify-content:center;align-items:center;height:68vh}
#marco{background:#000;border-radius:10px;overflow:hidden;box-shadow:0 10px 40px #0008}
iframe{width:100%;height:100%;border:0}
#estado{width:100%;max-width:700px;text-align:center}
.barra{height:12px;background:#232a3b;border-radius:99px;overflow:hidden;margin:8px 0}
.barra div{height:100%;width:0;background:linear-gradient(90deg,#ff6a2a,#ff3d71);transition:width .3s}
video{max-width:100%;max-height:60vh;border-radius:10px;margin-top:10px}
a.dl{display:inline-block;margin-top:10px;padding:10px 18px;border-radius:8px;background:#1f8f5f;color:#fff;text-decoration:none;font-weight:600}
pre{text-align:left;background:#0d0f16;padding:10px;border-radius:8px;max-height:200px;overflow:auto;font-size:12px;color:#ff9a9a}
small{color:#7b86a3}
details{margin-top:16px;padding:10px 12px;border:1px solid #2b3349;border-radius:10px;background:#0f1320}
summary{cursor:pointer;font-weight:600;color:#ffd27a}
#idea{font:14px system-ui,Arial,sans-serif;color:#fff}
</style></head><body>
<aside>
<h1>🎬 Creador de Videos 3D</h1>
<label>Título</label><input type="text" id="titulo" value="MI VIDEO">
<label>Subtítulo</label><input type="text" id="sub" value="HECHO CON 3D">
<div class="fila"><div><label>Color objeto</label><input type="color" id="color" value="#ff5a1f"></div>
<div><label>Color fondo</label><input type="color" id="fondo" value="#05060a"></div></div>
<label>Forma</label>
<select id="forma"><option value="nudo">Nudo 3D</option><option value="esfera">Esfera</option><option value="anillo">Anillo</option><option value="cubo">Cubo</option></select>
<label>Formato</label>
<select id="res"><option value="1280x720">Horizontal 720p</option><option value="1920x1080">Horizontal 1080p (Full HD)</option><option value="1080x1920">Vertical 9:16 (Reels / TikTok)</option><option value="1080x1080">Cuadrado 1:1</option></select>
<div class="fila"><div><label>Duración (s)</label><input type="number" id="dur" value="8" min="2" max="300"></div>
<div><label>FPS</label><select id="fps"><option>30</option><option>24</option><option>60</option></select></div></div>
<details id="ia"><summary>🤖 ¿No tenés código? Pedíselo a una IA</summary>
<label>¿Qué querés que se vea?</label>
<textarea id="idea" rows="3" placeholder="Ej: un auto deportivo rojo girando en un garage oscuro, con luces de neón y el texto TURBO"></textarea>
<label>Estilo</label>
<select id="tipo"><option value="3d">3D realista (Three.js)</option><option value="2d">2D animado (canvas, textos, gráficos)</option></select>
<button id="copiar" type="button" style="margin-top:12px">Copiar prompt para la IA</button>
<p id="okcopia"><small>Usa el Formato y la Duración de acá arriba. La IA te devuelve un HTML: copialo entero y pegalo en el cuadro de abajo.</small></p></details>
<label>Pegar código HTML (opcional)</label><textarea id="codigo" rows="6" placeholder="Pegá acá un HTML completo con Three.js, canvas, CSS... Si lo usás, se ignoran título, colores y forma."></textarea><label>Audio (opcional)</label><input type="file" id="audio" accept=".mp3,.wav,.m4a,.aac,.ogg">
<button id="go">Generar video</button>
<p><small>La vista previa es instantánea. Generar el video tarda más (se renderiza cuadro por cuadro).</small></p>
</aside>
<main>
<div id="caja"><div id="marco"><iframe id="vista"></iframe></div></div>
<div id="estado"></div>
</main>
<script>
const $=id=>document.getElementById(id);
const campos=['titulo','sub','color','fondo','forma','res','dur','fps'];
const qs=()=>new URLSearchParams(Object.fromEntries(campos.map(c=>[c,$(c).value]))).toString();
function ajustar(){
  const [w,h]=$('res').value.split('x').map(Number);
  const cw=$('caja').clientWidth,ch=$('caja').clientHeight,k=Math.min(cw/w,ch/h);
  $('marco').style.width=Math.floor(w*k)+'px';$('marco').style.height=Math.floor(h*k)+'px';
}
let tm;
function prev(){clearTimeout(tm);tm=setTimeout(async()=>{ajustar();
  if($('codigo').value.trim()){
    const fd=new FormData();campos.forEach(c=>fd.append(c,$(c).value));fd.append('codigo',$('codigo').value);
    $('vista').srcdoc=await (await fetch('/preview',{method:'POST',body:fd})).text();
  }else{$('vista').removeAttribute('srcdoc');$('vista').src='/preview?'+qs();}
},500);}
campos.forEach(c=>$(c).addEventListener('input',prev));
$('codigo').addEventListener('input',()=>{const m=$('codigo').value.match(/VIDEO_DURATION\s*=\s*([0-9.]+)/);if(m)$('dur').value=Math.ceil(m[1]);prev();});addEventListener('resize',ajustar);prev();

const TAG3='<scr'+'ipt src="three.min.js"></scr'+'ipt>';
function armarPrompt(){
  const idea=$('idea').value.trim()||'[ACÁ ESCRIBÍ LO QUE QUERÉS VER EN EL VIDEO]';
  const [w,h]=$('res').value.split('x').map(Number);
  const forma=w===h?'cuadrado':(h>w?'vertical (reels / TikTok)':'horizontal');
  const dur=$('dur').value||10,tres=$('tipo').value==='3d';
  const lib=tres
    ?`3D con Three.js r149: cargalo EXACTAMENTE con ${TAG3} (ya existe en mi programa), sin imports, sin módulos y sin CDN. Usá WebGLRenderer con antialias, renderer.outputEncoding=THREE.sRGBEncoding, toneMapping ACESFilmic, sombras suaves (PCFSoftShadowMap), luces de tres puntos y materiales metálicos o brillantes. No uses OrbitControls ni loaders ni modelos externos: armá todo con geometrías.`
    :`2D con un <canvas> y JavaScript puro, sin librerías. Dibujá todo con formas, degradados, partículas y brillos (shadowBlur).`;
  return `Quiero que me escribas UN archivo HTML autocontenido que mi programa va a grabar a video (MP4) cuadro por cuadro con Playwright y ffmpeg. Respondé SOLO con el código HTML completo en un único bloque, sin explicaciones.

LO QUE QUIERO VER:
${idea}

DATOS DEL VIDEO:
- Formato: ${w}x${h} (${forma})
- Duración: ${dur} segundos
- Tipo: ${lib}

REGLAS TÉCNICAS (obligatorias; si no las cumplís el video sale negro o trabado):
1. Un solo archivo HTML con CSS y JS adentro. Nada de imágenes, fuentes, librerías ni recursos de internet. Todo se dibuja con código.
2. Tamaño: usá innerWidth e innerHeight (W y H), nunca medidas fijas. Escalá todo con u=Math.min(W/1080,H/1080) para que se vea bien en vertical, horizontal y cuadrado. Respetá devicePixelRatio.
3. TIEMPO: animá solo con requestAnimationFrame usando el timestamp que recibe el callback:
   let T0=null; function frame(ts){ if(T0===null)T0=ts; const t=(ts-T0)/1000; draw(t); requestAnimationFrame(frame); } requestAnimationFrame(frame);
   PROHIBIDO usar setInterval, setTimeout para animar, Date.now() y performance.now(). Todo debe ser función de t (segundos desde 0). Si usás azar, que sea con un generador de semilla fija (nada de Math.random por cuadro).
4. Al principio del script poné: window.VIDEO_DURATION = ${dur};
5. Todo debe ocurrir dentro de esos ${dur} segundos: un gancho fuerte en el segundo 0 a 1 y fundido a negro en el último segundo.
6. Texto en español, fuente del sistema (Helvetica Neue, Arial), grande y legible, que aparezca palabra por palabra con easing.
7. Sin sonido, sin clicks, sin interacción, sin scroll.

CALIDAD (que se vea profesional, no de ejemplo):
- Fondo con degradado y viñeta, partículas suaves y brillos (glow).
- Easing en todos los movimientos, nunca lineales. Paleta de 2 o 3 colores coherentes.
- Escenas con transiciones suaves y movimiento de cámara o de elementos todo el tiempo.

Devolveme el HTML completo y listo para pegar.`;
}
$('copiar').onclick=async()=>{
  const txt=armarPrompt();
  try{await navigator.clipboard.writeText(txt);}
  catch(e){const ta=document.createElement('textarea');ta.value=txt;document.body.appendChild(ta);ta.select();document.execCommand('copy');ta.remove();}
  $('okcopia').innerHTML='<small style="color:#6ee7a8">✓ Copiado. Pegalo en ChatGPT, Claude o Gemini, y después pegá el HTML que te devuelva en el cuadro de abajo.</small>';
};
const fmt=s=>s==null?'':(s>=60?Math.floor(s/60)+' min '+(s%60)+' s':s+' s');
$('go').onclick=async()=>{
  $('go').disabled=true;
  $('estado').innerHTML='<p>Enviando...</p>';
  const fd=new FormData();campos.forEach(c=>fd.append(c,$(c).value));fd.append('codigo',$('codigo').value);
  if($('audio').files[0])fd.append('audio',$('audio').files[0]);
  const {id}=await (await fetch('/render',{method:'POST',body:fd})).json();
  const t=setInterval(async()=>{
    const e=await (await fetch('/estado/'+id)).json();
    if(e.estado==='listo'){
      clearInterval(t);$('go').disabled=false;
      $('estado').innerHTML='<h3>✅ ¡Listo!</h3><video controls autoplay loop src="/video/'+id+'"></video><br><a class="dl" href="/video/'+id+'?d=1">⬇ Descargar MP4</a>';
    }else if(e.estado==='error'){
      clearInterval(t);$('go').disabled=false;
      $('estado').innerHTML='<h3>❌ Falló</h3><pre></pre>';$('estado').querySelector('pre').textContent=e.log;
    }else{
      $('estado').innerHTML='<p>'+(e.estado==='en cola'?'En cola...':'Renderizando... '+e.pct+'%')+(e.eta!=null?' — faltan ~'+fmt(e.eta):'')+'</p><div class="barra"><div style="width:'+e.pct+'%"></div></div>';
    }
  },1000);
};
</script></body></html>
"""

if __name__ == "__main__":
    for f in (PLANTILLA, BASE / "three.min.js", BASE / "html_to_video.py"):
        if not f.exists():
            sys.exit(f"Falta {f.name} en {BASE}")
    threading.Timer(1.2, lambda: webbrowser.open("http://127.0.0.1:5070")).start()
    print("Abriendo http://127.0.0.1:5070  (Ctrl+C para cerrar)")
    app.run(host="127.0.0.1", port=5070, debug=False, threaded=True)
