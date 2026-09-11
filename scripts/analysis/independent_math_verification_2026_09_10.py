"""Independent equations from Manuscript/Supplemental; repository core is comparison only."""
from pathlib import Path
import json, math, sys, hashlib
import numpy as np
from scipy.integrate import quad
from scipy.optimize import brentq, minimize_scalar
from scipy.special import ndtr
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'src'))
from poverty_point import signaling_core as core

def state(cost=.18,n=25,delta=.08,kmax=6,gamma=.05,beta=.08,kappa=.08):
 a,b=.2,2.
 integral=((b*b-a*a)/4-a*a/2*math.log(b/a))/(b-a)
 lam=cost/integral
 ex=math.sqrt(lam)/(2*(b-a))*(b*math.sqrt(b*b-a*a)-a*a*math.log((b+math.sqrt(b*b-a*a))/a))
 M=n*ex/delta
 k=.3+kmax*M/(2.5+M)
 ke=.3+.7*(k-.3)
 noise=1/math.sqrt(1+2*kappa*M)
 prob=min(1,.008*(2*ndtr(.25/(math.sqrt(2)*noise))-1)/(2*ndtr(.25/math.sqrt(2))-1)/(1+2*beta*M))
 return dict(lam=lam,ex=ex,I=n*ex,M=M,k=k,ke=ke,alpha=1/(1+gamma*ke),r=1-prob/.008)

def coeff(eps=.35,phi=1,cost=.3869,st=None,w=.3,gamma=.05):
 st=state() if st is None else st
 A=1-cost; a=(1-eps)/(1+gamma*(.3+phi*(st['ke']-.3))); b=1/(1+gamma*.3); h=w*(1-phi*st['r'])
 return -cost,b+w-A*(a+h),A*a*h-b*w

def diff(s,**kw):
 c,l,q=coeff(**kw); return c+l*s+q*s*s

def root(**kw):
 c,l,q=coeff(**kw)
 rr=np.roots([q,l,c]) if abs(q)>1e-14 else [-c/l]
 good=[float(x.real) for x in rr if abs(x.imag)<1e-10 and 0<=x.real<=1]
 return min(good) if good else None

st=state(); out={'canonical':st,'polynomial':coeff(),'threshold':root()}
ce=core.equilibrium_state(.64)
out['core_errors']={k:st[j]-ce[k] for j,k in [('lam','lambda_W'),('I','I_g'),('M','M_g'),('k','k_agg'),('ke','k_eff'),('r','r')]}
out['root_error']=root()-core.critical_threshold()['sigma_star']
a,b=.2,2.; lam=st['lam']
out['quadrature']={'mean_cost':quad(lambda q:lam*(q*q-a*a)/(2*q),a,b)[0]/(b-a),'mean_x':quad(lambda q:math.sqrt(lam*(q*q-a*a)),a,b)[0]/(b-a)}
errs=[]
for q in np.linspace(a,b,31):
 objective=lambda t: -(lam*t-lam*(t*t-a*a)/(2*q))
 opt=minimize_scalar(objective,bounds=(a,b),method='bounded',options={'xatol':1e-13})
 errs.append(abs(opt.x-q))
