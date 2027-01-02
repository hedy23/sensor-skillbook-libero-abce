'use strict';
const $ = id => document.getElementById(id);
const ABCE = [...'ABCE'];
const base = 'https://github.com/hedy23/sensor-skillbook-libero-abce';
const labels={A:'전체 자동',B:'고정 4종',C:'개별 요청',E:'동작 후 선택'};
const palette={A:'#126a78',B:'#4965a1',C:'#825495',E:'#09755b'};
const channels={look_left:'외부 1',look_right:'외부 2',look_wrist:'손목',measure_depth:'깊이',sense_heat:'열화상',feel_contact:'촉각',listen:'소리'};
const goals={
 S1:'탁자 중앙의 검은 그릇을 접시로 옮기기',S2:'위 서랍에서 검은 그릇을 집어 접시에 놓기',
 O1:'수프 캔을 바구니에 넣기',O2:'크림치즈를 바구니에 넣기',G1:'가운데 서랍 열기',G2:'접시를 스토브 앞으로 밀기',
 G3:'스토브 켜기',G4:'와인병을 랙에 놓기',K1:'전자레인지 문 열기',K2:'책을 정리함 앞칸에 넣기',
 L1:'스토브를 켜고 모카포트 올리기',L2:'그릇을 아래 서랍에 넣고 닫기',
 T1:'앞쪽 검은 그릇을 접시로 옮기기',T2:'가운데 검은 그릇을 접시로 옮기기',T3:'뒤쪽 검은 그릇을 접시로 옮기기',
 Heat:'가장 따뜻한 검은 그릇을 접시에 놓기',lab:'22°C에 가장 가까운 시료를 장착하고 가열 종료 회차 판정하기',M3L:'잡고 있는 핀을 구멍에 끼우기'
};
const fmt=(v,n=0)=>v==null?'—':Number(v).toLocaleString('ko-KR',{minimumFractionDigits:n,maximumFractionDigits:n});
const pct=(v,n=1)=>v==null?'—':fmt(v,n)+'%';
const delta=x=>(x>0?'+':'')+fmt(x,1);
const actionText={observe:'관측 요청',move:'움직이기',finish:'완료 선언',give_up:'포기',invalid:'명령 오류'};
const sensorText=xs=>xs.length?xs.map(k=>channels[k]).join(' · '):'추가 센서 없음';
const chip=a=>`<span class="chip" style="--arm:${palette[a]}">${a}</span>`;
const btn=(v,name,selected,disabled=false)=>`<button type="button" data-value="${v}" aria-pressed="${selected}" ${disabled?'disabled':''}>${name}</button>`;
const option=(v,label,selected=false,disabled=false)=>`<option value="${v}" ${selected?'selected':''} ${disabled?'disabled':''}>${label}</option>`;
const params=new URLSearchParams(location.search);
const reduced=matchMedia('(prefers-reduced-motion: reduce)').matches;
let db,data,sum,phase,main,ix=2,task,rep=1,arm='A',current={},category='all',maxRow=1,tick=0,dt=.05,trace=null,fetchNo=0;
let playing=false,startTime=0,startRow=0,anim=0,focusTurn=-1,priorTurn=-1;
function heading(){
  return main?'본실험':'기준 측정';
}
function validTasks(){return Object.keys(db.tasks).filter(k=>data.runs.some(x=>x.task===k))}
function reps(k){return [...new Set(data.runs.filter(x=>x.task===k).map(x=>x.rep))].sort((a,b)=>a-b)}
function filterScene(){return data.runs.filter(x=>x.task===task&&x.rep===rep)}
function jump(id){
   document.getElementById(id).scrollIntoView({behavior:reduced?'instant':'smooth',block:'start'});
}
function syncUrl(fragment=location.hash){
 const q=new URLSearchParams({phase,task,rep,arm});
 if(main)q.set('limit',db.multipliers[ix]);
 history.replaceState(null,'',location.pathname+'?'+q.toString()+fragment);
}
function setPhase(key){
 stop();phase=key;main=key==='main';data=db.datasets[key];sum=data.summary;
 if(!validTasks().includes(task))task=validTasks().includes('T3')?'T3':validTasks()[0];
 if(!reps(task).includes(rep))rep=reps(task)[0];
 category='all';
 $('phases').innerHTML=['calibration','main'].map(k=>btn(k,(k==='main'?'본실험':'기준 측정')+' '+(k==='main'?'720':'216')+'회',key===k,!db.datasets[k])).join('');
 $('note').textContent=(sum.complete?'전체 결과':'중간 집계')+'  ·  '+sum.observed+' / '+sum.expected+'회 검산 완료'+(main?'  ·  기준 측정은 제외':'  ·  본실험과 별도 표본');
 $('cover').src='films/'+(data.runs.find(r=>r.task==='Heat'&&r.arm==='A')||data.runs.find(r=>r.task==='T3'&&r.arm==='A')||data.runs[0]).id+'.mp4';
 const frame=data.runs.find(r=>$('cover').getAttribute('src')==='films/'+r.id+'.mp4');
 $('sceneTag').textContent=frame.id+'  /  '+heading();
 $('coverLabel').textContent=goals[frame.task];
 $('coverRight').textContent=frame.n+'동작';
 if(!reduced)$('cover').play().catch(()=>{});
 $('category').innerHTML=option('all','전체 과제')+[...new Set(Object.values(db.tasks).map(t=>t[0]))].map(c=>option(c,c)).join('');
 showResults();costs();loadScene();resources();
}
function showResults(){
 const j=main?ix:3,k=sum.all.wins[j];
 $('resultTitle').textContent=main?'한도 안에서 과제를 마친 비율':'과제별 기준을 정하기 위한 측정';
 $('budgets').hidden=!main;
 $('budgets').style.display=main?'inline-flex':'none';
 $('budgets').innerHTML=db.multipliers.map((x,i)=>btn(i,x+'배',i===ix)).join('');
 $('budgetNote').textContent=main?'과제별 1배 기준은 기준 측정에서 성공한 시행의 동작 수 중앙값입니다. 성공이 없으면 외부 참조 중앙값을 씁니다. A·B·C·E 모두 과제별로 같은 한도를 적용합니다.':'과제당 세 가지 시작 조건을 네 방식으로 수행합니다. 이 단계에서는 한 가지 상한만 두고, 성공한 시행의 동작 수로 본실험의 공통 한도를 정합니다.';
 $('scoreLabel').textContent=main?db.multipliers[ix]+'배 이내 성공률':'기준 측정 성공률';
 $('rate').textContent=pct(sum.all.rates[j]);
 $('winCount').textContent=fmt(sum.observed)+'회 중 '+fmt(k)+'회 성공';
 $('counts').innerHTML=`완료된 네 방식 묶음 ${sum.matched}개<br>실제 제어 명령 ${fmt(sum.total_steps)}행<br>모델 응답 ${fmt(sum.all.calls)}건`;
 $('arms').innerHTML=ABCE.map(a=>{
    const z=sum.by_arm[a],v=z.rates[j];
    return `<div class="armRow" style="--arm:${palette[a]}"><div>${chip(a)}${labels[a]}</div><div class="rail"><i style="width:${v||0}%"></i></div><div class="outcome"><b>${pct(v)}</b><small>${z.wins[j]} / ${z.n}회</small></div></div>`;
 }).join('');
 $('primaryNote').textContent=main?'1.25배가 주 비교 조건입니다. 최대 1.5배까지 한 번 실행한 기록을 네 구간으로 나누어 평가했습니다. 한도를 바꿔도 영상, 호출 수, 토큰은 그대로입니다.':'기준 측정 상한은 외부 시연 중앙값의 2배와 시뮬레이터 한도의 ⅔ 중 작은 값입니다. 이 결과를 본실험 성공률에 더하지 않습니다.';
 $('pairPanel').hidden=!main||!sum.complete;
 if(main&&sum.complete){
  const comparisons=sum.pairs.filter(x=>x.multiplier===db.multipliers[ix]);
  $('pairResults').innerHTML=`<div class="tableWrap"><table><thead><tr><th>비교</th><th>왼쪽만 성공</th><th>오른쪽만 성공</th><th>모두 성공</th><th>모두 실패</th><th>차이 (%p)</th><th>95% 구간</th>${ix===2?'<th>Holm 보정 p</th>':''}</tr></thead><tbody>${comparisons.map(r=>`<tr><td>${r.left} − ${r.right}</td><td>${r.left_only}</td><td>${r.right_only}</td><td>${r.both}</td><td>${r.neither}</td><td>${delta(r.difference_pp)}</td><td>${delta(r.ci_low)} ~ ${delta(r.ci_high)}</td>${ix===2?'<td>'+(r.p_holm<.001?'&lt;0.001':fmt(r.p_holm,3))+'</td>':''}</tr>`).join('')}</tbody></table></div><p class="dim">같은 시작 조건 180쌍에서 왼쪽 성공률과 오른쪽 성공률의 차이를 구했습니다. 배치를 공유한 조건은 묶어서 재표집했습니다. 주 비교 6쌍에만 다중 비교 보정을 했습니다.</p>`;
 }
 $('taskIntro').textContent=main?'각 칸은 선택한 한도 이내의 성공 횟수와 완료 횟수입니다. 1배 기준에 선택한 배수를 곱한 뒤 소수점을 올립니다.':'각 칸은 현재까지의 성공 횟수와 완료 횟수입니다. 과제마다 각 방식이 세 번씩 실행됩니다.';
 $('taskInfo').textContent=main?'† 기준 측정에서 성공이 1~2건인 과제입니다. ‡ 성공이 없어 조원 키트의 외부 참조 길이를 사용한 과제입니다.':sum.complete?'상한은 기준 측정에만 적용됩니다. 본실험에 사용할 1배 기준은 성공한 시행의 동작 수 중앙값입니다. ‡는 성공이 없어 외부 참조 중앙값을 쓴 경우입니다.':'여기 표시된 상한은 기준 측정에만 적용합니다. 실제 본실험의 1배 값은 216회를 마친 후 고정합니다.';
 matrix();captions();
}
function matrix(){
 const j=main?ix:3;
 $('matrixHead').innerHTML=`<tr><th>분류</th><th>과제</th>${main||sum.complete?'<th>1배 기준</th>':''}<th>${main?db.multipliers[ix]+'배 한도':'상한'}</th>${ABCE.map(a=>'<th>'+a+'</th>').join('')}</tr>`;
 $('matrix').innerHTML=Object.keys(db.tasks).filter(k=>category==='all'||db.tasks[k][0]===category).map(k=>{
   const z=data.config[k],eligible=validTasks().includes(k),ref=main?z:sum.budgets.find(r=>r.task===k);
   const flag=ref?.basis==='external'||ref?.source==='external'?' ‡':(main&&ref?.few_successes?' †':'');
   return `<tr class="${task===k?'picked':''}"><td>${db.tasks[k][0]}</td><td><button class="tasklink" data-value="${k}" ${eligible?'':'disabled'}><b>${k}</b>${z.ko}</button></td>${ref?`<td>${ref.median}${flag}</td>`:''}<td>${z.caps[j]}회</td>${ABCE.map(a=>{const t=sum.tasks[k][a],v=t.n?t.wins[j]/t.n:null;return `<td><span class="cell" style="background:rgba(13,117,96,${v==null?0:.055+.24*v})" title="${a} · ${pct(t.rates[j])}">${t.n?t.wins[j]+' / '+t.n:'—'}</span></td>`}).join('')}</tr>`;
 }).join('');
}
function captions(){
 const j=main?ix:3,z=data.config[task];
 if(trace&&trace.id===current[arm]?.id)verdict();
 $('videoHint').textContent=goals[task]+'  ·  '+(main?db.multipliers[ix]+'배 한도 ':'기준 측정 상한 ')+z.caps[j]+'동작';
 for(const a of ABCE){
    const r=current[a],el=$('cap'+a);
    if(!r||!el)continue;
    const result=r.wins[j]?'성공':r.success?'한도 초과':'실패';
    el.innerHTML=`<span>${r.n}동작 · ${r.turns}응답</span><span class="tag ${r.wins[j]?'ok':'no'}">${result}</span>`;
 }
 const stopAt=z.caps[j];
 $('cut').hidden=stopAt>=maxRow;$('cut').style.left=Math.min(100,100*stopAt/maxRow)+'%';
 $('clockHint').textContent='1동작 = '+Math.round(z.dt*1000)+'ms   ·   '+(stopAt<maxRow?'주황선은 선택한 동작 한도입니다.':'동작 막대는 가장 긴 실행의 종료 시점까지 표시합니다.');
}
function loadScene(){
 stop();tick=0;focusTurn=-1;priorTurn=-1;
 $('status').textContent='';
 const available=reps(task);if(!available.includes(rep))rep=available[0];
 $('example').href='sensors.html?phase='+phase+'&task='+task;
 $('example').hidden=!data.runs.some(r=>r.task===task&&r.rep===1&&r.arm==='A');
 $('sceneTask').innerHTML=Object.entries(db.tasks).map(([k,t])=>option(k,k+' · '+t[1],task===k,!validTasks().includes(k))).join('');
 $('rep').innerHTML=available.map(v=>option(v,String(v).padStart(2,'0'),v===rep)).join('');
 $('previous').disabled=$('next').disabled=available.length<2;
 current=Object.fromEntries(filterScene().map(r=>[r.arm,r]));
 if(!current[arm])arm=Object.keys(current)[0];
 maxRow=Math.max(1,...Object.values(current).map(r=>r.n));dt=data.config[task].dt;
 $('time').max=maxRow;$('time').value=0;
 $('players').innerHTML=ABCE.map(a=>{
   let r=current[a];
   return `<button class="player" data-value="${a}" aria-label="${a} ${labels[a]} 상세 기록" aria-pressed="${a===arm}" ${!r?'disabled':''}><span class="armKey">${chip(a)}${labels[a]}</span>${r?`<video id="film${a}" muted playsinline preload="auto" src="films/${r.id}.mp4"></video>`:'<span class="missing">미집계</span>'}<span class="vCaption" id="cap${a}"></span></button>`;
 }).join('');
 for(const el of $('players').querySelectorAll('video')){
   el.muted=true;
   el.addEventListener('loadedmetadata',()=>{if(el.isConnected)jumpFilm(el,tick)});
   el.addEventListener('error',()=>{if(el.isConnected)$('status').textContent='영상 연결을 확인해 주세요.'});
 }
 captions();matrix();setArm(arm);seek(0);
}
function jumpFilm(el,v){
 const r=current[el.id.slice(-1)];
 if(!r||el.readyState===0)return;
 const end=Math.ceil(r.n/r.stride)*dt*r.stride;
 const seconds=v>=r.n?end:Math.floor(v/r.stride)*dt*r.stride;
 if(Math.abs(el.currentTime-seconds)>.006)el.currentTime=Math.min(el.duration-.01,seconds+.001);
}
function seek(pos,keepFocus=false){
 tick=Math.max(0,Math.min(maxRow,Math.round(pos)));
 if(!keepFocus)focusTurn=-1;
 $('time').value=tick;
 $('readout').textContent=tick+' / '+maxRow+'행';
 for(const el of $('players').querySelectorAll('video'))jumpFilm(el,tick);
 refreshDetail();
}
function stop(){playing=false;cancelAnimationFrame(anim);$('play').textContent='함께 재생'}
function start(){
 if(playing){stop();return}
 if(tick===maxRow)seek(0);
 startTime=performance.now();startRow=tick;playing=true;
 $('play').textContent='일시 정지';
 function run(now){
   if(!playing)return;
   const newRow=Math.floor((now-startTime)/1000/dt*Number($('speed').value))+startRow;
   if(newRow!==tick)seek(newRow);
   if(tick>=maxRow)stop();else anim=requestAnimationFrame(run);
 }
 anim=requestAnimationFrame(run);
}
async function setArm(a){
 if(!current[a])return;
 $('verdict').hidden=true;
 arm=a;syncUrl();focusTurn=-1;priorTurn=-1;
 const r=current[arm],id=++fetchNo;
 $('selectArm').innerHTML=ABCE.map(b=>btn(b,b,a===b,!current[b])).join('');
 for(const q of $('players').querySelectorAll('button'))q.setAttribute('aria-pressed',String(q.dataset.value===a));
 $('traceTitle').textContent=r.id+' · '+labels[a];
 $('stats').innerHTML=[['동작',r.n+'회'],['모델 응답',r.turns+'회'],['개별 관측',r.observe+'회'],['센서 원본',fmt(r.raw_bytes/1e6,2)+' MB'],['캐시 적중',pct(r.hit_pct)]].map(([k,v])=>`<div><span>${k}</span><b>${v}</b></div>`).join('');
 trace=null;$('events').replaceChildren();$('instruction').textContent='기록을 여는 중';$('graph').replaceChildren();$('detail').replaceChildren();
 try{
   const res=await fetch('traces/'+r.id+'.json');
   if(!res.ok)throw new Error(String(res.status));
   const t=await res.json();
   if(id!==fetchNo)return;
   if(t.id!==r.id)throw new Error('trace');
   trace=t;$('instruction').textContent=t.instruction;
   $('events').innerHTML=t.steps.map(s=>`<tr id="ev${s.i}"><td><button data-value="${s.i}">${s.i} ↗</button></td><td>${s.n}</td><td>${s.error?'명령 오류':actionText[s.op]}</td><td>${s.length}행</td><td>${sensorText(s.sensors)}</td><td>${fmt(s.input)}</td><td>${fmt(s.hit)}</td><td>${fmt(s.wall,1)}</td></tr>`).join('');
   graph();refreshDetail();verdict();
 }catch(e){if(id===fetchNo)$('instruction').textContent='이 시행의 상세 기록을 열 수 없습니다. 원본 ZIP에서도 확인할 수 있습니다.'}
}
function verdict(){
 const box=$('verdict'),r=current[arm],limit=r.caps[main?ix:3],s=trace.judge;
 const line=(tag,message)=>{const el=document.createElement(tag);el.textContent=message;box.append(el)};
 box.replaceChildren();box.hidden=false;
 const decision=r.success?(r.n<=limit?'한도 안에서 성공':'성공한 시점이 선택한 한도를 넘었습니다'):(r.stop==='give_up'?'모델이 포기를 선택했습니다':r.stop==='five_consecutive_invalid'?'명령 오류가 다섯 번 이어져 종료했습니다':'완료를 선언했지만 최종 판정을 통과하지 못했습니다');
 line('b',decision+'  ·  '+r.n+'동작 / '+limit+'동작');
 const shown=trace.steps.flatMap(t=>t.sensors);
 const packets=Object.values(r.signals).reduce((a,b)=>a+b,0);
 line('div','시뮬레이터가 전달한 센서 기록 '+fmt(packets)+'건  ·  모델에 새로 제시한 기록 '+fmt(shown.length)+'건 ('+new Set(shown).size+'종)');
 if(r.task==='lab'&&s.actual_doses!=null){
   const last=trace.steps.at(-1);
   const estimate=last.op==='finish'&&last.estimate!=null?last.estimate+'회':'미보고';
   line('div','가열 종료 보고 '+estimate+' ('+(s.exact?'일치':'불일치')+')  ·  유효 누름 '+s.actual_doses+'회  ·  무효 누름 '+s.invalid_presses+'회');
   line('div','확인 누름과 종료 보고 '+(s.endpoint_ok?'충족':'미충족')+'  ·  200ms 평균 힘의 최댓값 '+fmt(s.peak_200ms_N,3)+' N ('+(s.sustained_ok?'12 N 이하':'12 N 초과')+')');
   line('small','힘 기준은 키트가 계산한 수직 하중의 이동평균입니다. 아래의 순간 합력 그래프와 구분해 주세요. 최종 판정은 시료 선택, 장착, 잠금과 버튼 상태도 확인합니다.');
 }
}
function graph(){
 const force=trace.pad_N;const span=Math.max(...force.flat(),1),last=Math.max(1,force.length-1);
 const paths=[0,1].map((i)=>force.map((p,j)=>(j===0?'M':'L')+(600*j/last).toFixed(1)+' '+(127-104*p[i]/span).toFixed(1)).join(' '));
 $('graph').innerHTML=`<svg viewBox="0 0 600 150" preserveAspectRatio="none" aria-label="제어 행별 양쪽 손끝의 합력 기록" role="img">
 <path d="M0 23H600 M0 75H600 M0 127H600" stroke="#c0cdcb" fill="none" stroke-dasharray="4 4"/>
 <text x="0" y="15" fill="#45605c" font-size="13">${fmt(span,1)} N</text><text x="0" y="145" fill="#45605c" font-size="13">0</text><text x="600" y="145" text-anchor="end" fill="#45605c" font-size="13">${force.length-1}행</text>
 <path d="${paths[0]}" stroke="#0c7c69" stroke-width="2" fill="none" vector-effect="non-scaling-stroke"/><path d="${paths[1]}" stroke="#7557b1" stroke-width="2" fill="none" vector-effect="non-scaling-stroke"/>
 <path d="M0 0V131" stroke="#bf660b" stroke-width="2" id="cursor"/></svg>`;
}
function refreshDetail(){
 if(!trace)return;
 const r=current[arm],n=Math.min(tick,r.n);
 $('cursor').setAttribute('transform','translate('+600*n/Math.max(r.n,1)+' 0)');
 let s=focusTurn>=0?trace.steps[focusTurn]:trace.steps[0];
 if(focusTurn<0)for(const t of trace.steps){if(t.n>n)break;s=t}
 if(priorTurn===s.i)return;
 if(priorTurn>0)$('ev'+priorTurn)?.classList.remove('selected');
 $('ev'+s.i)?.classList.add('selected');priorTurn=s.i;
 const row=(k,x)=>`<dt>${k}</dt><dd>${x}</dd>`;
 const details=[row('관측 시점',s.n+'행'),row('본 센서',sensorText(s.sensors)),row('그립 위치',s.xyz.map(z=>fmt(z,1)).join(', ')+' mm')];
 if(s.target)details.push(row('목표 위치',s.target.map(z=>fmt(z,1)).join(', ')+' mm'));
 if(s.request.length)details.push(row('요청 센서',sensorText(s.request)));
 if(s.peak)details.push(row('감지한 힘',s.peak.map(z=>fmt(z,1)).join(' · ')+' N'));
 if(s.degrees)details.push(row('열화상 범위',s.degrees.map(z=>fmt(z,1)).join(' ~ ')+' °C'));
 if(s.estimate!=null)details.push(row('종료 추정',s.estimate+'회'));
 details.push(row('모델 응답',fmt(s.wall,2)+'초'));
 $('detail').innerHTML=`<strong>${s.i}번째 응답 · ${s.error?'명령 오류':actionText[s.op]} ${s.length?' '+s.length+'행':''}</strong><dl>${details.join('')}</dl>`;
}
function costs(){
 $('costTable').innerHTML=ABCE.map(a=>{
  const r=sum.by_arm[a];
  return `<tr><td><span class="armKey">${chip(a)} ${labels[a]}</span></td><td>${fmt(r.mean_steps,1)}</td><td>${fmt(r.mean_turns,1)}</td><td>${fmt(r.mean_observe,1)}</td><td>${fmt(r.mean_raw_mb,2)} MB</td><td>${fmt(r.mean_input)}</td><td>${fmt(r.mean_output)}</td><td>${fmt(r.mean_model_s,1)}초</td></tr>`;
 }).join('');
 $('cacheText').textContent=`모델 응답 ${fmt(sum.all.calls)}건에서 입력 ${fmt(sum.all.input)}토큰 중 ${fmt(sum.all.cached)}토큰(${pct(sum.all.cache_rate)})이 캐시에 적중했습니다.`;
 $('cacheChart').innerHTML=ABCE.map(a=>{
    const z=sum.by_arm[a];
    return `<div class="cacheRow"><b>${a}</b><div class="rail"><i style="width:${z.cache_rate||0}%"></i></div><span>${pct(z.cache_rate)}</span></div>`;
 }).join('');
 price();
}
function price(){
 const v=Number($('price').value);
 $('priceOut').textContent=v+' / 100';
 $('savings').textContent='입력 비용 '+pct(sum.all.cache_rate*(1-v/100))+' 감소';
}
function resources(){
 const paths=[['시행별 요약','episodes.csv'],['모델 호출 기록','calls.csv'],['실제 제어 명령','native_actions.csv'],['과제별 성적','task_summary.csv'],['캐시 통계','cache.csv'],['검산 보고서','audit.json']];
 if(sum.complete)paths.push(['방식별 성적','arm_summary.csv'],...(main?[['짝비교','paired.csv'],['동일 장면별 성패','paired_scenes.csv'],['과제 제외 분석','sensitivity.csv']]:[['1배 기준과 한도','budgets.csv']]),['종료 유형과 관측 수','outcomes.csv'],['센서별 수신과 입력','sensor_use.csv'],['실험대 판정 조건','lab.csv'],['영상 검증 목록','media.csv'],['원본 ZIP 목록과 해시','archives.csv']);
 if(sum.complete)paths.push(['실험대 힘 초과 시점','lab_force.csv']);
 if(main&&sum.complete)paths.push(['48응답 전후의 동작과 관측','response48.csv'],['48응답 초과 시행 집계','response48_by_arm.csv']);
 if(main&&sum.complete&&sum.restarts)paths.push(['대화 복구 시점','reconnections.csv'],['복구가 없던 장면 비교','uninterrupted_scenes.csv']);
 const links=paths.map(([label,path])=>[heading()+' · '+label,'tables/'+phase+'/'+path,true]);
 links.push(['실험 방법과 재현 절차',base+'/blob/main/METHODS.md'],['짝비교와 해석 범위',base+'/blob/main/ANALYSIS.md'],['공개 자료 읽는 법',base+'/blob/main/DATA.md'],['판정과 실행 코드',base+'/tree/main/report'],[heading()+' 원본 데이터와 영상',base+'/releases/tag/'+(main?'v1.0':'v0.1-calibration')]);
 $('downloads').innerHTML=links.map(([k,url,dl])=>`<a href="${url}" ${dl?'download':''}>${k}<span>${dl?'↓':'↗'}</span></a>`).join('');
}
function turnRep(dir){
 const vals=reps(task);rep=vals[(vals.indexOf(rep)+dir+vals.length)%vals.length];loadScene();
}
function delegate(id,fn){$(id).addEventListener('click',e=>{const b=e.target.closest('button[data-value]');if(b&&!b.disabled)fn(b.dataset.value)})}
function bind(){
 delegate('phases',setPhase);delegate('budgets',v=>{ix=Number(v);showResults();syncUrl()});
 delegate('selectArm',setArm);delegate('players',setArm);
 delegate('matrix',k=>{task=k;rep=reps(k)[0];loadScene();syncUrl('#compare');jump('compare')});
 delegate('events',v=>{if(!trace)return;stop();focusTurn=Number(v)-1;seek(trace.steps[focusTurn].n,true);$('traceTitle').scrollIntoView({block:'start'})});
 $('category').onchange=e=>{category=e.target.value;matrix()};
 $('sceneTask').onchange=e=>{task=e.target.value;rep=reps(task)[0];category='all';$('category').value='all';loadScene()};
 $('rep').onchange=e=>{rep=Number(e.target.value);loadScene()};
 $('previous').onclick=()=>turnRep(-1);$('next').onclick=()=>turnRep(1);
 $('time').oninput=e=>{stop();seek(Number(e.target.value))};
 $('play').onclick=start;$('reset').onclick=()=>{stop();seek(0)};
 $('speed').onchange=()=>{if(playing){startTime=performance.now();startRow=tick}};
 $('price').oninput=price;
 $('graph').onclick=e=>{if(!trace)return;stop();const o=$('graph').getBoundingClientRect();seek((e.clientX-o.x)/o.width*current[arm].n)};
 $('coverPlay').onclick=()=>{const v=$('cover');if(v.paused)v.play().catch(()=>{$('coverPlay').textContent='▶'});else v.pause()};
 for(const event of ['play','pause'])$('cover').addEventListener(event,()=>{
   const paused=$('cover').paused;$('coverPlay').textContent=paused?'▶':'Ⅱ';
   $('coverPlay').setAttribute('aria-label',paused?'시범 영상 재생':'시범 영상 일시 정지');
 });
 $('share').onclick=async()=>{
    syncUrl('#compare');
    try{await navigator.clipboard.writeText(location.href);$('status').textContent='장면 링크를 복사했습니다.'}
    catch{$('status').textContent=location.href}
 };
 document.addEventListener('visibilitychange',()=>{if(document.hidden)stop()});
}
async function boot(){
 try{
   const res=await fetch('study.json',{cache:'no-cache'});
   if(!res.ok)throw new Error('study.json');
   db=await res.json();
   const key=params.get('phase');
   task=params.get('task');rep=Number(params.get('rep'))||1;arm=ABCE.includes(params.get('arm'))?params.get('arm'):'A';
   const i=db.multipliers.indexOf(params.get('limit'));if(i>=0)ix=i;
   bind();
   $('loading').hidden=true;$('content').hidden=false;
   setPhase(Object.hasOwn(db.datasets,key)?key:(db.datasets.main?'main':'calibration'));
   if(['#compare','#tasks','#cost','#summary','#resources'].includes(location.hash)){
      requestAnimationFrame(()=>$(location.hash.slice(1)).scrollIntoView({block:'start',behavior:'instant'}));
   }
 }catch(e){
   $('content').hidden=true;$('loading').hidden=false;
   $('loading').textContent='기록을 불러오지 못했습니다. GitHub Pages 또는 로컬 HTTP 서버에서 페이지를 열어 주세요.';
   console.error(e);
 }
}
boot();
