import argparse
import hashlib
import json
import sqlite3
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.optimize import brentq
from scipy.special import xlogy
from scipy.stats import beta, chi2, norm
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

MATURITIES = np.array([.25,.5,1,2,3,5,7,10,20,30])
SERIES = ['DGS3MO','DGS6MO','DGS1','DGS2','DGS3','DGS5','DGS7','DGS10','DGS20','DGS30']
TIMES = np.r_[.25,np.arange(.5,30.5,.5)]
COUPONS = np.array([0,0,.03,.035,.04,.045,.04,.045,.05,.045])
WEIGHTS = np.array([.03,.05,.07,.10,.10,.15,.10,.15,.10,.15])
NOTIONAL = 100_000_000
BUMP = .0001
LEVELS = [.95,.99]
WINDOW = 500
SEED = 20261205
# Interpolate the par curve on the semiannual coupon grid.
INTERP = np.stack([np.interp(TIMES[1:],MATURITIES,row) for row in np.eye(10)])
CASH = np.zeros((len(TIMES),10))
for j,(m,c) in enumerate(zip(MATURITIES,COUPONS)):
    CASH[(TIMES>=.5)&(TIMES<=m),j]=c/2
    CASH[TIMES==m,j]+=1


def load_yields(path,start='2006-01-01'):
    raw=pd.read_csv(path,na_values=['.']); date='observation_date' if 'observation_date' in raw else 'DATE'
    raw[date]=pd.to_datetime(raw[date],errors='raise')
    if raw[date].duplicated().any(): raise ValueError('Duplicate dates')
    frame=raw.set_index(date)[SERIES].sort_index().loc[start:].apply(pd.to_numeric,errors='raise')
    clean=frame.dropna()/100
    if not np.isfinite(clean.to_numpy()).all() or len(clean)<=WINDOW: raise ValueError('Invalid or insufficient yields')
    return clean,dict(raw_rows=len(raw),analysis_rows=len(frame),complete_rows=len(clean),all_missing=int(frame.isna().all(axis=1).sum()),partial_missing=int((frame.isna().any(axis=1)&~frame.isna().all(axis=1)).sum()),missing_by_series=frame.isna().sum().to_dict(),start=str(clean.index[0].date()),end=str(clean.index[-1].date()),sha256=hashlib.sha256(Path(path).read_bytes()).hexdigest())


def discount_factors(yields):
    y=np.atleast_2d(yields); par=y@INTERP
    d=np.empty((len(y),len(TIMES))); d[:,0]=1/(1+y[:,0]*.25)
    running=np.zeros(len(y))
    for k in range(60):
        c=par[:,k]/2
        d[:,k+1]=(1-c*running)/(1+c)
        running+=d[:,k+1]
    if not np.isfinite(d).all() or np.any(d<=0): raise ValueError('Invalid discount factors')
    return d


def price_bond(yields):
    return discount_factors(yields)@CASH


def portfolio_value(yields,face):
    return price_bond(yields)@face


def get_duration(price,bond):
    mask=CASH[:,bond]>0; t,cf=TIMES[mask],CASH[mask,bond]
    y=brentq(lambda r: np.sum(cf*(1+r/2)**(-2*t))-price,-.9,1.)
    pv=cf*(1+y/2)**(-2*t); mac=np.sum(t*pv)/price
    return y,mac,mac/(1+y/2),np.sum(t*(t+.5)*pv)/(price*(1+y/2)**2)


def key_gradient(y,face):
    shifts=np.eye(10)*BUMP
    return (portfolio_value(y+shifts,face)-portfolio_value(y-shifts,face))/(2*BUMP)


def parallel_greeks(y,face):
    p,up,down=portfolio_value(np.array([y,y+BUMP,y-BUMP]),face)
    return (down-up)/(2*BUMP*p),(up-2*p+down)/(BUMP**2*p)


def tail_metrics(loss,alpha):
    ordered=np.sort(loss); q=np.quantile(ordered,alpha,method='inverted_cdf')
    tail=len(ordered)*(1-alpha); k=int(np.floor(tail+1e-10)); fraction=max(0.,tail-k)
    es=(ordered[-k:].sum() if k else 0.)+(fraction*ordered[-k-1] if fraction>1e-10 else 0.)
    return float(q),float(es/tail)


def historical_var(y,face,changes):
    return float(portfolio_value(y,face)[0])-portfolio_value(y+changes,face)


