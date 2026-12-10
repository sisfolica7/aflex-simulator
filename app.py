import json, sys, subprocess, tempfile
from pathlib import Path
import streamlit as st
import pandas as pd
import plotly.graph_objects as go

st.set_page_config(page_title='AFLEX | Optimization Simulator', page_icon='🚢', layout='wide')
ROOT=Path(__file__).resolve().parent
BASE=[14.31,531.4,24.8,11.2,86.2,56264,.711,3]
TARGET=[12.2,489,38,18,95,42200,.5,0]
LABELS=['Biaya per TEU (Rp juta)','Biaya operasi (Rp miliar/tahun)','Utilisasi total (%)','Utilisasi balik (%)','Pemenuhan permintaan (%)','Emisi CO₂ (ton/tahun)','Intensitas (kg CO₂/TEU-km)','Pelanggaran frekuensi']
PORTS='TKU TSM BNR PGD LSJ TRB KRT TMT SRD'.split()
ROUTES=[[0,1,2,6,7,8],[0,1,2],[1,3,4],[2,5,6],[2,7,8],[1,7,8],[1,3,4,6,7,8],[0,2,5,6,7]]
POS=[(0,2),(1,1),(2,2),(2,0),(3,0),(3,3),(4,1),(5,2),(6,2)]
st.caption('KPNB  /  DECISION SUPPORT  /  PROTOTYPE')
st.title('A.F.L.E.X. Optimization Simulator')
st.write('Adaptive Fleet & Logistics Optimization')
st.caption('Simulasi pra-implementasi berdasarkan parameter studi kasus LNC 2027. Bukan data operasional real-time.')
with st.sidebar:
    st.header('Parameter skenario')
    with st.form('settings'):
        demand=st.select_slider('Permintaan dasar (%)', options=[84,85,90,95,100,105,110,115], value=100)
        fuel=st.slider('Perubahan harga BBM (%)',0,35,0)
        growth=st.selectbox('Pertumbuhan muatan balik (%)',[0,25,50])
        transit=st.selectbox('Batas waktu satu arah (hari)',[14.5,13.,12.,11.])
        tsm=st.selectbox('Kapasitas transfer TSM (TEU/minggu)',[110,120,130])
        margin=st.checkbox('Syarat margin operasi minimum 1%',value=True,help='Aktif untuk konfigurasi rekomendasi. Nonaktifkan untuk uji sensitivitas KPI saja.')
        run=st.form_submit_button('Run Optimization',type='primary',use_container_width=True)
    st.caption('Permintaan dibulatkan per pasangan asal–tujuan. Solver dibatasi 15 detik per iterasi; status hasil ditampilkan.')
if run:
    p=dict(demand=demand,fuel=fuel,growth=growth,transit=transit,tsm=tsm,margin=margin)
    with st.spinner('Menjalankan MILP dengan HiGHS…'):
        try:
            with tempfile.TemporaryDirectory() as tmp:
                out=Path(tmp)/'result.json'
                proc=subprocess.run([sys.executable,str(ROOT/'worker.py'),json.dumps(p),str(out)],cwd=ROOT,capture_output=True,text=True,timeout=110)
                log=proc.stdout+'\n'+proc.stderr
                st.session_state['log']=log
                st.session_state['params']=p
                st.session_state['result']=json.loads(out.read_text()) if out.exists() else {'message':'Eksekusi gagal. Lihat log solver.'}
        except subprocess.TimeoutExpired:
            st.session_state['result']={'message':'Batas waktu eksekusi tercapai. Coba skenario lain.'}
            st.session_state['params']=p
            st.session_state['log']='Worker timeout; tidak ada hasil yang dapat diverifikasi.'
if 'result' not in st.session_state:
    st.info('Pilih parameter di panel kiri, lalu tekan Run Optimization untuk menjalankan solver.')
    st.stop()
r=st.session_state['result']; p=st.session_state['params']; log=st.session_state['log']
st.caption('Parameter hasil terakhir: '+json.dumps(p,ensure_ascii=False))
if 'routes' not in r:
    st.warning(r.get('message','Tidak ada solusi yang dikembalikan.'))
    st.caption('Tidak ada solusi layak yang dikembalikan bukan selalu bukti infeasible; periksa status solver.')
    st.code(log or 'Tidak ada log.',language='text')
    st.stop()