out['max_type_optimization_error']=max(errs)
out['thresholds']={str(e):root(eps=e) for e in [0,.1,.35,.43,.49,.5,1]}
out['ablations']={'war_off':root(w=0),'recruitment_off':root(st=state(kmax=0)),'exotics_off':root(cost=.34),'five_bands':root(st=state(n=5)),'zero_ecotone_five':root(eps=0,st=state(n=5)),'WB':root(eps=.43,st=state(n=8))}
out['invasion']={str(p):root(phi=p) for p in [0,.05,.5,1]}
out['adoption']={str(s):brentq(lambda p:diff(s,phi=p),0,1) for s in [.5,.6,.64]}
out['war']={'factor_gain':.3*.64*st['r'],'fitness_gain':(1-.3869)*(1-st['alpha']*.65*.64)*.3*.64*st['r']}
# Symmetric versus aggregator-only substitutions.
B=1/1.015; A=1-.3869
out['alternative_couplings']={}
for mode in ['additive','hazard']:
 def surv(s,a,mode): return 1-a-s if mode=='additive' else (1-a)*(1-s)
 def gap(s,symmetric):
  wa=max(0,A*surv(.65*s,st['alpha'],mode)*(1-.3*s*(1-st['r'])))
  wi=max(0,(surv(s,B,mode) if symmetric else 1-B*s)*(1-.3*s))
  return wa-wi
 grid=np.linspace(0,1,10001)
 out['alternative_couplings'][mode]={}
 for sym in [True,False]:
  v=np.array([gap(s,sym) for s in grid]); ix=np.where(v[:-1]*v[1:]<0)[0]
  out['alternative_couplings'][mode][str(sym)]={'crossings':[brentq(lambda s:gap(s,sym),grid[i],grid[i+1]) for i in ix],'gap_at_0':gap(0,sym),'gap_at_064':gap(.64,sym)}
out['additive_zero_plateau_start']=(1-st['alpha'])/.65
# Moment identities and domain checks.
out['bernoulli_variance_examples']={str(T):{'paper':m*m*20/T,'exact':m*m*20/T*(1-1/T)} for T,m in [(20,.5),(5,.25),(1,.45),(10,.45)]}
out['normalization_untransformed_ratio_T5']=(.64/2)/root()
out['r_negative_example']=state(n=25,beta=0)['r']
out['mortality']={'exponential_bracket':1-math.exp(-.64*st['alpha']),'linear_survival':1-.64*st['alpha'],'per_event':.1358*(1-math.exp(-.64*st['alpha'])),'annual_one_year_events':.1*.1358*(1-math.exp(-.64*st['alpha']))}
r=.02; mu=.012; K=62.5
out['demography']={'continuous_additive_equilibrium':K*(1-mu/r),'sequential_equilibrium':K/(1-mu)*(1-mu/((1-mu)*r)),'wrong_b_symbol_K':25/(1-.012/(.0783-.02)),'derivative_at_25':1-r+mu}
out['price']={'p_max_for_wa2_wi1':1/(1+math.sqrt(2)),'S_at_half':(.5*.5)/(1.5),'S_at_max':(1/(1+math.sqrt(2)))*(1-1/(1+math.sqrt(2)))/(1+1/(1+math.sqrt(2)))}
x0,x1=.0485,.0469; y0,y1=.046745,.046670
slope=(y1-y0)/(x1-x0); intercept=y0-slope*x0
out['exotic_secant']={'slope':slope,'affine_fixed_point':intercept/(1-slope),'quoted_quotient':344.35/7378.4}
# Alternative nonlinear map through exactly those same two observations.
xstar=.02; coef=(xstar-(intercept+slope*xstar))/((xstar-x0)*(xstar-x1))
out['exotic_counterexample']={'coefficient':coef,'fixed_point':xstar,'F_at_02':intercept+slope*xstar+coef*(xstar-x0)*(xstar-x1)}
out['renewal']={'t95':math.ceil(math.log(.05)/math.log(.92)),'half_life':math.log(.5)/math.log(.92),'cumulative_ratio_75':75*.08/(1-.92**75)-1,'cumulative_ratio_50':50*.08/(1-.92**50)-1,'cumulative_ratio_700':700*.08/(1-.92**700)-1,'frontloaded_same_total_ratio':(1-.92**74)/(.92**74),'backloaded_same_total_ratio':0}
# Separate active-period replacement from depreciation with no labor input.
M=0.; active_replacement=0.; unpaid_decay=0.; positive_growth=0.
for t in range(800):
 active=any(start<=t<start+50 for start in [0,250,450,650])
 investment=1. if active else 0.
 decay=.08*M
 if active: active_replacement+=decay
 else: unpaid_decay+=decay
 positive_growth+=max(0.,investment-decay)
 M=.92*M+investment
