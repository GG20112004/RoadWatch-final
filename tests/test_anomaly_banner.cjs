// Demo player banner timing: ANOMALY DETECTED shows only after an alarm is detected on playback and clears 5 s later.
// Run with Node.js: node tests/test_anomaly_banner.cjs.
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const assert=require('node:assert/strict');
const context={};vm.createContext(context);
vm.runInContext(fs.readFileSync(path.join(__dirname,'../dashboard/demo_player_component/logic.js'),'utf8'),context);
const L=context.DemoLogic,same=(a,b)=>assert.equal(JSON.stringify(a),JSON.stringify(b));
const alarms=[{t:29.8,type:'Restricted zone'},{t:32.6,type:'Restricted zone'},{t:40,type:'Fall'}];
assert.equal(L.HOLD,5);
same(L.active(alarms,29.7,5),[]);                       // nothing before the detection: no expected-alarm banner
same(L.active(alarms,29.8,5),['Restricted zone']);
same(L.active(alarms,36,5),['Restricted zone']);        // 32.6 extends the same alarm
same(L.active(alarms,37.7,5),[]);                       // cleared 5 s after the last detection
same(L.active(alarms,41,5),['Fall']);
same(L.active([{t:1,type:'A'},{t:2,type:'B'}],3,5),['B','A']);  // newest first
const html=fs.readFileSync(path.join(__dirname,'../dashboard/demo_player_component/index.html'),'utf8');
assert(!html.includes("'expected'"),'no expected-alarm marker');
assert(!/threshold/i.test(html.split('function draw')[1].split('function legend')[0]),'no threshold lines in the chart');
assert(html.includes('a.t>cur')&&html.includes('f>cur'),'markers only once reached');
console.log('PASS: banner only after detection, clears after 5 s, newest first; chart has no expected markers or thresholds.');