vals=[r['unit'],r['cost']/1000,r['util'],r['ret'],r['ful'],r['em'],r['intensity'],r['viol']]
passed=[v<=t+1e-6 if i in (0,1,5,6,7) else v>=t-1e-6 for i,(v,t) in enumerate(zip(vals,TARGET))]
portok=all(v+1e-6 >= (95 if i in (3,7,8) else 90) for i,v in enumerate(r['portful']))
passed[-1]=passed[-1] and portok
if r['status']==0: st.success('Subproblem MILP terakhir: optimal. Periksa log untuk konvergensi seluruh iterasi Dinkelbach.')
else: st.warning('Solusi ditemukan, tetapi optimalitas belum terbukti. '+r.get('message',''))
st.caption(f"Waktu eksekusi {r['elapsed_seconds']:.2f} detik • MIP gap subproblem terakhir {100*r['gap']:.4f}%")
cols=st.columns(4)
for c,l,v in zip(cols,['Biaya/TEU','Pemenuhan','Emisi CO₂','KPI terpenuhi'],[f"Rp{r['unit']:.3f} jt",f"{r['ful']:.2f}%",f"{r['em']:,.0f} ton",f"{sum(passed)}/8"]): c.metric(l,v)
cols=st.columns(3)
cols[0].metric('Muatan terangkut',f"{r['served']:.0f}/{r['demand']} TEU/mgg")
cols[1].metric('Kontribusi operasi',f"Rp{r['profit']/1000:.2f} M")
cols[2].metric('Margin operasi',f"{r['profit']/r['revenue']*100:.2f}%")
tabs=st.tabs(['Jaringan & armada','KPI & biaya','Alokasi muatan','Solver log'])
with tabs[0]:
    fig=go.Figure()
    for idx,c in enumerate(r['routes']):
        ids=ROUTES[c['r']]; x,y=zip(*(POS[i] for i in ids))
        fig.add_trace(go.Scatter(x=x,y=[v+idx*.035 for v in y],mode='lines',name=f"R{c['r']+1} | {'SML'[c['k']]}",line=dict(width=4,color=['#183B58','#277B78','#7394A8','#68AFA9','#526F82','#9AB7B5','#255D73','#4E9691'][idx%8])))
    fig.add_trace(go.Scatter(x=[x for x,y in POS],y=[y for x,y in POS],mode='markers+text',text=PORTS,textposition='top center',marker=dict(size=12,color='#183B58'),showlegend=False))
    fig.update_layout(height=350,xaxis=dict(visible=False),yaxis=dict(visible=False),margin=dict(l=15,r=15,t=20,b=20),legend=dict(orientation='h'))
    st.plotly_chart(fig,use_container_width=True); st.caption('Skema konektivitas rute, bukan peta geografis.')
    st.dataframe(pd.DataFrame([{'Rute':f"R{c['r']+1}",'Tipe':'SML'[c['k']],'Knot':c['v'],'Putaran/mgg':c['f'],'Kapal':c['n'],'Hari satu arah':round(c['tr'],2)} for c in r['routes']]),hide_index=True,use_container_width=True)
    st.dataframe(pd.DataFrame({'Tipe':['S','M','L'],'Milik aktif':r['own'],'Sewa':r['rent'],'Milik lay-up':[a-b for a,b in zip([3,3,2],r['own'])]}),hide_index=True,use_container_width=True)
    st.write('Kapasitas terminal transfer (TEU/minggu)')
    for port,v,lim in zip(['TSM','BNR','KRT'],r['trans'],[p['tsm'],140,70]): st.progress(min(v/lim,1.),text=f'{port}: {v:.0f}/{lim} TEU')
with tabs[1]:
    st.dataframe(pd.DataFrame({'Indikator':LABELS,'Baseline':BASE,'Hasil':[round(v,4) for v in vals],'Target':TARGET,'Status':['Lulus' if v else 'Gagal' for v in passed]}),hide_index=True,use_container_width=True)
    st.caption('KPI layanan juga memeriksa pemenuhan minimum tiap pelabuhan; PGD, TMT, SRD: 95%, lainnya: 90%. Baseline adalah referensi kasus dasar, bukan simulasi ulang untuk skenario baru.')
    st.dataframe(pd.DataFrame({'Pelabuhan':PORTS,'Pemenuhan (%)':[round(v,2) for v in r['portful']],'Singgah/mgg':r['calls']}),hide_index=True,use_container_width=True)
    st.bar_chart(pd.DataFrame({'Komponen':['Armada','BBM','Singgah','Handling'],'Rp miliar':[r[k]/1000 for k in ['fleet','fuelcost','port','handling']]}).set_index('Komponen'))
with tabs[2]:
    df=pd.DataFrame([{'Asal':a,'Tujuan':b,'Jalur':' → '.join([ls[0][1]]+[l[2] for l in ls]),'Rute':', '.join(dict.fromkeys(f'R{l[0]}' for l in ls)),'TEU/minggu':round(v)} for a,b,ls,v in r['flows']])
    st.dataframe(df,hide_index=True,use_container_width=True)
    st.download_button('Download alokasi CSV',df.to_csv(index=False),'aflex_alokasi.csv','text/csv')
with tabs[3]:
    st.code(log,language='text'); st.download_button('Download solver log',log,'aflex_solver_log.txt','text/plain')
st.download_button('Download hasil JSON',json.dumps({'parameters':p,'result':r},indent=2),'aflex_result.json','application/json')
st.caption('Batas model: maksimal dua transshipment; tidak menyimulasikan sinkronisasi transfer dan mobilisasi kapal aktual. Perubahan harga BBM tidak mengubah faktor emisi. Biaya sewa dihitung tahunan; pertumbuhan muatan balik adalah asumsi skenario, bukan kontrak yang dijamin.')