def fit_pca(changes):
    mu=changes.mean(axis=0); vals,vecs=np.linalg.eigh(np.cov(changes,rowvar=False))
    vals,vecs=np.maximum(vals[::-1],0),vecs[:,::-1]
    for k in range(vecs.shape[1]):
        if vecs[np.argmax(np.abs(vecs[:,k])),k]<0: vecs[:,k]*=-1
    return mu,vals,vecs


def simulate_rates(changes,draws,factors=3):
    mu,vals,vecs=fit_pca(changes)
    return mu+(draws[:,:factors]*np.sqrt(vals[:factors]))@vecs[:,:factors].T


def normal_risk(changes,gradient,alpha):
    loss=-changes@gradient; mean,sigma=loss.mean(),loss.std(ddof=1); z=norm.ppf(alpha)
    return mean+sigma*z,mean+sigma*norm.pdf(z)/(1-alpha)


def risk_forecast(y,face,changes,draws):
    h=historical_var(y,face,changes); mc=historical_var(y,face,simulate_rates(changes,draws)); g=key_gradient(y,face)
    return [(model,a,*metric) for a in LEVELS for model,metric in [('Historical',tail_metrics(h,a)),('Delta normal',normal_risk(changes,g,a)),('PCA Monte Carlo',tail_metrics(mc,a))]]


def backtest_var(yields,window=WINDOW,simulations=2048):
    rates=yields.to_numpy(); changes=np.diff(rates,axis=0)
    draws=np.random.default_rng(SEED+1).standard_normal((simulations,3)); rows=[]
    for t in range(window,len(rates)-1):
        y=rates[t]; face=NOTIONAL*WEIGHTS/price_bond(y)[0]
        # Past changes stop at the forecast origin.
        hist=changes[t-window:t]; actual=historical_var(y,face,changes[t:t+1])[0]
        for model,a,var,es in risk_forecast(y,face,hist,draws):
            rows.append((str(yields.index[t].date()),str(yields.index[t+1].date()),model,a,actual,var,es,int(actual>var)))
    return pd.DataFrame(rows,columns=['origin','date','model','confidence','loss','var','es','hit'])


def bernoulli_ll(k,n,p):
    return float(xlogy(k,p)+xlogy(n-k,1-p))


def coverage_tests(hits,alpha):
    h=np.asarray(hits,dtype=int); n=len(h); k=int(h.sum()); p=1-alpha
    lr_uc=max(0,2*(bernoulli_ll(k,n,k/n)-bernoulli_ll(k,n,p)))
    counts=np.zeros((2,2),dtype=int); np.add.at(counts,(h[:-1],h[1:]),1)
    n0,n1=counts.sum(axis=1); k0,k1=counts[:,1]; total=n0+n1
    if n0 and n1:
        ll1=bernoulli_ll(k0,n0,k0/n0)+bernoulli_ll(k1,n1,k1/n1)
        ll0=bernoulli_ll(k0+k1,total,(k0+k1)/total)
        lr_ind=max(0,2*(ll1-ll0)); p_ind=chi2.sf(lr_ind,1); p_cc=chi2.sf(lr_uc+lr_ind,2)
    else: lr_ind=p_ind=p_cc=np.nan
    lo=beta.ppf(.025,k,n-k+1) if k else 0.; hi=beta.ppf(.975,k+1,n-k) if k<n else 1.
    return dict(n=n,hits=k,expected=n*p,rate=k/n,ci_low=lo,ci_high=hi,lr_uc=lr_uc,p_uc=chi2.sf(lr_uc,1),lr_ind=lr_ind,p_ind=p_ind,p_cc=p_cc,n00=int(counts[0,0]),n01=int(counts[0,1]),n10=int(counts[1,0]),n11=int(counts[1,1]))


def summarize_backtest(bt):
    periods={'All':('1900','2100'),'GFC late 2008-09':('2008-09-01','2009-06-30'),'COVID shock':('2020-02-20','2020-06-30'),'2022 tightening':('2022-01-01','2022-12-31'),'Bank stress 2023':('2023-03-01','2023-05-31')}; rows=[]
    for label,(start,end) in periods.items():
        for (model,a),g in bt[bt.date.between(start,end)].groupby(['model','confidence']):
            q=coverage_tests(g.hit,a); q['quantile_loss']=np.mean(np.maximum(a*(g.loss-g['var']),(a-1)*(g.loss-g['var'])))
            q['mean_var']=g['var'].mean(); q['mean_es']=g.es.mean(); rows.append(dict(period=label,model=model,confidence=a,**q))
    return pd.DataFrame(rows)


