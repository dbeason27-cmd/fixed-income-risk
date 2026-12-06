import unittest
import numpy as np
from risk_model import (MATURITIES,TIMES,CASH,WEIGHTS,NOTIONAL,BUMP,discount_factors,price_bond,portfolio_value,get_duration,key_gradient,parallel_greeks,tail_metrics,fit_pca,coverage_tests,backtest_var,load_yields,run_stress_test)


class RiskTests(unittest.TestCase):
    def test_flat_curve(self):
        y=.04; d=discount_factors(np.full(10,y))[0]
        np.testing.assert_allclose(d[1:],(1+y/2)**(-2*TIMES[1:]),rtol=1e-13)
        self.assertAlmostEqual(d[0],1/(1+y*.25))

    def test_par_repricing(self):
        y=np.array([.03,.035,.04,.041,.042,.043,.045,.046,.048,.05])
        d=discount_factors(y)[0]
        for t,r in zip(MATURITIES[1:],y[1:]):
            self.assertAlmostEqual(r/2*d[(TIMES>=.5)&(TIMES<=t)].sum()+d[TIMES==t][0],1.,places=12)

    def test_duration_and_convexity(self):
        y=.04; price=(1+y/2)**(-1)
        yt,mac,mod,conv=get_duration(price,1)
        self.assertAlmostEqual(yt,y,places=10); self.assertAlmostEqual(mac,.5)
        self.assertAlmostEqual(mod,.5/1.02); self.assertAlmostEqual(conv,.5/1.02**2)
        # Independent derivatives of a coupon bond's single-yield pricing formula.
        j=7; cf=CASH[:,j]; f=lambda r: np.sum(cf*(1+r/2)**(-2*TIMES)); p=f(y)
        _,_,dm,cv=get_duration(p,j); h=1e-5
        self.assertAlmostEqual(dm,-(f(y+h)-f(y-h))/(2*h*p),places=6)
        self.assertAlmostEqual(cv,(f(y+h)-2*p+f(y-h))/(h*h*p),places=4)

    def test_key_rate_sum(self):
        y=np.full(10,.04); face=NOTIONAL*WEIGHTS/price_bond(y)[0]
        self.assertAlmostEqual(portfolio_value(y,face)[0],NOTIONAL,places=5)
        d,_=parallel_greeks(y,face)
        self.assertLess(abs(-key_gradient(y,face).sum()/NOTIONAL-d),1e-5)

    def test_empirical_tail(self):
        self.assertEqual(tail_metrics(np.arange(1,101),.95)[0],95)
        self.assertAlmostEqual(tail_metrics(np.arange(1,101),.95)[1],98)
        self.assertAlmostEqual(tail_metrics(np.array([1,2,3,4]),.625)[1],(4+.5*3)/1.5)

    def test_pca(self):
        x=np.random.default_rng(1).normal(size=(100,10)); _,v,q=fit_pca(x)
        np.testing.assert_allclose(q@np.diag(v)@q.T,np.cov(x,rowvar=False),atol=1e-12)
        np.testing.assert_allclose(q.T@q,np.eye(10),atol=1e-12)

    def test_coverage(self):
        h=np.r_[np.zeros(95),np.ones(5)]; a=coverage_tests(h,.95)
        self.assertAlmostEqual(a['lr_uc'],0,places=10); self.assertLess(a['p_ind'],.05)
        self.assertEqual(a['n11'],4); self.assertEqual(a['n01'],1)
        self.assertTrue(np.isnan(coverage_tests(np.zeros(100),.99)['p_ind']))

    def test_no_lookahead(self):
        y,_=load_yields('data/fredgraph.csv'); a=y.iloc[:503].copy(); b=a.copy(); b.iloc[501:]+=.001
        x=backtest_var(a,simulations=64); z=backtest_var(b,simulations=64)
        np.testing.assert_allclose(x.iloc[:6]['var'],z.iloc[:6]['var'])
        self.assertFalse(np.allclose(x.iloc[:6]['loss'],z.iloc[:6]['loss']))

    def test_stress_reconciliation(self):
        y,_=load_yields('data/fredgraph.csv'); rates=y.to_numpy(); face=NOTIONAL*WEIGHTS/price_bond(rates[-1])[0]
        s,d,_=run_stress_test(rates[-1],face,rates,y.index)
        np.testing.assert_allclose(s.set_index('scenario').loss.sort_index(),d.groupby('scenario').loss.sum().sort_index(),atol=1e-7)
        small=s[s.scenario=='Parallel +50 bp'].iloc[0]
        self.assertLess(abs(small.quadratic_error),abs(small.linear_error))


if __name__=='__main__': unittest.main(verbosity=2)
