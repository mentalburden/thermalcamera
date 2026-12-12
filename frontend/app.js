const $=id=>document.getElementById(id), canvas=document.querySelector('canvas')
const ctx=canvas.getContext('2d')
let image=ctx.createImageData(160,120)
let acquiredMs=0
let raw, last=-Infinity, pointer, pending=false, lut
const colors=[['05021b','491177','ba2262','fb6332','ffcf49','ffffee'],['000000','ffffff'],['ffffff','000000'],['460899','245bff','00dbce','66e048','fff31a','fc3510']]
function palette(){
 const stops=colors[$('palette').selectedIndex]
 $('bar').style.background='linear-gradient(90deg,'+stops.map(s=>'#'+s).join(',')+')'
 const rgb=stops.map(s=>s.match(/../g).map(v=>parseInt(v,16)))
 lut=Array.from({length:256},(_,k)=>{
  let x=k*(rgb.length-1)/255,i=Math.min(rgb.length-2,Math.floor(x))
  return rgb[i].map((v,j)=>v+(rgb[i+1][j]-v)*(x-i))
 })
}
function temp(r){let c=r/64-273.15;return $('unit').selectedIndex?c*1.8+32:c}
const fmt=r=>temp(r).toFixed(2)+$('unit').value
function marker(id,i){
 let m=$(id); m.textContent='+'
 const n=positions[i];m.style.left=(n%canvas.width+.5)*100/canvas.width+"%";m.style.top=(Math.floor(n/canvas.width)+.5)*100/canvas.height+"%"
}
function inspect(){
 if(raw && pointer!=null) $('pixel').textContent=[pointer%160,Math.floor(pointer/160)].join(', ')+' · '+fmt(raw[pointer])
}
function draw(){
 pending=false
 if(!raw)return
 let lo=0,hi=0,sum=0
 raw.forEach((v,i)=>{sum+=v;if(v<raw[lo])lo=i;if(v>raw[hi])hi=i})
 $('low').textContent='Low '+fmt(raw[lo])
 $('high').textContent='High '+fmt(raw[hi])
 $('stats').textContent=['Minimum','Maximum','Mean','Center'].map((s,i)=>s.padEnd(10)+fmt([raw[lo],raw[hi],sum/raw.length,raw[9680]][i])).join('\n')
 let auto=$('auto').checked,a=auto?temp(raw[lo]):$('min').valueAsNumber,b=auto?temp(raw[hi]):$('max').valueAsNumber
 if(auto&&a===b)b=a+1
 if(!(b>a)){$('scale').textContent='Invalid range · showing automatic';a=temp(raw[lo]);b=Math.max(a+.01,temp(raw[hi]))}
 else $('scale').textContent=a.toFixed(1)+' – '+b.toFixed(1)+$('unit').value
 raw.forEach((v,i)=>{
  const c=lut[Math.max(0,Math.min(255,Math.round(255*(temp(v)-a)/(b-a))))]
  const offset=positions[i]*4;image.data.set(c,offset);image.data[offset+3]=255
 })
 ctx.putImageData(image,0,0);marker('cold',lo);marker('hot',hi);inspect()
 canvas.dataset.renderMs=(performance.timeOrigin+performance.now()-acquiredMs).toFixed(2)
 canvas.dataset.frames=1+Number(canvas.dataset.frames||0)
}
function schedule(){if(!pending){pending=true;requestAnimationFrame(draw)}}
canvas.onpointermove=e=>{
 const r=canvas.getBoundingClientRect()
 const x=Math.floor((e.clientX-r.left)*canvas.width/r.width), y=Math.floor((e.clientY-r.top)*canvas.height/r.height)
 pointer=inverse[y*canvas.width+x]
 inspect()
}
$('unit').onchange=()=>{for(let k of ['min','max']){
 let n=+$(k).value;$(k).value=($('unit').selectedIndex?n*1.8+32:(n-32)/1.8).toFixed(3)
}}
document.onchange=()=>{palette();schedule()}
palette()
function openStream(){
 const ws=new WebSocket('ws://'+location.host+'/ws/v1/thermal')
 ws.binaryType='arraybuffer';ws.onclose=()=>setTimeout(openStream,1000)
 ws.onmessage=e=>{
  const d=new DataView(e.data)
  if(d.byteLength!==38448||d.getUint32(0)!==0x544d5031||d.getUint16(4)!==257||d.getUint16(6,true)!==48||d.getUint16(12,true)!==160||d.getUint16(14,true)!==120||d.getUint32(44,true)!==38400||(d.getUint32(8,true)&3)!==3)return
  canvas.dataset.sequence=String(d.getBigUint64(16,true))
  acquiredMs=Number(d.getBigUint64(32,true))/1000
  raw=new Uint16Array(19200)
  for(let i=0;i<raw.length;i++)raw[i]=d.getUint16(48+2*i,true)
  last=performance.now();schedule()
 }
}
openStream()
async function refresh(){
 try{
 const s=await (await fetch('/api/v1/state')).json()
 $('state').textContent=s.source.toUpperCase()+' · '+s.state
 $('metrics').textContent=s.fps+' FPS · '+(s.fps*77464/1e6).toFixed(2)+' MB/s · '+s.errors+' errors'
 $('link').textContent=['disconnected','fault'].includes(s.state)?'Connect':'Disconnect'
 }catch{$('state').textContent='Offline';$('metrics').textContent=''}
 setTimeout(refresh,500)
}
refresh()
setInterval(()=>{let stale=performance.now()-last>500;$('age').classList.toggle('live',!stale);$('age').textContent=stale?'STALE':'LIVE';$('photo').disabled=$('capture').disabled=stale},100)
async function post(action){
 let r=await fetch('/api/v1/'+action,{method:'POST',headers:{'Content-Type':'application/json','X-P1':'1'},body:'{}'})
 let v=await r.json()
 if(!r.ok){$('result').textContent=v.detail;return}
 if(v?.id){let a=document.createElement('a');a.href='/api/v1/captures/'+v.id;a.download=v.id+'.bin';a.textContent='Download raw frame';$('result').replaceChildren(a)}
}
$('link').onclick=()=>post($('link').textContent.toLowerCase())
$('capture').onclick=()=>post('capture')

