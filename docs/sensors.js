'use strict';
const get=id=>document.getElementById(id),q=new URLSearchParams(location.search);
let db,p,k;
const phaseName=x=>x==='main'?'본실험':'기준 측정';
function choosePhase(){
 p=get('samplePhase').value;
 const found=Object.keys(db.tasks).filter(t=>db.datasets[p][t]);
 if(!found.includes(k))k=found.includes('Heat')?'Heat':found[0];
 get('sampleTask').innerHTML=found.map(t=>`<option value="${t}">${t} · ${db.tasks[t][1]}</option>`).join('');
 get('sampleTask').value=k;
 render();
}
function render(){
 k=get('sampleTask').value;
 const v=db.datasets[p][k],s=v.sensors;
 history.replaceState(null,'','?phase='+p+'&task='+k);
 const link=`./?phase=${p}&task=${k}&rep=1&arm=A#compare`;
 get('back').href=get('watch').href=link;
 get('sampleHead').innerHTML=`<h2>${v.id} · ${db.tasks[k][1]}</h2><p>${phaseName(p)} 첫 번째 조건 &nbsp; / &nbsp; ${v.turn}번째 모델 응답 직전 &nbsp; / &nbsp; ${v.row}행 · ${v.sim_s.toFixed(3)}초 &nbsp; / &nbsp; 원본 패킷 ${v.byte_count.toLocaleString('ko-KR')}바이트</p>`;
 for(const id of ['look_left','look_right','look_wrist','measure_depth','sense_heat'])get(id).src='signals/'+v.id+'/'+id+'.png';
 get('plane').textContent='눈금 평면 높이 '+s.look_left.grid_plane_z_mm+' mm';
 get('gap').textContent='손가락 사이 '+(v.proprio.gap_mm??v.proprio.finger_distance_mm)+' mm';
 const d=s.measure_depth.depth_mm_p5_50_95;
 get('depth').textContent=d?'중앙값 '+d[1]+' mm':'유효한 깊이 없음';
 get('degrees').textContent=s.sense_heat.min_max_uvC.map(a=>a[2].toFixed(1)).join(' ~ ')+' °C';
 get('age').textContent='최근 열화상 시점과의 차이 '+v.thermal_age_ms+' ms';
 const max=Math.max(...v.magnitudes.flat(),.00001);
 get('dots').innerHTML=v.magnitudes.map((forces,i)=>{
  const dots=forces.map((value,j)=>{
    const [x,y]=db.layout[j],u=Math.sqrt(value/max);
    return `<circle cx="${90+73*x}" cy="${109-94*y}" r="${2+5*u}" fill="${value>0?'#c4f291':'#58747b'}" opacity="${value>0 ? .6+.4*u : 1}"><title>${j+1}번 · ${value.toFixed(4)} N</title></circle>`;
  }).join('');
  return `<svg role="img" aria-label="${i?'오른쪽':'왼쪽'} 패드의 힘 분포" viewBox="0 0 180 237">${dots}<text x="90" y="227" font-size="13" fill="#ecf8f6" text-anchor="middle">${i?'오른쪽':'왼쪽'}</text></svg>`;
 }).join('');
 get('pad').textContent='왼쪽 '+v.resultants[0].toFixed(2)+' N · 오른쪽 '+v.resultants[1].toFixed(2)+' N';
 get('when').textContent=`이번 구간의 ${v.substep_count}개 표본 중 한쪽 합력이 가장 큰 시점(${v.substep_s.toFixed(3)}초)의 기록입니다.`;
 const peak=Math.max(...v.envelope);
 get('wave').innerHTML=`<svg role="img" aria-label="합성음 진폭의 구간 최대값" viewBox="0 0 480 148" preserveAspectRatio="none"><path d="M0 74H480" stroke="#9db6b8"/>${v.envelope.map((v,i)=>{const h=v/32768*70;return `<path d="M${4*i+2} ${74-h}v${2*h}" stroke="#137969" stroke-width="2.8"/>`}).join('')}</svg>`;
 get('listen').src='signals/'+v.id+'/listen.wav';
 get('peak').textContent='최대 진폭 '+peak.toLocaleString('ko-KR')+' · RMS '+s.listen.rms+(peak===0?' · 무음':'');
}
(async()=>{
 try{
   db=await(await fetch('signals/gallery.json')).json();
   p=Object.hasOwn(db.datasets,q.get('phase'))?q.get('phase'):db.datasets.main?'main':'calibration';
   k=q.get('task');
   get('samplePhase').innerHTML=Object.keys(db.datasets).map(x=>`<option value="${x}">${phaseName(x)}</option>`).join('');
   get('samplePhase').value=p;
   get('samplePhase').onchange=choosePhase;
   get('sampleTask').onchange=render;
   choosePhase();get('loading').hidden=true;get('observations').hidden=false;
 }catch(e){get('loading').textContent='관측 예시를 불러올 수 없습니다.';console.error(e)}
})();
