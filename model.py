import numpy as np, math, itertools, json, time
from scipy.optimize import milp, Bounds, LinearConstraint
from scipy.sparse import lil_matrix
P='TKU TSM BNR PGD LSJ TRB KRT TMT SRD'.split(); R=[[0,1,2,6,7,8],[0,1,2],[1,3,4],[2,5,6],[2,7,8],[1,7,8],[1,3,4,6,7,8],[0,2,5,6,7]]
D=np.array([[0,435,875,965,1275,1195,1520,1785,2365],[435,0,470,530,840,785,1090,1355,1940],[875,470,0,245,475,320,665,915,1500],[965,530,245,0,310,350,570,845,1415],[1275,840,475,310,0,305,280,560,1115],[1195,785,320,350,305,0,375,600,1185],[1520,1090,665,570,280,375,0,280,850],[1785,1355,915,845,560,600,280,0,585],[2365,1940,1500,1415,1115,1185,850,585,0]])
Q=np.array([[0,0,110,17,49,32,41,35,44],[0,0,80,13,36,23,29,25,31],[41,29,0,5,12,14,10,8,10],[5,3,2,0,0,0,0,0,0],[14,10,4,0,0,0,0,0,0],[16,12,6,0,0,0,0,0,0],[10,8,4,0,0,0,0,0,0],[8,6,3,0,0,0,0,0,0],[12,8,3,0,0,0,0,0,0]])
T=np.array([[0,0,10,10.8,13.6,12.9,15.8,18.2,23.5],[0,0,6.3,6.8,9.6,9.1,11.9,14.3,19.6],[6,3.8,0,4.2,6.3,4.9,8,10.3,15.6],[6.5,4.1,2.5,0,0,0,0,0,0],[8.2,5.8,3.8,0,0,0,0,0,0],[7.7,5.5,2.9,0,0,0,0,0,0],[9.5,7.1,4.8,0,0,0,0,0,0],[10.9,8.6,6.2,0,0,0,0,0,0],[14.1,11.8,9.4,0,0,0,0,0,0]])
h=np.array([[14,14,16,16,18,18,18,22,22],[18,18,20,18,22,22,22,26,26],[22,22,26,22,28,999,28,34,34]])
cap=[100,250,500]; own=[3,3,2]; rentmax=[2,3,3]; fix=[32,55,85]; hire=[42,70,105]; vs=[[9,10,11],[10.5,12,13],[11,12.5,14]]; fuel=[[2.28,3,3.84],[4.24,6,7.39],[7.53,10.5,14.10]]; berth=[1.2,2.2,3.5]; call=[5,9,15]; fact=[1,1,1,.8,.8,.8,.85,.85,.85]; handling=[.85,.85,.95,1.25,1.2,1.2,1.15,1.25,1.3]; hubs=[1,2,6]; yard=[110,140,70]; freqmin=[2,2,3,1,1,1,1,1,1]; prio=[3,7,8]
legs=[]; seg={p:[] for p in range(9)}
for r,ports in enumerate(R):
 for direc,seq in enumerate([ports,ports[::-1]]):
  ids=[]
  for a,b in zip(seq,seq[1:]): ids.append(len(legs)); legs.append((r,direc,a,b,D[a,b]))
  for i,a in enumerate(seq):
   for j in range(i+1,len(seq)): seg[a].append((r,seq[j],tuple(ids[i:j]),tuple(seq[i+1:j+1])))
paths=[]
for a,b in zip(*np.nonzero(Q)):
 def dfs(at,used,visited,ls,ts):
  for r,end,ids,ports in seg[at]:
   if r in used or any(p in visited for p in ports): continue
   if end==b: paths.append((int(a),int(b),ls+ids,ts)); continue
   if end in hubs and len(used)<2 and b not in ports: dfs(end,used+(r,),visited+ports,ls+ids,ts+(end,))
 dfs(a,(),(a,),(),())