out['renewal']['episodic_correct_ratio']=active_replacement/positive_growth
out['renewal']['episodic_code_ratio']=(active_replacement+unpaid_decay)/positive_growth
out['renewal']['labor_total']=200.
out['renewal']['code_component_total']=active_replacement+unpaid_decay+positive_growth
out['labor']={'WB_linear':750000*(8/25),'WB_alpha1':750000*(8/25)**2,'WB_alpha15':750000*(8/25)**2.5,'WB_alpha2':750000*(8/25)**3}
ns=np.array([25,8,8,1]); obs=np.array([750000,37546,17355,1182]); logs=np.log10(ns/25); base=np.log10(750000/obs)
out['labor']['continuous_best_alpha']=-base.mean()/logs.mean()-1
out['labor']['grid_log10_mean_alpha15']=float(np.mean(base+2.5*logs))
# Independent uncertainty propagation using closed form quadratic root, no production solver.
rng=np.random.default_rng(20260910); N=200000
T=rng.uniform(6,18,N); m=rng.uniform(.3,.6,N); sigma=m*np.sqrt(20/T)
probs={}
for name in ['rubric','flat','mixture']:
 if name=='rubric':
  ww=np.maximum(0,np.array([1,1,1,1,.5])+rng.uniform(-.2,.2,(N,5))); pp=ww/ww.sum(axis=1)[:,None]; eps=-.5*np.sum(pp*np.log(pp),axis=1)/math.log(5)
 elif name=='flat': eps=rng.uniform(.1,.5,N)
 else: eps=rng.choice([.22,.33,.49,.50],N)+rng.uniform(-.05,.05,N)
 aa=(1-eps)*st['alpha']; h=.3*(1-st['r']); l=B+.3-A*(aa+h); qq=A*aa*h-B*.3
 roots=2*.3869/(l+np.sqrt(l*l+4*qq*.3869))
 probs[name]={'probability':float(np.mean(sigma>roots)),'sigma_mean':float(sigma.mean()),'threshold_mean':float(roots.mean())}
out['independent_mc']=probs
# The diagnostic S in manuscript and in code are different.
dkdM=6*2.5/(2.5+st['M'])**2
marg=dkdM*.487*.05/(1+.05*st['k'])**2
Q=st['M']/(st['M']+50)
out['restructured']={'marginal':marg,'using_defined_survival':marg+.25*(1-.487/(1+.05*st['k']))*Q,'using_code_buffering_benefit':marg+.25*.487*(1-1/(1+.05*st['k']))*Q}
# Correct finite-population positional centering alters a deviator's own reward.
q=1.; N=25
out['finite_positional_optimum_type']=(1-1/N)*q
# Chance of involvement and flip rates for independent annual forcing.
out['regime_switch']={}
for sd in [.075,.1,.125,.15,.2]:
 p=ndtr((.56-out['ablations']['WB'])/sd)
 out['regime_switch'][str(sd)]={str(k):{'engaged_fraction':float(p**k),'flips_century':float(200*(1-p)*p**k),'volume':float(750000/75*(8/25)**3*700*p**k)} for k in [1,2,3,5]}
assert max(abs(v) for v in out['core_errors'].values())<1e-8
assert abs(out['root_error'])<1e-6
assert abs(out['quadrature']['mean_cost']-.18)<1e-12
assert out['max_type_optimization_error']<1e-6
out['source_sha256']={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest()
 for p in [ROOT/'docs/jamt/Manuscript.md',ROOT/'docs/jamt/Manuscript.docx',ROOT/'docs/jamt/Supplemental.md']}
if '--abm-probe' in sys.argv:
 from poverty_point.integrated_simulation import IntegratedSimulation
 sim=IntegratedSimulation(seed=42)
 for _ in range(20): sim.step_year()
 edges=[(band.band_id,j) for band in sim.bands for j in band.obligations]
 probe={'seed':42,'years':20,'edges':edges,'all_targets_earlier':all(j<i for i,j in edges)}
 (ROOT/'results/verification/tie_order_probe_2026_09_10.json').write_text(json.dumps(probe,indent=2)+'\n')
 out['abm_probe']={'tie_count':len(edges),'all_targets_earlier':probe['all_targets_earlier']}
path=ROOT/'results/verification/independent_math_verification_2026_09_10.json'
path.write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
