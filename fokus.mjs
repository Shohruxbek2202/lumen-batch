// fokus: egizak Chrome oynasini yashirib, Flow tabini "faol" holatda ushlab turadi (CDP fokus emulyatsiyasi). node fokus.mjs [soniya]
const l=await (await fetch("http://127.0.0.1:9333/json/list")).json(), t=l.find(x=>x.type=="page"&&x.url.includes("flow.google.com"));
if(!t){console.log("Flow tabi yo'q");process.exit(1)}
const w=new WebSocket(t.webSocketDebuggerUrl);let n=0;const p={};
w.onmessage=e=>{const m=JSON.parse(e.data);p[m.id]?.(m)};await new Promise(r=>w.onopen=r);
const c=(method,params={})=>new Promise(r=>{p[++n]=r;w.send(JSON.stringify({id:n,method,params}))});
const v=async()=>(await c("Runtime.evaluate",{expression:"document.visibilityState+' fokus='+document.hasFocus()"})).result?.result?.value;
console.log("oldin:",await v());
console.log("emulyatsiya:",JSON.stringify((await c("Emulation.setFocusEmulationEnabled",{enabled:true})).error||"ok"),JSON.stringify((await c("Page.setWebLifecycleState",{state:"active"})).error||"ok"));
await new Promise(r=>setTimeout(r,800));console.log("keyin:",await v());
const {result:b}=await c("Browser.getWindowForTarget");console.log("oyna:",JSON.stringify(b?.bounds));
await c("Browser.setWindowBounds",{windowId:b.windowId,bounds:{windowState:"normal"}});
await c("Browser.setWindowBounds",{windowId:b.windowId,bounds:{windowState:"minimized"}});
await new Promise(r=>setTimeout(r,1500));console.log("yashirilgach:",await v());
// rAF ishlayaptimi: fon tabida u to'xtaydi va bosishlar yo'qoladi
console.log("kadr/s:",(await c("Runtime.evaluate",{awaitPromise:true,expression:"new Promise(r=>{let k=0;const f=()=>{k++;requestAnimationFrame(f)};requestAnimationFrame(f);setTimeout(()=>r(k),1000)})"})).result?.result?.value);
setTimeout(()=>process.exit(0),(+process.argv[2]||0)*1000);
