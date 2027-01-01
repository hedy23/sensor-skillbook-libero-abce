"""Render static SVG figures from the complete, verified site tables."""
from html import escape
from check_public import SITE,obj,csvrows,unique,MULT,ARMS,check

PAPER='#f6f8f5'
INK='#133243'
DIM='#4b6873'
WHITE='#ffffff'
COLOR=['#126a78','#4965a1','#825495','#09755b']
TRT=['전체 자동','고정 4종','개별 요청','동작 후 선택']
def rgba(a,b,v):
    return '#'+''.join(f'{round(int(a[i:i+2],16)*(1-v)+int(b[i:i+2],16)*v):02x}' for i in (1,3,5))

class Chart:
    def __init__(self,title,note,h=970):
        self.parts=[f'<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="{h}" viewBox="0 0 1000 {h}" role="img" aria-labelledby="title desc">',
                    f'<title id="title">{escape(title)}</title><desc id="desc">{escape(note)}</desc>',
                    '<g font-family="Apple SD Gothic Neo, Malgun Gothic, Noto Sans KR, sans-serif">']
        self.rect(0,0,1000,h,PAPER,14)
        self.text(32,50,title,27,INK,700)
        self.text(32,82,note,17,DIM)
    def rect(self,x,y,w,h,color,r=0):
        self.parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{color}"/>')
    def text(self,x,y,s,size=18,color=INK,weight=400,anchor='start'):
        self.parts.append(f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}">{escape(str(s))}</text>')
    def mid(self,x,y,*args):self.text(x,y,*args,anchor='middle')
    def write(self,path):
        path.write_bytes(('\n'.join(self.parts+['</g>','</svg>'])+'\n').encode())

def tasks(dataset,study):
    name=dataset['summary']['phase'];primary=name=='main'
    assert dataset['summary']['complete']
    ref=unique(csvrows(SITE/'tables/calibration/budgets.csv'),'task')
    if primary:
        c=Chart('동작 한도 1.25배에서 과제별 성공 횟수','각 방식은 같은 시작 조건 10개를 사용했다.  진할수록 많이 성공한 과제다.',957)
        columns=[(410,'1배 기준'),(510,'한도'),(620,'A'),(718,'B'),(816,'C'),(914,'E')]
    else:
        c=Chart('18개 과제마다 정한 동작 한도','각 과제에서 4개 방식이 공유하는 제어 명령 수다.  1배 기준에 각 배수를 곱한 뒤 올림했다.',957)
        columns=[(404,'성공 / 12'),(514,'1배 기준'),(623,'0.8배'),(722,'1.0배'),(818,'1.25배'),(913,'1.5배')]
    c.rect(22,105,956,42,INK,6)
    c.text(40,133,'과제',17,WHITE,700)
    for x,label in columns:c.mid(x,133,label,17,WHITE,700)
    for i,(k,meta) in enumerate(study['tasks'].items()):
        y=151+41*i
        if not i%2:c.rect(22,y,956,39,WHITE,4)
        c.text(40,y+26,k,17,DIM,700)
        c.text(103,y+26,meta[1],17,INK,500)
        row=ref[k];n=int(row['calibration_success'])
        mark=' ‡' if n==0 else (' †' if n<3 else '')
        c.mid(columns[1 if not primary else 0][0],y+26,row['median']+mark,18,INK if not mark else '#9b481a',700)
        if primary:
            c.mid(510,y+26,row['limit_1.25'],18)
            for j,a in enumerate(ARMS):
                arm=dataset['summary']['tasks'][k][a]
                assert arm['n']==10
                num=arm['wins'][2];x=columns[2+j][0]
                c.rect(x-45,y,90,39,rgba('#edf1ee','#075f55',num/10),4)
                c.mid(x,y+26,num,18,WHITE if num>=6 else INK,700)
        else:
            c.mid(404,y+26,str(n)+' / 12',17,INK)
            for j,limit in enumerate(MULT):
                x=columns[2+j][0]
                if j==2:c.rect(x-44,y,88,39,'#d5ede5',4)
                c.mid(x,y+26,row['limit_'+limit],18,'#075f55' if j==2 else INK,700 if j==2 else 400)
    c.text(35,918,'†  기준 측정 성공 1~2건     ‡  성공 0건으로 외부 참조 중앙값 사용',16,DIM)
    c.write(SITE/('tasks.svg' if primary else 'limits.svg'))

def rates(s):
    assert s['observed']==720 and s['matched']==180
    c=Chart('동작 한도에 따른 성공률','방식별 180회, 총 720회.  같은 실행 기록을 네 한도에서 채점했다.  주 비교는 1.25배다.',496)
    xs=[182,394,606,818]
    c.rect(599,104,208,336,'#e1efe9',8)
    for j,start in enumerate(xs):
        c.mid(start+98,136,MULT[j]+'배',19,'#075f55' if j==2 else DIM,700)
        for i,arm in enumerate(ARMS):
            z=s['by_arm'][arm];rate=z['rates'][j];n=z['wins'][j];y=174+72*i
            if j==0:
                c.text(34,y+7,arm,24,COLOR[i],700)
                c.text(67,y+6,TRT[i],17,INK,500)
            c.text(start+12,y,f'{rate:.1f}%',20,INK,700)
            c.text(start+180,y,f'{n} / 180',15,DIM,400,'end')
            c.rect(start+12,y+11,168,11,'#d5dfdf',5)
            if rate:c.rect(start+12,y+11,round(168*n/180,2),11,COLOR[i],5)
    c.text(34,466,'막대의 전체 길이는 100%를 뜻한다.  기준 측정 216회는 제외했다.',16,DIM)
    c.write(SITE/'success.svg')

def draw():
    check()
    study=obj(SITE/'study.json')
    for k,ds in study['datasets'].items():
        tasks(ds,study)
        if k=='main':rates(ds['summary'])
if __name__=='__main__':draw()
