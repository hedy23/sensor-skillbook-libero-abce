"""One run-local Windows monitor. No network or changes to power policies."""
import ctypes, json, os, time, traceback
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import ttk
BASE=Path(__file__).resolve().parents[1]
WORK=BASE/'work'
WORK.mkdir(exist_ok=True)
def load(name,default):
    try: return json.loads((WORK/name).read_text(encoding='utf-8-sig'))
    except (OSError, ValueError): return default
def status_rate(k,n): return f'{100*k/n:.1f}%' if n else '—'
def inhibit(value):
    if os.name!='nt': return False
    return bool(ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | (1 if value else 0)))
def main():
    if os.name=='nt': ctypes.windll.user32.SetProcessDPIAware()
    w=tk.Tk()
    w.title('Sensor Skillbook  ·  A / B / C / E  |  본실험')
    w.configure(bg='#f4f7f9')
    w.geometry(f'{min(1500,w.winfo_screenwidth()-26)}x{min(795,w.winfo_screenheight()-80)}+9+14')
    w.minsize(980,565)
    def label(parent,txt,size=10,fg='#233844',weight='normal',**kw):
        return tk.Label(parent,text=txt,font=('Malgun Gothic',size,weight),fg=fg,bg=parent.cget('bg'),anchor='w',**kw)
    def block(parent,bg):
        return tk.Frame(parent,bg=bg)
    top=block(w,'#123342');top.pack(fill='x')
    titlebar=label(top,'',11,'#b6dedf','bold');titlebar.pack(side='left',padx=22,pady=12)
    state=label(top,'환경 준비',11,'#c4f3da','bold');state.pack(side='right',padx=22)
    shell=block(w,'#f4f7f9');shell.pack(fill='both',expand=True,padx=14,pady=(9,9))
    shell.rowconfigure(0,weight=1)
    shell.columnconfigure(0,weight=48,uniform='cols');shell.columnconfigure(1,weight=52,uniform='cols')
    main=block(shell,'#f4f7f9');main.grid(row=0,column=0,sticky='nsew',padx=(0,14))
    panel=block(shell,'#fff');panel.grid(row=0,column=1,sticky='nsew')
    atask=[
      ('Spatial','S1','탁자 중앙 그릇 옮기기'),('Spatial','S2','위 서랍 그릇 옮기기'),
      ('Object','O1','수프 캔 담기'),('Object','O2','크림치즈 담기'),
      ('Goal','G1','가운데 서랍 열기'),('Goal','G2','접시 밀기'),('Goal','G3','스토브 켜기'),('Goal','G4','와인병 거치하기'),
      ('LIBERO-90','K1','전자레인지 문 열기'),('LIBERO-90','K2','정리함에 책 넣기'),
      ('Long','L1','스토브 켜고 모카포트 올리기'),('Long','L2','그릇 넣고 서랍 닫기'),
      ('위치 대조','T1','앞 그릇 옮기기'),('위치 대조','T2','가운데 그릇 옮기기'),('위치 대조','T3','뒤 그릇 옮기기'),
      ('온도 대조','Heat','따뜻한 그릇 찾기'),('실험대','lab','시료 선택 및 가열 종료 판정'),('정밀 삽입','M3L','핀 끼우기')]
    table2={}
    for j,name in enumerate(['분류','과제 18개','완료','A','B','C','E']):
        panel.columnconfigure(j,weight=[15,44,12,8,8,8,8][j])
        c=label(panel,name,9,'#23434d','bold',padx=5,pady=4);c.configure(bg='#dde9ed')
        c.grid(row=0,column=j,sticky='nsew')
    for i,(cat,k,title) in enumerate(atask,1):
        panel.rowconfigure(i,weight=1)
        rr=[]
        for j,val in enumerate([cat,k+'   '+title,'0/40','—','—','—','—']):
            c=label(panel,val,9,'#0e6a63' if j==0 else '#1a3747','bold' if j==0 else 'normal',padx=4)
            c.configure(bg='#ffffff' if i%2 else '#f0f5f7')
            c.grid(row=i,column=j,sticky='nsew')
            rr.append(c)
        table2[k]=rr
    foot=label(panel,'',9,'#415e71',padx=5,pady=5);foot.grid(row=19,column=0,columnspan=7,sticky='ew')
    cards=block(main,'#f4f7f9');cards.pack(fill='x')
    nums=[];titles=[]
    for i,t in enumerate(['완료 / 계획','1.25배 이내 성공률','1.5배 이내 최종 성공률']):
        cards.columnconfigure(i,weight=1,uniform='g')
        box=block(cards,'#ffffff');box.grid(row=0,column=i,sticky='nsew',padx=(0,8 if i<2 else 0))
        txt=label(box,t,10,'#466271');txt.pack(fill='x',padx=13,pady=(9,0));titles.append(txt)
        n=label(box,'—',19,'#116659','bold');n.pack(fill='x',padx=13,pady=(0,7));nums.append(n)
    st=ttk.Style(w);st.theme_use('clam')
    st.configure('Q.Horizontal.TProgressbar',background='#118577',troughcolor='#dce5e9',borderwidth=0)
    bar=ttk.Progressbar(main,style='Q.Horizontal.TProgressbar',maximum=720);bar.pack(fill='x',pady=(13,10))
    detail=label(main,'',11,'#163543','bold',wraplength=720,justify='left');detail.pack(fill='x')
    active=label(main,'',10,'#466271',wraplength=720,justify='left');active.pack(fill='x',pady=(0,9))
    table=block(main,'#ffffff');table.pack(fill='x')
    cells=[];heads=[]
    for j,name in enumerate(('방식','완료','0.8배','1.0배','1.25배','1.5배')):
        table.columnconfigure(j,weight=2 if j else 1)
        v=label(table,name,10,'#425b68','bold',padx=9,pady=6)
        v.configure(bg='#dde9ed');v.grid(row=0,column=j,sticky='ew');heads.append(v)
    for i,arm in enumerate('ABCE'):
        r=[]
        for j in range(6):
            c=label(table,(arm if not j else '—'),10,'#136554' if j in (0,4) else '#1a3747','bold' if j in (0,4) else 'normal',padx=9,pady=6)
            c.configure(bg='#ffffff' if not i%2 else '#ebf2f5');c.grid(row=i+1,column=j,sticky='ew')
            r.append(c)
        cells.append(r)
    label(main,'각 칸은 성공 횟수와 성공률입니다. 완료한 시행만 분모에 포함합니다.',9,'#516876').pack(fill='x',pady=(8,2))
    last=label(main,'',9,'#4b6472',wraplength=730,justify='left');last.pack(fill='x',pady=(3,1))
    label(main,'A  전체 자동 수신     B  고정 4종     C  개별 요청     E  동작 후 선택',9,'#126650','bold',wraplength=460,justify='left').pack(fill='x',pady=(6,1))
    cache=label(main,'',9,'#255c80','bold',wraplength=700,justify='left');cache.pack(fill='x',pady=(7,1))
    main.bind('<Configure>',lambda event:[v.configure(wraplength=max(310,event.width-15)) for v in (detail,active,last,cache)])
    note=label(main,'',9,'#22664f');note.pack(side='bottom',fill='x',pady=4)
    stamp=time.time()
    def tick():
        try:
            s=load('status.json',{});run=load('counts.json',{})
            rows=run.get('by_arm',{})
            n=sum(x['n'] for x in rows.values())
            state_key=s.get('state','setup')
            on=state_key not in ('done','blocked','stopped','paused') and time.time()-stamp < 86400
            ok=inhibit(on)
            state.configure(text=dict(setup='환경 준비',running='측정 중',packing='기록 검증 및 공개',done='완료',blocked='중단',paused='일시 중지',stopped='종료').get(state_key,state_key))
            pilot=run.get('phase','calibration')=='calibration'
            limit=216 if pilot else 720
            titlebar.configure(text='SENSOR SKILLBOOK    /    '+('1단계  기준 측정    ·    이후 본실험 720회' if pilot else '2단계  본실험    ·    기준 측정 216회 완료'))
            foot.configure(text='방식별 성공 / 완료   ·   과제마다 3회씩   ·   본실험 통계와 분리' if pilot else '방식별 1.5배 이내 성공 / 완료   ·   과제마다 10회씩')
            nums[0].configure(text=f'{n} / {limit}');bar['maximum']=limit;bar['value']=n
            titles[1].configure(text='기준 확정 가능 과제' if pilot else '1.25배 이내 성공률')
            titles[2].configure(text='기준 측정 성공률' if pilot else '1.5배 이내 최종 성공률')
            for j,v in enumerate((['성공','실패','성공률','평균 동작'] if pilot else ['0.8배','1.0배','1.25배','1.5배']),2):heads[j].configure(text=v)
            for h,ix in enumerate((2,3),1):
                k=sum(x['wins'][ix] for x in rows.values())
                nums[h].configure(text=f'{status_rate(k,n)}  ·  {k}회' if n else '—')
            if pilot:nums[1].configure(text=f"{sum(sum(z['n'] for z in rr.values())==12 for rr in run.get('tasks',{}).values())} / 18")
            detail.configure(text=s.get('detail','준비 중'))
            active.configure(text=run.get('active','') or s.get('active',''))
            for k,rr in table2.items():
                scores=run.get('tasks',{}).get(k,{})
                rr[2].configure(text=f"{sum(r['n'] for r in scores.values())}/{12 if pilot else 40}")
                for j,a in enumerate('ABCE',3):
                    rec=scores.get(a)
                    rr[j].configure(text=f"{rec['wins'][-1]}/{rec['n']}" if rec else '—')
                if k in run.get('live',[]): 
                    for c in rr:c.configure(bg='#ccefe3')
                else:
                    for c in rr:c.configure(bg='#ffffff' if list(table2).index(k)%2==0 else '#f0f5f7')
            last.configure(text=run.get('last','과제 18개   ×   관측 방식 4개   ×   시작 조건 3개'))
            inp=run.get('input_tokens',0);hit=run.get('cached_input_tokens',0)
            cache.configure(text=(f"입력 토큰 캐시 적중  {hit/inp:.1%}   ·   {hit:,} / {inp:,}   ·   응답 {run.get('calls',0):,}건" if inp else "입력 토큰 캐시 적중   —   첫 응답 대기"))
            for i,a in enumerate('ABCE'):
                row=rows.get(a,{'n':0,'wins':[0]*4});m=row['n']
                cells[i][1].configure(text=f'{m} / {limit//4}')
                if pilot:
                    ok_n=row['wins'][-1]
                    for j,v in enumerate([str(ok_n),str(m-ok_n),status_rate(ok_n,m),f"{row.get('steps',0)/max(m,1):.1f}"],2):cells[i][j].configure(text=v if m else '—')
                    continue
                for j,v in enumerate(row['wins']):
                    cells[i][j+2].configure(text=f'{v}  ·  {status_rate(v,m)}' if m else '—')
            note.configure(text=('자동 절전 방지 중 · 화면 꺼짐 허용' if on and ok else '전원 설정 유지')+'     /     '+datetime.now().strftime('%m.%d  %H:%M:%S'))
            (WORK/'monitor18.json').write_text(json.dumps({'pid':os.getpid(),'awake_request':on and ok,'time':time.time(),'n':n,'tasks':len(atask),'geometry':w.winfo_geometry(),'required':[w.winfo_reqwidth(),w.winfo_reqheight()]}),encoding='utf-8')
        except Exception:
            (WORK/'monitor-error.log').write_text(traceback.format_exc(),encoding='utf-8')
        w.after(3000,tick)
    def close():
        if load('status.json',{}).get('state','setup') in ('setup','running','packing'):w.iconify()
        else:w.destroy()
    w.protocol('WM_DELETE_WINDOW',close)
    tick()
    try:w.mainloop()
    finally:inhibit(False)
if __name__=='__main__':main()