print('Q',Q.sum(),Q.sum(axis=0),Q.sum(axis=1),'paths',len(paths),flush=True)
configs=[]
for r,seq in enumerate(R):
 d=sum(D[a,b] for a,b in zip(seq,seq[1:])); calls={p:1 if p in [seq[0],seq[-1]] else 2 for p in seq}
 for k in range(3):
  if k==2 and 5 in seq: continue
  hours=sum(h[k,p]*n for p,n in calls.items())
  for iv,v in enumerate(vs[k]):
   tr=(d/v+sum(h[k,p] for p in seq))/24; rt=(2*d/v+hours)/24
   for f in [1,2]:
    n=math.ceil(rt*f/7); ft=(2*d/v/24*fuel[k][iv]+hours/24*berth[k])*52*f; port=sum(nc*fact[p]*call[k] for p,nc in calls.items())*52*f
    if n<=own[k]+rentmax[k]: configs.append(dict(r=r,k=k,v=v,f=f,n=n,tr=tr,rt=rt,d=int(d),fuel=ft,port=port,calls=calls,slot=cap[k]*f))
# variables config, path, owned 3, hire 3
nc=len(configs); npth=len(paths); N=nc+npth+6; O=nc+npth; H=O+3
const=sum(o*c*.35*365 for o,c in zip(own,fix)); basecost=np.zeros(N); fu=np.zeros(N); rev=np.zeros(N); qvec=np.zeros(N); dist=np.zeros(N); load=np.zeros(N); ret=np.zeros(N); slots=np.zeros(N); transfer=np.zeros((3,N)); hc=np.zeros(N)
for i,c in enumerate(configs):
 fu[i]=c['fuel']; basecost[i]=c['port']; slots[i]=c['slot']*c['d']
for j,(a,b,ls,ts) in enumerate(paths,nc):
 qvec[j]=1; rev[j]=52*T[a,b]; dist[j]=D[a,b]*1.852*52; load[j]=sum(legs[l][4] for l in ls); ret[j]=sum(legs[l][4] for l in ls if legs[l][1]==1); hc[j]=52*(handling[a]+handling[b]+sum(2*handling[p]+.5 for p in ts)); basecost[j]=hc[j]
 for hi,p in enumerate(hubs): transfer[hi,j]=ts.count(p)
for k in range(3): basecost[O+k]=365*fix[k]*.65; basecost[H+k]=365*hire[k]