def run_stress_test(y,face,rates,dates):
    scenarios=[(f'Parallel {s:+d} bp','Hypothetical',np.full(10,s*BUMP),'') for s in [-200,-100,-50,50,100,200]]
    tilt=np.log(MATURITIES/.25)/np.log(30/.25)
    scenarios += [('Steepening','Hypothetical',(-50+150*tilt)*BUMP,''),('Flattening','Hypothetical',(100-150*tilt)*BUMP,''),('Inversion','Hypothetical',np.linspace(.065,.035,10)-y,'')]
    for horizon in [1,5]:
        changes=rates[horizon:]-rates[:-horizon]; losses=historical_var(y,face,changes)
        for label,i in [('worst',np.argmax(losses)),('best',np.argmin(losses))]:
            scenarios.append((f'Historical {horizon}d {label}','Historical shock replay',changes[i],f'{dates[i].date()} to {dates[i+horizon].date()}'))
    p=portfolio_value(y,face)[0]; g=key_gradient(y,face); base=price_bond(y)[0]*face; rows=[]; detail=[]; shock_rows=[]
    for name,kind,shock,date in scenarios:
        loss=base-price_bond(y+shock)[0]*face; exact=loss.sum(); linear=-g@shock; step=.01
        # Directional curvature incorporates interactions between maturities.
        curvature=(portfolio_value(y+step*shock,face)[0]-2*p+portfolio_value(y-step*shock,face)[0])/step**2
        quadratic=linear-.5*curvature
        rows.append([name,kind,date,exact,exact/p,linear,quadratic,linear-exact,quadratic-exact])
        for m,l in zip(MATURITIES,loss): detail.append([name,m,l])
        for m,s in zip(MATURITIES,shock): shock_rows.append([name,m,s*10000])
    return (pd.DataFrame(rows,columns=['scenario','kind','historical_dates','loss','loss_pct','linear_loss','quadratic_loss','linear_error','quadratic_error']),pd.DataFrame(detail,columns=['scenario','maturity','loss']),pd.DataFrame(shock_rows,columns=['scenario','maturity','shock_bp']))


def make_plots(out,yields,pca,loadings,bt,stress,keys):
    def save(name):
        plt.tight_layout(); plt.savefig(out/name,dpi=150); plt.close()
    plt.figure(figsize=(10,4)); (yields[['DGS3MO','DGS2','DGS10','DGS30']]*100).plot(ax=plt.gca()); plt.ylabel('Par yield (%)'); plt.title('Treasury yield history'); save('yield_history.png')
    plt.figure(figsize=(8,4)); plt.plot(MATURITIES,loadings[:,:3],marker='o'); plt.xscale('log'); plt.legend(['PC1','PC2','PC3']); plt.ylabel('Unit eigenvector loading'); plt.xlabel('Maturity (years, log scale)'); save('pca_loadings.png')
    plt.figure(figsize=(8,4)); plt.bar(np.arange(1,11),pca.variance_share*100); plt.xlabel('Component'); plt.ylabel('Variance explained (%)'); save('pca_variance.png')
    g=bt[(bt.model=='PCA Monte Carlo')&(bt.confidence==.99)]; plt.figure(figsize=(10,4)); x=pd.to_datetime(g.date); plt.plot(x,g.loss/1e6,lw=.6,label='Hypothetical loss'); plt.plot(x,g['var']/1e6,lw=.9,label='99% VaR'); plt.legend(); plt.ylabel('$ millions'); save('backtest.png')
    g=stress[stress.scenario.str.startswith('Parallel')]; plt.figure(figsize=(9,4)); plt.plot(g.scenario,g.loss/1e6,'o-',label='Full'); plt.plot(g.scenario,g.linear_loss/1e6,'s--',label='First order'); plt.plot(g.scenario,g.quadratic_loss/1e6,'^--',label='Second order'); plt.xticks(rotation=25); plt.ylabel('Loss ($m)'); plt.legend(); save('stress_approximation.png')
    plt.figure(figsize=(8,4)); plt.bar([str(m) for m in keys.maturity],keys.dv01); plt.ylabel('Par key DV01 ($/bp)'); plt.xlabel('Maturity (years)'); save('key_dv01.png')


