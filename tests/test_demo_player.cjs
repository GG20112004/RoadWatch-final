// Timing checks for the Demo mode player (beep at the expected alarm time, 30 s scrolling chart).
// Run with Node.js: node tests/test_demo_player.cjs. No audio device is opened.
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const assert=require('node:assert/strict');
const context={};vm.createContext(context);
vm.runInContext(fs.readFileSync(path.join(__dirname,'../dashboard/demo_player_component/logic.js'),'utf8'),context);
const L=context.DemoLogic;
// Arrays from the vm realm have another prototype, so compare values as JSON.
const same=(a,b)=>assert.equal(JSON.stringify(a),JSON.stringify(b));
// Wrong-way alarm at 13.5 s on the player: fires once when playback passes it, not on a long seek jump.
assert.equal(L.crossed(13.45,13.52,13.5),true);
assert.equal(L.crossed(13.5,13.6,13.5),false);   // already past
assert.equal(L.crossed(13.0,13.4,13.5),false);   // not yet
assert.equal(L.crossed(2,16,13.5),false);        // seek jump over the alarm
assert.equal(L.crossed(1.25,1.3,1.3),true);      // accident alarm at 1.3 s
assert.equal(L.rearm(5,13.5),true);assert.equal(L.rearm(13.49,13.5),false);
// Scrolling 30 s window ending at the playhead.
same(L.range(5,42.5),[0,30]);
same(L.range(40,42.5),[10,40]);
same(L.range(3,6),[0,6]);            // short clip shows the whole clip
// Points are revealed only up to the playhead, with one earlier point for line continuity.
const pts=[[0,.1],[5,.2],[10,.3],[15,.4],[20,.5]];
same(L.visible(pts,12,0),[[0,.1],[5,.2],[10,.3]]);
same(L.visible(pts,20,8),[[5,.2],[10,.3],[15,.4],[20,.5]]);
const html=fs.readFileSync(path.join(__dirname,'../dashboard/demo_player_component/index.html'),'utf8');
for(const text of ['Sound on','Sound off','Test sound','Show chart','role="alert"','ANOMALY DETECTED'])assert(html.includes(text),text);
console.log('PASS: demo alarm crossing, re-arm on seek back, 30 s scrolling window, playhead-revealed scores, controls present.');
