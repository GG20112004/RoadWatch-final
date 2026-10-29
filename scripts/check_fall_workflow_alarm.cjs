// Reuse the actual dashboard alarm script with an explicit mock audio device.
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),crypto=require('node:crypto');
const assert=require('node:assert/strict');
const bytes=fs.readFileSync(process.argv[2]),input=JSON.parse(bytes);
const html=fs.readFileSync(path.join(__dirname,'../dashboard/alarm_component/index.html'),'utf8');
const source=html.split('<script>')[1].split('</script>')[0];
const elements={};
for(const id of ['status','enable','test','silence','mute','volume'])
  elements[id]={textContent:'',value:id==='volume'?'.3':'',classList:{add(){},remove(){}}};
const param=()=>({setValueAtTime(){},setTargetAtTime(){}});
let audio,listener,state,clock=0;
class AudioMock {
  constructor(){audio=this;this.state='suspended';this.currentTime=0;this.oscillators=[];}
  async resume(){this.state='running';} async suspend(){this.state='suspended';}
  createGain(){return {gain:param(),connect(){},disconnect(){}};}
  createOscillator(){const item={frequency:param(),connect(){},disconnect(){this.disconnected=true;},
    start(){},stop(){this.stopped=true;}};this.oscillators.push(item);return item;}
}
const parent={postMessage(data){if(data.type==='streamlit:setComponentValue')state=data.value;}};
const context={document:{getElementById:id=>elements[id]},window:{AudioContext:AudioMock,parent,
  addEventListener:(name,fn)=>listener=fn},performance:{now:()=>clock}};
vm.createContext(context);vm.runInContext(source,context);
const render=alerts=>listener({source:parent,data:{type:'streamlit:render',args:{alerts}}});
(async()=>{
  render([]);await elements.enable.onclick();
  let first=null,lastTime=-1;
  for(const packet of input.packets){
    assert(Number.isFinite(packet.source_seconds)&&packet.source_seconds>lastTime);
    lastTime=packet.source_seconds;clock=lastTime*1000;audio.currentTime=lastTime;
    render(packet.alerts);
    if(first===null&&state.latched)first=lastTime;
    if(input.expected_first_confirmation===null||lastTime<input.expected_first_confirmation)
      assert.equal(audio.oscillators.length,0);
  }
  assert.equal(first,input.expected_first_confirmation);
  const positive=first!==null,last=input.packets.at(-1)?.alerts??[];
  if(positive){
    assert.equal(state.latched,true);assert.equal(audio.oscillators.length,3);assert.equal(state.toneCount,1);
    render(last);assert.equal(audio.oscillators.length,3);
    clock+=6*60*60*1000;audio.currentTime+=6*60*60;render([]);
    assert.equal(state.latched,true);assert(audio.oscillators.every(item=>!item.stopped));
    elements.silence.onclick();assert.equal(state.latched,false);assert.equal(state.enabled,true);
    assert(audio.oscillators.every(item=>item.stopped&&item.disconnected));
    render(last);assert.equal(audio.oscillators.length,3);
  }else{
    assert.equal(state.latched,false);assert.equal(audio.oscillators.length,0);assert.equal(state.toneCount,0);
  }
  const report={test:'Cached rule-confirmation packets through actual browser alarm code with mocked audio',
    input_sha256:crypto.createHash('sha256').update(bytes).digest('hex'),first_trigger_source_seconds:first,
    no_early_alarm:true,quiet_when_no_rule_candidate:!positive,
    duplicate_packet_suppressed:positive?true:null,latched_after_six_hour_test_clock:positive?true:null,
    stopped_only_after_manual_silence:positive?true:null,replay_after_silence_suppressed:positive?true:null,
    tone_count:state.toneCount,physical_audio_played:false};
  fs.writeFileSync(process.argv[3],JSON.stringify(report,null,2));
  console.log(positive?'PASS: fall packet latched until manual Silence; duplicates suppressed.':'PASS: no candidate packet, no alarm.');
})().catch(error=>{console.error(error);process.exitCode=1;});
