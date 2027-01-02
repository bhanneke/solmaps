// record.mjs <address of the 3D map> <film.js> <out.mp4 or folder/> <width> <height> [times for stills, comma separated]
// Draws a film frame by frame in headless Chrome and hands the pictures to ffmpeg. Needs Google Chrome and ffmpeg.
import {spawn} from 'node:child_process';import fs from 'node:fs';import os from 'node:os';import path from 'node:path';
const [,,url,film,out,W,H,times]=process.argv,port=9800+Math.floor(Math.random()*190),prof=fs.mkdtempSync(path.join(os.tmpdir(),'film-'));
const ch=spawn('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',['--headless=new','--use-angle=metal','--enable-gpu','--ignore-gpu-blocklist','--no-first-run',`--remote-debugging-port=${port}`,`--user-data-dir=${prof}`,`--window-size=${W},${H}`,'about:blank'],{stdio:'ignore'});
const wait=ms=>new Promise(r=>setTimeout(r,ms));let tab;for(let i=0;i<60&&!tab;i++){await wait(250);try{tab=(await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find(t=>t.type==='page')}catch{}}
const ws=new WebSocket(tab.webSocketDebuggerUrl);await new Promise(r=>ws.onopen=r);let id=0;const open={};
ws.onmessage=m=>{const d=JSON.parse(m.data);if(d.id&&open[d.id]){open[d.id](d.result||d.error);delete open[d.id]}else if(d.method==='Runtime.exceptionThrown')console.log('PAGE ERROR',d.params.exceptionDetails.exception?.description)};
const send=(method,params={})=>new Promise(r=>{open[++id]=r;ws.send(JSON.stringify({id,method,params}))});
const run=async(expression)=>{const r=await send('Runtime.evaluate',{expression,awaitPromise:true,returnByValue:true});if(r.exceptionDetails)throw new Error(r.exceptionDetails.exception?.description||r.exceptionDetails.text);return r.result.value};
try{
 await send('Runtime.enable');await send('Page.enable');await send('Emulation.setDeviceMetricsOverride',{width:+W,height:+H,deviceScaleFactor:1,mobile:false});await send('Page.navigate',{url});
 for(let i=0;i<120;i++){await wait(250);const r=await send('Runtime.evaluate',{expression:"typeof SK!=='undefined'&&typeof camera!=='undefined'"});if(r.result?.value)break}
 await send('Runtime.evaluate',{expression:fs.readFileSync(film,'utf8')});console.log(await run(`filmInit(${W},${H})`));
 if(times){for(const t of times.split(',').filter(Boolean))fs.writeFileSync(path.join(out,`${W}x${H}_${(+t).toFixed(1).padStart(4,'0')}.jpg`),Buffer.from(await run(`filmShot(${t})`),'base64'));if(times.endsWith(','))console.log(await run('filmJolts()'))}
 else{const [T,fps]=await run('[FILM.T,FILM.fps]'),n=Math.round(T*fps),ff=spawn('ffmpeg',['-loglevel','error','-y','-f','image2pipe','-c:v','mjpeg','-framerate',String(fps),'-i','-','-an','-vf','scale=out_color_matrix=bt709:out_range=tv','-c:v','libx264','-preset','medium','-crf','17','-pix_fmt','yuv420p','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-movflags','+faststart',out],{stdio:['pipe','inherit','inherit']});
  const t0=Date.now();for(let i=0;i<n;i++){const b=Buffer.from(await run(`filmShot(${i/fps})`),'base64');if(!ff.stdin.write(b))await new Promise(r=>ff.stdin.once('drain',r))}
  ff.stdin.end();await new Promise(r=>ff.on('close',r));console.log(n,'frames in',Math.round((Date.now()-t0)/1000),'s')}
}finally{ws.close();ch.kill()}