let turns=0, recording=null, exporting=false, clipURL
const positions=new Uint16Array(19200), inverse=new Uint16Array(19200)
function rotate(step){
 if(recording)return
 turns=(turns+step+4)%4
 canvas.width=turns%2?120:160
 canvas.height=turns%2?160:120
 canvas.classList.toggle('portrait',Boolean(turns%2))
 image=ctx.createImageData(canvas.width,canvas.height)
 for(let i=0;i<19200;i++){
  const x=i%160,y=Math.floor(i/160)
  const n=[i,x*120+119-y,19199-i,(159-x)*120+y][turns]
  positions[i]=n
  inverse[n]=i
 }
 $('angle').textContent=turns*90+'°'
 pointer=null
 $('pixel').textContent='Move pointer to inspect'
 draw()
}
$('left').onclick=()=>rotate(-1)
$('right').onclick=()=>rotate(1)
rotate(0)

function recordControls(){
 $('left').disabled=$('right').disabled=!!recording
 $('rec').textContent=recording?'● REC':''
 $('record').classList.toggle('active',!!recording)
 $('record').textContent=recording?'■ Stop':'● Record'
 const quick=$('quick')
 const label=recording?'Stop':'Record'
 if(quick.title!==label){
  quick.title=label
  quick.setAttribute('aria-label',label)
  quick.firstElementChild.src=recording?'/icons/stop.png':'/icons/record.png'
 }
 quick.disabled=$('record').disabled=exporting||(!recording&&performance.now()-last>500)
}
function sampleClip(elapsed){
 const count=Math.min(750,Math.max(1,Math.ceil(elapsed/40)))
 if(recording.frames.length<count){
  const copy=image.data.slice()
  while(recording.frames.length<count)recording.frames.push(copy)
 }
}
async function finishClip(){
 if(!recording)return
 sampleClip(performance.now()-recording.start)
 const clip=recording
 recording=null
 exporting=true
 recordControls()
 $('timer').textContent='Encoding…'
 try{
  const response=await fetch('/api/v1/video?portrait='+clip.portrait,{
   method:'POST',headers:{'X-P1':'1'},
   body:new Blob(clip.frames,{type:'application/octet-stream'})
  })
  if(!response.ok)throw Error((await response.json()).detail)
  const mp4=await response.blob()
  if(clipURL)URL.revokeObjectURL(clipURL)
  clipURL=URL.createObjectURL(mp4)
  const a=document.createElement('a')
  a.href=clipURL
  a.download='P1-'+Date.now()+'.mp4'
  a.textContent='Download MP4 · '+(clip.frames.length/25).toFixed(2)+' s · '+(mp4.size/1e6).toFixed(2)+' MB'
  $('clip').replaceChildren(a)
  $('download').href=a.href
  $('download').download=a.download
  $('download').hidden=false
 }catch(err){$('clip').textContent=err.message}
 finally{exporting=false;$('timer').textContent='30 s max';recordControls()}
}
$('record').onclick=()=>{
 if(recording)return finishClip()
 if(exporting||!raw||performance.now()-last>500)return
 recording={start:performance.now(),frames:[],portrait:turns%2===1}
 sampleClip(0)
 recordControls()
}
setInterval(()=>{
 recordControls()
 if(!recording)return
 const elapsed=performance.now()-recording.start
 if(elapsed>=30000||performance.now()-last>500)return finishClip()
 sampleClip(elapsed)
 $('timer').textContent=(elapsed/1000).toFixed(1)+' / 30 s'
},40)

function showControls(open){
 $('drawer').inert=!open
 $('menu').setAttribute('aria-expanded',String(open))
 $(open?'close':'menu').focus({preventScroll:true})
}
$('menu').onclick=()=>showControls($('drawer').inert)
$('close').onclick=()=>showControls(false)
document.addEventListener('keydown',e=>{
 if(e.key==='Escape'&&!$('drawer').inert)showControls(false)
})
function syncFullscreen(){
 const active=!!document.fullscreenElement
 const label=active?'Exit fullscreen':'Enter fullscreen'
 $('full').title=label
 $('full').setAttribute('aria-label',label)
 $('full').firstElementChild.src=active?'/icons/exit.png':'/icons/full.png'
}
document.addEventListener('fullscreenchange',syncFullscreen)
$('full').disabled=!document.fullscreenEnabled
$('full').onclick=async()=>{
 try{
  if(document.fullscreenElement)await document.exitFullscreen()
  else await document.documentElement.requestFullscreen()
 }catch{syncFullscreen()}
}

$('quick').onclick=()=>$('record').click()
$('photo').onclick=()=>{
 if(!raw||performance.now()-last>500)return
 const a=document.createElement('a')
 a.download='P1-'+Date.now()+'.png'
 a.href=canvas.toDataURL('image/png')
 a.click()
}
