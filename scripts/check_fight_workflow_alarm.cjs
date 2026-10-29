// Use confirmed replay packets with the actual alarm script; no audio device is opened.
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),crypto=require('node:crypto');
const assert=require('node:assert/strict');
const inputBytes=fs.readFileSync(process.argv[2]);
const input=JSON.parse(inputBytes);
const html=fs.readFileSync(path.join(__dirname,'../dashboard/alarm_component/index.html'),'utf8');
const source=html.split('<script>')[1].split('</script>')[0];
const elements={};
for(const id of ['status','enable','test','silence','mute','volume'])elements[id]={textContent:'',value:id==='volume'?'.3':'',classList:{add(){},remove(){}}};
const param=()=>({setValueAtTime(){},setTargetAtTime(){}});
let audio,listener,state,clock=0;
class AudioMock {
  constructor(){audio=this;this.state='suspended';this.currentTime=0;this.oscillators=[];}
  async resume(){this.state='running';} async suspend(){this.state='suspended';}
  createGain(){return {gain:param(),connect(){},disconnect(){}};}
  createOscillator(){const item={frequency:param(),connect(){},disconnect(){this.disconnected=true;},start(){},stop(){this.stopped=true;}};this.oscillators.push(item);return item;}
}
const parent={postMessage(data){if(data.type==='streamlit:setComponentValue')state=data.value;}};
const context={document:{getElementById:id=>elements[id]},window:{AudioContext:AudioMock,parent,addEventListener:(name,fn)=>listener=fn},performance:{now:()=>clock}};
vm.createContext(context);vm.runInContext(source,context);
const render=alerts=>listener({source:parent,data:{type:'streamlit:render',args:{alerts}}});
(async()=>{
  render([]);await elements.enable.onclick();
  let first=null;
  for(const packet of input.packets){
    clock=packet.source_seconds*1000;audio.currentTime=packet.source_seconds;
    render(packet.alerts);
    if(first===null&&state.latched)first=packet.source_seconds;
    if(packet.source_seconds<input.expected_first_confirmation)assert.equal(audio.oscillators.length,0);
  }
  assert.equal(first,input.expected_first_confirmation);
  assert.equal(state.latched,true);assert.equal(audio.oscillators.length,3);
  assert.equal(state.toneCount,1);
  const last=input.packets.at(-1).alerts;
  render(last);assert.equal(audio.oscillators.length,3);
  clock+=6*60*60*1000;audio.currentTime+=6*60*60;render([]);
  assert.equal(state.latched,true);assert(audio.oscillators.every(item=>!item.stopped));
  elements.silence.onclick();assert.equal(state.latched,false);assert.equal(state.enabled,true);
  assert(audio.oscillators.every(item=>item.stopped&&item.disconnected));
  render(last);assert.equal(audio.oscillators.length,3);
  const report={test:'Real confirmation packets through actual browser alarm code with mocked audio',
    input_sha256:crypto.createHash('sha256').update(inputBytes).digest('hex'),
    first_trigger_source_seconds:first,no_early_alarm:true,duplicate_packet_suppressed:true,
    latched_after_six_hour_test_clock:true,stopped_only_after_manual_silence:true,
    replay_after_silence_suppressed:true,tone_count:state.toneCount,physical_audio_played:false};
  fs.writeFileSync(process.argv[3],JSON.stringify(report,null,2));
  console.log('PASS: confirmed fight triggered once, stayed latched, silenced manually, duplicate replay suppressed.');
})().catch(error=>{console.error(error);process.exitCode=1;});