def solve(name,mode='any',demand=Q,limit=14.5,price=11,y=yard,kpis=True, fixed=None, objective='ratio',service=True,sub=None,relaxprio=False,sec=12,buffer=.95,margin=None,unitmax=None,profitmin=None):
 cost=basecost+price*fu; demandtotal=demand.sum(); rows=[]; low=[]; high=[]
 def row(d,l=-np.inf,u=np.inf): rows.append(d);low.append(l);high.append(u)
 def vec(pairs):
  v=np.zeros(N)
  for i,a in pairs: v[i]+=a
  return v
 ub=np.r_[np.ones(nc),[demand[a,b] for a,b,*_ in paths],own,rentmax].astype(float)
 for i,c in enumerate(configs):
  if c['tr']>limit+1e-9 or (mode=='A' and c['r'] in [0,6]):ub[i]=0
  if fixed is not None:ub[i]=int(i in fixed)
 for r in range(8): row(vec((i,1) for i,c in enumerate(configs) if c['r']==r),0,1)
 if mode=='R1':
  row(vec((i,1) for i,c in enumerate(configs) if c['r']==0),1,1)
  row(vec((i,1) for i,c in enumerate(configs) if c['r']==6),0,0)
 if mode=='B':row(vec((i,1) for i,c in enumerate(configs) if c['r'] in [0,6]),1)
 if fixed is not None:
  for i in fixed: row(vec([(i,1)]),1,1)
 for k in range(3):row(vec([(i,c['n']) for i,c in enumerate(configs) if c['k']==k]+[(O+k,-1),(H+k,-1)]),0,0)
 for a,b in zip(*np.nonzero(demand)):
  row(vec((j,1) for j,(aa,bb,*_) in enumerate(paths,nc) if a==aa and b==bb),0,demand[a,b])
 for l,(r,*_) in enumerate(legs):row(vec([(j,1) for j,(_,_,ls,_) in enumerate(paths,nc) if l in ls]+[(i,-buffer*c['slot']) for i,c in enumerate(configs) if c['r']==r]),u=0)
 for j,p in enumerate(hubs):row(transfer[j],u=y[j])
 if service:
  for p in range(9):
   row(vec((i,c['calls'].get(p,0)*c['f']) for i,c in enumerate(configs)),freqmin[p])
   if not (relaxprio and p in prio):row(vec((j,1) for j,(a,b,*_) in enumerate(paths,nc) if p in (a,b)),(.95 if p in prio else .90)*(demand[p,:].sum()+demand[:,p].sum()))
  row(qvec,.95*demandtotal)
 if kpis:
  row(cost,u=489000-const);row(cost-12.2*52*qvec,u=-const);row(load-.38*2*slots,0);row(ret-.18*slots,0);row(fu*3.114,u=42200);row(fu*3114-.5*dist,u=0)
 if margin is not None: row(cost-(1-margin)*rev,u=-const)
 if unitmax is not None: row(cost-unitmax*52*qvec,u=-const)
 if profitmin is not None: row(cost-rev,u=-const-profitmin)
 a=lil_matrix(np.array(rows)).tocsc(); cons=LinearConstraint(a,low,high); lb=np.zeros(N); integ=np.r_[np.ones(nc),np.ones(npth),np.ones(6)]; rate=12.2; res=None
 for it in range(6 if objective=='ratio' else 1):
  obj=cost-rate*52*qvec if objective=='ratio' else cost-rev-(sub if sub is not None else 0) if objective=='profit' else fu if objective=='emission' else cost
  print(f"\nDinkelbach iteration {it+1}: lambda = {rate:.8f} Rp million/TEU", flush=True)
  sol=milp(obj,integrality=integ,bounds=Bounds(lb,ub),constraints=cons,options={'time_limit':sec,'mip_rel_gap':1e-8,'disp':True})
  if sol.x is None: print(name,sol.message,flush=True);return dict(name=name,status=int(sol.status),message=str(sol.message))
  res=sol; x=sol.x; new=(cost@x+const)/(52*(qvec@x))
  print(f'Iteration result: status={sol.status}, ratio={new:.8f}, residual={abs(new-rate):.8f}', flush=True)
  if abs(new-rate)<1e-5 or objective!='ratio':break
  rate=new
 x=res.x; inds=[i for i in range(nc) if x[i]>.5]; total=qvec@x; used=[round(float(x[O+k])) for k in range(3)]; rented=[round(float(x[H+k])) for k in range(3)]; shipcost=const+sum(x[O+k]*365*fix[k]*.65+x[H+k]*365*hire[k] for k in range(3)); ff=fu@x; cp=cost@x+const
 portserved=[sum(x[j] for j,(a,b,*_) in enumerate(paths,nc) if p in (a,b)) for p in range(9)]; calls=[sum(configs[i]['calls'].get(p,0)*configs[i]['f'] for i in inds) for p in range(9)]
 out=dict(name=name,status=int(res.status),gap=float(getattr(res,'mip_gap',0) or 0),message=str(res.message),indices=inds,routes=[configs[i] for i in inds],own=used,rent=rented,served=float(total),cost=float(cp),unit=float(cp/(52*total)),fleet=float(shipcost),fuel=float(ff),fuelcost=float(ff*price),port=float(sum(configs[i]['port'] for i in inds)),handling=float(hc@x),revenue=float(rev@x),profit=float(rev@x-cp),em=float(ff*3.114),intensity=float(ff*3114/(dist@x)),util=float(load@x/(2*slots@x)*100),ret=float(ret@x/(slots@x)*100),ful=float(total/demandtotal*100),portful=[float(100*portserved[p]/(demand[p,:].sum()+demand[:,p].sum())) for p in range(9)],calls=calls,trans=(transfer@x).tolist(),viol=sum(c<f for c,f in zip(calls,freqmin)),demand=int(demandtotal),flows=[(P[a],P[b],[(legs[l][0]+1,P[legs[l][2]],P[legs[l][3]]) for l in ls],float(x[j])) for j,(a,b,ls,ts) in enumerate(paths,nc) if x[j]>1e-6],legloads=[float(sum(x[j] for j,(_,_,ls,_) in enumerate(paths,nc) if l in ls)) for l in range(len(legs))])
 print(name, {k:out[k] for k in ['status','gap','indices','unit','cost','util','ret','ful','em','intensity','trans']},flush=True);return out
