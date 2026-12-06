from pathlib import Path
import csv
import json
import math
from artifact_tool import Workbook, SpreadsheetFile

OUT=Path(__file__).parent/'outputs'
wb=Workbook.create()
navy='#153651'
num='#,##0;[Red](#,##0);"-"'
pct='0.00%;[Red](0.00%);"-"'


def read_csv(name):
    with (OUT/f'{name}.csv').open() as f:
        rows=list(csv.reader(f))
    def convert(x):
        if x=='': return None
        try:
            v=float(x)
            return v if math.isfinite(v) else None
        except ValueError: return x
    return [rows[0]]+[[convert(x) for x in row] for row in rows[1:]]


def table(name, rows, widths=None):
    sh=wb.worksheets.add(name); n=len(rows); m=len(rows[0])
    sh.get_range_by_indexes(0,0,n,m).values=rows
    sh.get_range_by_indexes(0,0,1,m).format={'fill':navy,'font':{'bold':True,'color':'#FFFFFF'},'row_height':26,'wrap_text':True}
    sh.get_range_by_indexes(1,0,n-1,m).format.row_height=18
    for i in range(m):
        sh.get_range_by_indexes(0,i,n,1).format.column_width=(widths[i] if widths and i<len(widths) else 16)
    sh.freeze_panes.freeze_rows(1)
    return sh


def fmt(sh,col,n,code): sh.get_range(f'{col}2:{col}{n}').set_number_format(code)

def formula_col(sh,col,n,pattern):
    sh.get_range(f'{col}2:{col}{n}').formulas=[[pattern.format(r=i)] for i in range(2,n+1)]

info=json.loads((OUT/'summary.json').read_text())
dash=table('Dashboard', [['FIXED-INCOME RISK','Value'],['As of',info['end']],['Portfolio market value ($)',None],['Portfolio DV01 ($/bp)',None],['Complete curves',info['complete_rows']],['Forecast dates',None],['Current MC draws',info['simulations']],['Training PCA top 3',None],['99% historical VaR ($)',None],['99% historical ES ($)',None],['+200bp loss ($)',None],['99% historical hit rate',None],['99% MC hit rate',None],['Scope','Hypothetical rate-only P&L'],['Sources','FRED H.15 (user CSV)'],['Data URL','https://fred.stlouisfed.org/series/DGS10'],['Note','All 99% coverage tests reject.']], [37,48])
port=read_csv('portfolio'); p=table('Portfolio',port,[13,13,13,19,16,19,14,14,14,15,18,18]); n=len(port)
for c in ['B','C','G']: fmt(p,c,n,pct)
for c in ['D','F','K','L']: fmt(p,c,n,num)
for c in ['E','H','I','J']: fmt(p,c,n,'0.000')
formula_col(p,'F',n,'=D{r}*E{r}/100'); formula_col(p,'K',n,'=F{r}*I{r}/10000')
p.get_range('A12').values=[['TOTAL']]; p.get_range('F12').formulas=[['=SUM(F2:F11)']]; p.get_range('L12').formulas=[['=SUM(L2:L11)']]; p.get_range('C12').formulas=[['=SUM(C2:C11)']]; p.get_range('A12:L12').format.fill='#DCEAF4'; p.get_range('A12:L12').format.font.bold=True
risk=read_csv('risk'); r=table('Risk',risk,[22,15,19,19]); fmt(r,'B',len(risk),pct); fmt(r,'C',len(risk),num); fmt(r,'D',len(risk),num)
chart=r.charts.add('bar',r.get_range('A1:A7')); chart.title_text='One-observation VaR and ES ($)'; chart.bar_options.direction='column'; chart.bar_options.grouping='clustered'
for label,col in [('VaR','C'),('ES','D')]:
    s=chart.series.add(label); s.category_formula="'Risk'!$A$2:$A$7"; s.formula=f"'Risk'!${col}$2:${col}$7"