def main():
    parser=argparse.ArgumentParser(); parser.add_argument('--data',default='data/fredgraph.csv'); parser.add_argument('--out',default='outputs'); args=parser.parse_args()
    out=Path(args.out); out.mkdir(parents=True,exist_ok=True)
    yields,info=load_yields(args.data); rates=yields.to_numpy(); y=rates[-1]; changes=np.diff(rates,axis=0)
    prices=price_bond(y)[0]; face=NOTIONAL*WEIGHTS/prices; discount_factors(rates)
    g=key_gradient(y,face); d,c=parallel_greeks(y,face)
    portfolio=pd.DataFrame({'maturity':MATURITIES,'coupon':COUPONS,'weight':WEIGHTS,'face':face,'price_per_100':prices*100,'value':prices*face})
    portfolio[['ytm','macaulay','modified','convexity']]=[get_duration(p,j) for j,p in enumerate(prices)]
    portfolio['ytm_dv01']=portfolio.value*portfolio.modified*BUMP; portfolio['par_dv01']=(price_bond(y-BUMP)[0]-price_bond(y+BUMP)[0])*face/2
    keys=pd.DataFrame({'maturity':MATURITIES,'dv01':-g*BUMP,'key_duration':-g/NOTIONAL})
    split=int(.6*len(changes)); mu,vals,vecs=fit_pca(changes[:split]); _,lv,_=fit_pca(changes[-WINDOW:])
    pca=pd.DataFrame({'component':np.arange(1,11),'variance_share':vals/vals.sum(),'latest_variance_share':lv/lv.sum()})
    loadings=pd.DataFrame(vecs,columns=[f'PC{k}' for k in range(1,11)]); loadings.insert(0,'maturity',MATURITIES)
    heldout=changes[split:]-mu; recon=heldout@vecs[:,:3]@vecs[:,:3].T
    info.update(pca_train_end=str(yields.index[split].date()),pca_holdout_start=str(yields.index[split+1].date()),pca_holdout_reconstruction_share=float(1-np.sum((heldout-recon)**2)/np.sum(heldout**2)),changes=len(changes),portfolio_value=float(prices@face),parallel_duration=d,parallel_convexity=c,parallel_dv01=d*NOTIONAL*BUMP,simulations=100000,backtest_simulations=2048,window=WINDOW,seed=SEED)
    draws=np.random.default_rng(SEED).standard_normal((100000,10)); risk=pd.DataFrame(risk_forecast(y,face,changes[-WINDOW:],draws),columns=['model','confidence','var','es']); sens=[]
    for w in [250,500,750,1250]:
        for model,a,var,es in risk_forecast(y,face,changes[-w:],draws): sens.append([w,model,3,a,var,es])
    for f in [1,5,10]:
        loss=historical_var(y,face,simulate_rates(changes[-WINDOW:],draws,f))
        for a in LEVELS: sens.append([WINDOW,'PCA Monte Carlo',f,a,*tail_metrics(loss,a)])
    sensitivity=pd.DataFrame(sens,columns=['window','model','factors','confidence','var','es']); stress,detail,shocks=run_stress_test(y,face,rates,yields.index)
    print('Starting rolling backtest',flush=True); bt=backtest_var(yields); summary=summarize_backtest(bt); print('Backtest complete',flush=True)
    curve=pd.DataFrame({'maturity':TIMES,'discount_factor':discount_factors(y)[0]}); curve['zero_rate_cc']=-np.log(curve.discount_factor)/curve.maturity; curve['par_yield']=np.r_[y[0],y@INTERP]
    hist=yields.reset_index().rename(columns={yields.index.name:'date'}); hist['date']=hist.date.dt.strftime('%Y-%m-%d')
    tables={'portfolio':portfolio,'key_rates':keys,'curve':curve,'pca':pca,'pca_loadings':loadings,'risk':risk,'sensitivity':sensitivity,'stress':stress,'stress_detail':detail,'stress_shocks':shocks,'backtest':bt,'backtest_summary':summary,'yields':hist}
    with sqlite3.connect(out/'risk.sqlite') as db:
        for name,df in tables.items():
            df.to_csv(out/f'{name}.csv',index=False); df.to_sql(name,db,index=False,if_exists='replace')
        db.execute('CREATE INDEX IF NOT EXISTS ix_bt ON backtest(model, confidence, date)')
        for i,q in enumerate(Path(__file__).with_name('queries.sql').read_text().split(';')):
            if q.strip(): pd.read_sql_query(q,db).to_csv(out/f'sql_query_{i+1}.csv',index=False)
    (out/'summary.json').write_text(json.dumps(info,indent=2)); make_plots(out,yields,pca,vecs,bt,stress,keys)
    print(risk.to_string(index=False)); print(summary[summary.period=='All'].to_string(index=False)); print(stress.to_string(index=False))


if __name__=='__main__': main()
