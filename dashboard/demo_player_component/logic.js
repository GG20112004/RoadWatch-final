// Pure timing helpers for the Demo mode player (Claude, 22 Oct 2026). Tested by tests/test_demo_player.cjs.
(function(root){
  const WINDOW=30;
  // Playback crossed an alarm time during normal play (not a long seek jump).
  function crossed(prev,cur,t){return prev<t&&cur>=t&&cur-prev<2}
  // Seeking back before an alarm re-arms it for the next play-through.
  function rearm(cur,t){return cur<t-.05}
  // Scrolling x-range: the last 30 s ending at the playhead, never before 0 and never shorter than the clip allows.
  function range(cur,duration){
    const span=Math.min(WINDOW,duration>0?duration:WINDOW);
    const end=Math.max(cur,span);
    return [Math.max(0,end-span),end];
  }
  // Points up to the playhead inside the visible range (one point earlier keeps the line continuous).
  function visible(points,cur,lo){
    const out=[];
    for(let i=0;i<points.length;i++){
      const [t,v]=points[i];
      if(t>cur)break;
      if(t>=lo||(i+1<points.length&&points[i+1][0]>=lo))out.push([t,v]);
    }
    return out;
  }
  // Anomaly types whose alarm fired within the last `hold` seconds of playback (newest first); none before an alarm.
  const HOLD=5;
  function active(alarms,cur,hold){
    const latest={};
    for(const a of alarms){if(a.t<=cur&&cur-a.t<=hold){const k=a.type||a.label;latest[k]=Math.max(latest[k]??-1,a.t)}}
    return Object.keys(latest).sort((x,y)=>latest[y]-latest[x]);
  }
  root.DemoLogic={WINDOW,HOLD,crossed,rearm,range,visible,active};
})(typeof window!=='undefined'?window:globalThis);
