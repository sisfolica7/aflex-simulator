import json, sys, time
import numpy as np
import model as m

if __name__ == '__main__':
    p = json.loads(sys.argv[1]); start = time.perf_counter()
    q = (m.Q * p['demand'] + 50) // 100
    if p['growth']:
        mask = np.indices(q.shape)[0] > np.indices(q.shape)[1]
        q[mask] = (q[mask] * (100+p['growth']) + 50)//100
    print(f"Scenario: {p}; demand = {q.sum()} TEU/week", flush=True)
    result = m.solve('AFLEX', mode='any', demand=q, price=11*(1+p['fuel']/100), limit=p['transit'], y=[p['tsm'],140,70], margin=.01 if p['margin'] else None, sec=15)
    result['elapsed_seconds']=time.perf_counter()-start
    with open(sys.argv[2], 'w', encoding='utf-8') as f: json.dump(result,f,indent=2)