chart.set_position('F2','P20')
stress=read_csv('stress'); st=table('Stress',stress,[27,25,30,19,16,19,19,19,19]); n=len(stress)
for c in ['D','F','G','H','I']: fmt(st,c,n,num)
fmt(st,'E',n,pct); formula_col(st,'E',n,'=D{r}/Dashboard!$B$3'); formula_col(st,'H',n,'=F{r}-D{r}'); formula_col(st,'I',n,'=G{r}-D{r}')
ch=st.charts.add('line',st.get_range('A1:A7')); ch.title_text='Parallel stress: full vs Taylor loss ($)'
for label,col in [('Full','D'),('First order','F'),('Second order','G')]:
    s=ch.series.add(label); s.category_formula="'Stress'!$A$2:$A$7"; s.formula=f"'Stress'!${col}$2:${col}$7"
ch.set_position('K2','U20')
bt=read_csv('backtest_summary'); b=table('Backtest summary',bt,[24,22,14,13,13,14,14,14,14,15,15,15,15,15,12,12,12,12,19,19,19]); n=len(bt)
for c in ['C','G','H','I']: fmt(b,c,n,pct)
for c in ['K','M','N']: fmt(b,c,n,'0.000E+00')
for c in ['S','T','U']: fmt(b,c,n,num)
formula_col(b,'F',n,'=D{r}*(1-C{r})'); formula_col(b,'G',n,'=E{r}/D{r}')
pc=read_csv('pca'); q=table('PCA',pc,[14,23,23]); fmt(q,'B',len(pc),pct); fmt(q,'C',len(pc),pct)
chart=q.charts.add('bar',q.get_range('A1:C11')); chart.title_text='Explained variance by component'; chart.bar_options.direction='column'; chart.set_position('E2','N18')
keys=read_csv('key_rates'); k=table('Key rates',keys,[14,19,19]); fmt(k,'B',len(keys),num); fmt(k,'C',len(keys),'0.000')
for name,file in [('Stress contributions','stress_detail'),('Stress shocks','stress_shocks'),('Sensitivity','sensitivity'),('Annual backtest','sql_query_2')]:
    sh=table(name,read_csv(file),[26,22,18,18,18,18,18,18]);
    if file=='stress_detail': fmt(sh,'C',131,num)
recent=read_csv('backtest'); table('Recent forecasts',[recent[0]]+recent[-1500:],[17,17,22,14,18,18,18,11])
# These links update when the underlying reporting tables change.
for cell,formula in {'B3':'=Portfolio!F12','B4':'=Portfolio!L12','B6':"='Backtest summary'!D2",'B8':'=SUM(PCA!B2:B4)','B9':'=Risk!C5','B10':'=Risk!D5','B11':'=Stress!D7','B12':"='Backtest summary'!G5",'B13':"='Backtest summary'!G7"}.items(): dash.get_range(cell).formulas=[[formula]]
for c in ['B3','B4','B9','B10','B11']: dash.get_range(c).set_number_format(num)
for c in ['B8','B12','B13']: dash.get_range(c).set_number_format(pct)
for c in ['B3','B4','B6','B8','B9','B10','B11','B12','B13']: dash.get_range(c).format.font.color='#008000'
dash.get_range('B14:B17').format.wrap_text=True; dash.get_range('B14:B17').format.row_height=32
print(wb.inspect({'kind':'table','range':'Dashboard!A1:B13','include':'values,formulas','table_max_rows':13,'table_max_cols':2}).ndjson)
print(wb.inspect({'kind':'match','search_term':'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A','options':{'use_regex':True,'max_results':20},'summary':'formula errors'}).ndjson)
SpreadsheetFile.export_xlsx(wb).save(str(OUT/'risk_dashboard.xlsx'))
try: wb.render({'sheet_name':'Dashboard','range':'A1:B17','scale':1.5}).save(str(OUT/'dashboard_preview.png'))
except Exception as e: print('Preview unavailable:',e)
