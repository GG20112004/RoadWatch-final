// Behavioral checks for the browser latch using the actual component script.
// Run with Node.js: node tests/test_alarm.cjs. No audio device is opened.
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const assert=require('node:assert/strict');
const html=fs.readFileSync(path.join(__dirname,'../dashboard/alarm_component/index.html'),'utf8');
const source=html.split('<script>')[1].split('</script>')[0];
const elements={};
for(const id of ['status','enable','test','silence','mute','volume'])elements[id]={textContent:'',value:id==='volume'?'0.3':'',classList:{add(){},remove(){}}};
const params=()=>({events:[],setValueAtTime(v,t){this.events.push([v,t])},setTargetAtTime(v,t){this.events.push([v,t])}});
let instance,messageListener,componentState,clock=10000;
class AudioMock{
  constructor(){instance=this;this.currentTime=0;this.state='suspended';this.oscillators=[];this.gains=[];}
  async resume(){this.state='running';} async suspend(){this.state='suspended';}
  createGain(){const g={gain:params(),connections:[],connect(to){this.connections.push(to)},disconnect(){this.disconnected=true}};this.gains.push(g);return g;}
  createOscillator(){const o={frequency:params(),connections:[],connect(to){this.connections.push(to)},disconnect(){this.disconnected=true},start(t){this.started=t},stop(){this.stopped=true}};this.oscillators.push(o);return o;}
}
const parent={postMessage(data){if(data.type==='streamlit:setComponentValue')componentState=data.value;}};
const context={document:{getElementById:id=>elements[id]},window:{AudioContext:AudioMock,parent,addEventListener:(name,cb)=>{messageListener=cb}},performance:{now:()=>clock}};
vm.createContext(context);vm.runInContext(source,context);
const render=alerts=>messageListener({source:parent,data:{type:'streamlit:render',args:{alerts}}});
(async()=>{
  render([{id:'old'}]);await elements.enable.onclick();assert.equal(instance.oscillators.length,0);
  render([{id:'old'},{id:'new',camera:'Test',category:'Crowd'}]);assert.equal(instance.oscillators.length,3);
  assert.equal(componentState.latched,true);assert.equal(componentState.enabled,true);
  // Modulation is connected to AudioParams and runs until nodes are explicitly stopped.
  assert.equal(instance.oscillators[0].type,'triangle');assert.equal(instance.oscillators[0].frequency.events[0][0],950);
  assert.equal(instance.gains[1].gain.events[0][0],300);
  assert.equal(instance.gains[1].connections[0],instance.oscillators[0].frequency);
  assert.equal(instance.gains[0].gain.events[0][0],.3);
  clock+=12*60*60*1000;instance.currentTime=12*60*60;render([]);
  assert(instance.oscillators.every(o=>!o.stopped));assert.equal(componentState.latched,true);
  render([{id:'new'}]);assert.equal(instance.oscillators.length,3);
  render([{id:'another-camera',camera:'Second camera',category:'Accident'}]);assert.equal(instance.oscillators.length,3);
  assert(elements.status.textContent.includes('Second camera'));
  elements.volume.value='.2';elements.volume.oninput();assert.equal(instance.gains[0].gain.events.at(-1)[0],.2);
  elements.silence.onclick();assert.equal(componentState.latched,false);assert.equal(componentState.enabled,true);
  assert(instance.oscillators.every(o=>o.stopped&&o.disconnected));
  render([{id:'another-camera'}]);assert.equal(instance.oscillators.length,3);
  render([{id:'new-after-silence',camera:'Test',category:'Fight'}]);assert.equal(instance.oscillators.length,6);
  elements.mute.onclick();assert.equal(componentState.enabled,false);assert.equal(componentState.latched,false);
  assert(instance.oscillators.every(o=>o.stopped));
  render([{id:'muted'}]);await elements.enable.onclick();render([{id:'muted'}]);assert.equal(instance.oscillators.length,6);
  elements.mute.onclick();await elements.test.onclick();assert.equal(instance.oscillators.length,9);
  assert.equal(componentState.enabled,false);assert.equal(componentState.latched,true);
  await elements.test.onclick();assert.equal(instance.oscillators.length,9); // no stacked tests
  render([]);assert(instance.oscillators.slice(6).every(o=>!o.stopped));
  elements.silence.onclick();assert.equal(componentState.latched,false);assert.equal(componentState.enabled,false);
  await elements.enable.onclick();instance.state='suspended';
  render([{id:'browser-paused',camera:'Test',category:'Crowd'}]);assert.equal(componentState.latched,true);
  await elements.enable.onclick();assert.equal(instance.oscillators.length,12);assert.equal(componentState.latched,true);
  elements.mute.onclick();assert(instance.oscillators.every(o=>o.stopped));
  // Mute/Silence must win even if a Test click is awaiting browser audio activation.
  let release;
  instance.resume=()=>new Promise(resolve=>{release=()=>{instance.state='running';resolve()};});
  const pendingTest=elements.test.onclick();elements.mute.onclick();release();await pendingTest;
  assert.equal(instance.oscillators.length,12);assert.equal(componentState.enabled,false);assert.equal(componentState.latched,false);
  const pendingEnable=elements.enable.onclick();elements.silence.onclick();release();await pendingEnable;
  assert.equal(componentState.enabled,false);assert.equal(instance.oscillators.length,12);
  console.log('PASS: persistent siren, threshold-event trigger, duplicate/multi-camera suppression, silence/rearm, mute, live volume, looping test, and paused-browser recovery.');
})().catch(e=>{console.error(e);process.exitCode=1});
