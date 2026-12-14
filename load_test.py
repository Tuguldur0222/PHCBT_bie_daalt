"""Тусгаарласан туршилтын сервер рүү зэрэгцээ HTTP хүсэлт илгээнэ."""
from concurrent.futures import ThreadPoolExecutor
from tempfile import TemporaryDirectory
from pathlib import Path
from urllib.request import urlopen
import json, math, threading, time, platform
from app import make_server
from library import Library


def run():
    with TemporaryDirectory() as tmp:
        server=make_server(Library(Path(tmp)/'load.db'),port=0)
        t=threading.Thread(target=server.serve_forever,daemon=True); t.start()
        url=f'http://127.0.0.1:{server.server_port}'
        def request(path):
            start=time.perf_counter()
            try:
                with urlopen(url+path,timeout=5) as r:
                    data=json.loads(r.read())
                    ok=r.status==200 and (data=={'status':'ok'} if path=='/health' else len(data)==1 and data[0]['title']=='Python')
            except Exception:
                ok=False
            return (time.perf_counter()-start)*1000,ok
        def user(_):
            return [request('/api/books?q=Python') for i in range(20)]
        start=time.perf_counter()
        with ThreadPoolExecutor(max_workers=10) as pool:
            results=[r for group in pool.map(user,range(10)) for r in group]
        elapsed=time.perf_counter()-start
        probes=[]
        for _ in range(10):
            probes.append(request('/health')); time.sleep(.1)
        server.shutdown(); server.server_close(); t.join()
    times=sorted(r[0] for r in results)
    success=sum(r[1] for r in results)
    p95=times[math.ceil(.95*len(times))-1]
    return {'environment':platform.platform(),'python':platform.python_version(),'users':10,'requests':len(results),'success':success,'failed':len(results)-success,'success_rate':100*success/len(results),'elapsed_s':round(elapsed,3),'throughput_rps':round(len(results)/elapsed,2),'mean_ms':round(sum(times)/len(times),2),'p95_ms':round(p95,2),'max_ms':round(max(times),2),'p95_limit_ms':500,'success_limit_pct':99,'pass':p95<=500 and success/len(results)>=.99,'health_probes':len(probes),'health_success':sum(r[1] for r in probes),'health_sample_percent':100*sum(r[1] for r in probes)/len(probes)}

if __name__=='__main__':
    print(json.dumps(run(),ensure_ascii=False,indent=2))
