// Runs the page script in jsdom against the built program and the mock.
// Usage: npm i --no-save jsdom@26.1.0 (anywhere on NODE_PATH), then node tests/page.js [FOLDER for page copies]
const {JSDOM,VirtualConsole}=require('jsdom');const {spawn}=require('child_process');const fs=require('fs');
const R=require('path').join(__dirname,'..')+'/',B='http://localhost:18970',S=process.argv[2]||'';
const sleep=ms=>new Promise(r=>setTimeout(r,ms));let n=0;const ok=(m,c,x)=>{n++;if(!c){console.log('FAIL',m,x||'');process.exitCode=1}};
(async()=>{const mock=spawn('python3',[R+'tests/mock_dockhand.py','18971']);
const app=spawn(R+'bloodhand',{env:{...process.env,DOCKHAND_URL:'http://127.0.0.1:18971',DOCKHAND_TOKEN:'dh_mock',APP_PASSWORD:'a long test password',PUBLIC_URL:B,PORT:'18970'}});
await sleep(1200);
const l=await fetch(B+'/login',{method:'POST',body:'password=a+long+test+password',redirect:'manual'});const ck=l.headers.get('set-cookie').split(';')[0];
const store={};const errs=[];
const js=await(await fetch(B+'/app.js')).text(),css=await(await fetch(B+'/app.css')).text(),hand='data:image/png;base64,'+Buffer.from(await(await fetch(B+'/icons/hand.png')).arrayBuffer()).toString('base64');
async function open(p){const h=await(await fetch(B+p,{headers:{cookie:ck}})).text();
  const vc=new VirtualConsole();vc.on('jsdomError',e=>{if(!/navigation|scrollIntoView/i.test(e.message))errs.push(p+' '+e.message+' '+(e.detail&&e.detail.stack||''))});
  const d=new JSDOM(h,{url:B+p,runScripts:'outside-only',pretendToBeVisual:true,virtualConsole:vc}),w=d.window;
  w.fetch=(u,o={})=>{o.headers={...(o.headers||{}),cookie:ck,'sec-fetch-site':'same-origin'};return fetch(new URL(u,B+p),o)};
  w.matchMedia=()=>({matches:false});w.Element.prototype.scrollIntoView=()=>{};
  w.HTMLDialogElement.prototype.showModal=function(){this.open=true};w.HTMLDialogElement.prototype.close=function(v){this.open=false;if(v!==undefined)this.returnValue=v;this.onclose&&this.onclose()};
  for(const k in store)w.sessionStorage.setItem(k,store[k]);
  w.addEventListener('unhandledrejection',e=>errs.push(p+' rej '+e.reason));
  w.localStorage.setItem('envs','{"1":"nas","2":"pi"}');w.eval(js);await sleep(350);
  return{w,d:w.document,$:s=>w.document.querySelector(s),yes(){w.document.querySelector('#ask').close('yes')},
    snap(f){if(!S)return;let t=d.serialize().replace(/<link rel="stylesheet"[^>]*>/,'<style>'+css+'</style>').replace(/<script src[^>]*><\/script>/g,'').replaceAll('/icons/hand.png',hand).replace(/<link rel="(manifest|icon)"[^>]*>/g,'').replace(/calc\(100dvh - \d+px\)/g,'380px').replace('100vw - 32px','100% - 32px').replace('85dvh','700px').replace(/\d+vh/g,'300px');fs.writeFileSync(S+'/shots/'+f+'.html',t)},
    done(){for(const k of Object.keys(w.sessionStorage))store[k]=w.sessionStorage.getItem(k);w.close()}}}
const type=(x,s,v)=>{const e=x.$(s);e.value=v;e.dispatchEvent(new x.w.Event('input',{bubbles:true}))};
const vis=x=>[...x.d.querySelectorAll('#live [data-find]')].filter(e=>!e.hidden).length;
// history so that charts have a shape
{const t=Date.now(),h={};for(const k of['s:immich','s:jellyfin','c:jellyfin','s:books','c:immich-server','c:immich-postgres','c:audiobookshelf'])h[k]=Array.from({length:60},(_,i)=>[t-(60-i)*5000,3+2*Math.sin(i/5)+Math.random()*2,(350+30*Math.sin(i/9))*1048576]);const T=h['s:immich'].map(p=>p[0]),D={};for(const k in h)D[k]=[h[k].map(p=>p[1]),h[k].map(p=>Math.round(p[2]/1048576))];store['stats:1']=JSON.stringify({t:T,d:D})}
let x=await open('/?env=1');
ok('stats on rows',/%.*MB/.test(x.$('[data-stat="s:immich"]').textContent),x.$('[data-stat="s:immich"]').textContent);
ok('filter counts',/Updates \d/.test(x.$('[data-show=update]').textContent),x.$('#filters').textContent);
const all=vis(x);x.snap('home');type(x,'#q','postgres');ok('search finds a stack by its container',vis(x)===1);type(x,'#q','');
x.$('[data-show=held]').click();ok('waiting filter',vis(x)===1&&x.$('[data-show=held]').getAttribute('aria-pressed')==='true');
x.w.eval('');x.done();x=await open('/?env=1');ok('filter is remembered',vis(x)===1);x.$('[data-show=all]').click();ok('all again',vis(x)===all);
x.$('#theme').click();ok('light theme',x.d.documentElement.dataset.theme==='light');x.$('#theme').click();ok('dark again',!x.d.documentElement.dataset.theme);
x.$('.menu').open=true;x.$('.menu button[data-post]').click();await sleep(100);ok('check starts and menu closes',!x.$('.menu').open&&!x.$('#toast').hidden);await sleep(900);ok('check done',/finished/.test(x.$('#toast').textContent),x.$('#toast').textContent);x.done();
x=await open('/s/immich?env=1');ok('chart history survives a page change',(x.$('[data-measure=cpu] .line').getAttribute('d').match(/[ML]/g)||[]).length>=60);ok('chart drawn',x.$('[data-measure=cpu] .line')&&/Peak/.test(x.$('[data-measure=cpu] small').textContent));
{const s=x.$('[data-measure=cpu] svg');s.getBoundingClientRect=()=>({left:0,width:160});s.dispatchEvent(new x.w.MouseEvent('pointermove',{clientX:40}));ok('chart scrub',!!x.$('.at'));s.dispatchEvent(new x.w.MouseEvent('pointerleave'));ok('scrub ends',!x.$('.at'))}
x.snap('stack');
x.$('[data-post*="/deploy"]').click();await sleep(20);ok('asks first',x.$('#ask').open);x.$('#ask').close('no');await sleep(50);ok('cancel does nothing',x.$('#toast').hidden);
x.$('[data-post*="/deploy"]').click();await sleep(20);x.yes();await sleep(300);ok('deploying',/Deploying immich/.test(x.$('#toast').textContent)&&x.$('[data-post]').disabled);x.done();
x=await open('/c/jellyfin?env=1');ok('job is followed on the next page',/Deploying|deployed/.test(x.$('#toast').textContent),x.$('#toast').textContent);await sleep(1500);ok('ends there',/deployed/.test(x.$('#toast').textContent),x.$('#toast').textContent);x.snap('container');
x.$('[data-post*="/stop"]').click();await sleep(20);x.yes();await sleep(1500);ok('page changes after stop',!!x.$('[data-post*="/start"]'));x.done();
x=await open('/s/immich/compose?env=1');type(x,'textarea','services:');x.$('[data-check]').click();await sleep(200);ok('findings',/line 2/.test(x.$('#findings').textContent));
type(x,'textarea','services:\n  a:\n    image: z\n');x.snap('compose');let h0=x.$('[name=hash]').value;x.$('form[data-save] .acts button:not([data-check]):not(.key)').click();await sleep(300);ok('saved',/Saved/.test(x.$('#toast').textContent)&&x.$('[name=hash]').value!==h0,x.$('#toast').textContent);
x.$('form[data-save] .key').click();await sleep(30);x.yes();await sleep(400);ok('save and deploy',/Deploying/.test(x.$('#toast').textContent),x.$('#toast').textContent);await sleep(1500);x.done();
x=await open('/c/jellyfin/shell?env=1');const run=async c=>{type(x,'#prompt input',c);x.$('#prompt .key').click();await sleep(300)};
await run('cd /usr');await run('ls | head -3');await run('ls /nope');ok('shell',/usr \$ ls \| head/.test(x.$('#term').textContent)&&x.$('#cwd').textContent==='/usr $'&&!!x.$('#term .err'),x.$('#term').textContent);
x.$('[data-key=up]').click();ok('history',x.$('#prompt input').value==='ls /nope');x.snap('shell');x.done();
x=await open('/c/jellyfin/log?env=1');ok('log',/request 1 handled/.test(x.$('#log').textContent));type(x,'#logq','request 299');ok('log filter',x.$('#log').textContent.split('\n').length===1);x.$('#follow').click();ok('pause',x.$('#follow').textContent==='Follow');x.done();
x=await open('/c/jellyfin/files?env=1&path=/');x.$('[data-kind=file]').click();await sleep(20);ok('asks a name',!x.$('#answer').hidden);x.done();
x=await open('/s/books/delete?env=1');x.$('[data-also=volumes]').checked=true;x.$('[data-post]').click();await sleep(20);ok('says what is deleted, and where',/volumes are deleted too\. Environment: nas/.test(x.$('#ask p').textContent),x.$('#ask p').textContent);x.yes();await sleep(400);
const calls=await(await fetch('http://127.0.0.1:18971/calls')).json();ok('delete options',/volumes=true&files=false/.test(calls.at(-1)[0]),calls.at(-1));x.done();
// Quick actions: attention, panel, undo, several jobs at once, update all.
const posts=async()=>(await(await fetch('http://127.0.0.1:18971/calls')).json()).map(c=>c[0]);
const press=(x,s)=>{const b=x.$(s);if(!b){ok('there is '+s,false);return}b.click()};
await fetch(B+'/do/c/jellyfin/start?env=1',{method:'POST',headers:{cookie:ck}});await sleep(500);x=await open('/?env=1');x.snap('attention');
const bad=()=>[...x.d.querySelectorAll('#attention [data-bad]')].filter(e=>!e.hidden).map(e=>e.dataset.bad);
ok('attention lists the broken ones',bad().some(b=>/^whisper Exited/.test(b))&&bad().some(b=>/^bookstack Unhealthy/.test(b)),bad().join());
x.$('[data-bad^=bookstack] [data-hide]').click();ok('one can be hidden',!bad().some(b=>/^bookstack/.test(b))&&bad().length>0);
type(x,'#q','zz');ok('attention steps aside for a search',x.$('#attention').hidden);type(x,'#q','');ok('and comes back',!x.$('#attention').hidden);
press(x,'li[data-row="s/immich"] [data-panel]');ok('panel opens at once',x.$('#sheet').open);await sleep(300);x.snap('panel');
ok('panel has the stack and its containers',/immich-server/.test(x.$('#panel').textContent)&&!!x.$('#panel [data-post*="/do/c/immich-postgres/restart"]')&&!!x.$('#panel a[href*="/c/immich-server/shell"]'),x.$('#sheet').textContent);
let before=(await posts()).length;press(x,'#panel [data-post*="/do/s/immich/restart"]');await sleep(100);
ok('panel closes and Undo is offered',!x.$('#sheet').open&&/Undo/.test(x.$('#toast').textContent),x.$('#toast').textContent);x.$('#toast button').click();await sleep(3300);
ok('undone: nothing was sent',(await posts()).length===before&&x.$('#toast').hidden);
press(x,'li[data-row="s/immich"] [data-panel]');await sleep(300);press(x,'#panel [data-post*="/do/s/immich/restart"]');await sleep(100);
press(x,'li[data-row="s/jellyfin"] [data-panel]');await sleep(300);press(x,'#panel [data-post*="/do/s/jellyfin/restart"]');await sleep(300);
ok('a second one starts the first without waiting',(await posts()).slice(before).some(p=>/stacks\/immich\/restart/.test(p)));ok('its row shows it',x.$('li[data-row="s/immich"]').classList.contains('busy'));
await sleep(3300);ok('both were sent',(await posts()).slice(before).filter(p=>/\/restart/.test(p)).length===2,(await posts()).slice(before).join());await sleep(1500);ok('rows are free again',!x.$('.busy'));
x.done();
x=await open('/?env=1');press(x,'li[data-row="s/immich"] [data-panel]');await sleep(300);press(x,'#panel [data-post*="/do/s/immich/restart"]');await sleep(100);before=(await posts()).length;
x.w.dispatchEvent(new x.w.Event('pagehide'));await sleep(500);ok('leaving the page does not lose it',(await posts()).slice(before).some(p=>/immich\/restart/.test(p)));await sleep(1000);x.done();
x=await open('/?env=1');await fetch('http://127.0.0.1:18971/fresh-updates');x.done();x=await open('/?env=1');
press(x,'#updates [data-post]');await sleep(30);ok('update all asks, by name',/audiobookshelf/.test(x.$('#ask p').textContent)&&/jellyfin/.test(x.$('#ask p').textContent),x.$('#ask p').textContent);x.yes();await sleep(1200);
ok('update all is done and gone',!x.$('#updates'),x.$('#toast').textContent);ok('one batch',(await posts()).at(-1)==='/api/containers/batch-update?env=1',(await posts()).at(-1));x.done();
ok('no script errors',!errs.length,errs.join('\n'));console.log(n+' script checks, exit '+(process.exitCode||0));app.kill();mock.kill();process.exit()})();
