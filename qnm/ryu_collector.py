"""Ryu ofctl_rest statistics client. Live mode is optional and needs Ryu REST."""
import time, requests
from qnm.metrics import PortCounters, port_delta
class RyuCollector:
    def __init__(self, base_url="http://127.0.0.1:8080", timeout=3.0):
        self.base=base_url.rstrip("/"); self.timeout=float(timeout); self.previous={}; self.queue_previous={}
    def _get(self,path):
        r=requests.get(self.base+path,timeout=self.timeout); r.raise_for_status(); return r.json()
    def switches(self): return self._get("/stats/switches")
    def port_stats(self,dpid): return self._get(f"/stats/port/{dpid}").get(str(dpid),[])
    def flow_stats(self,dpid): return self._get(f"/stats/flow/{dpid}").get(str(dpid),[])
    def queue_stats(self,dpid,port): return self._get(f"/stats/queue/{dpid}/{port}").get(str(dpid),[])
    def poll_queue_rates(self,dpid,port_no,port_tx_rate_mbps):
        """Return per-queue tx rate (Mbps) and percentage of port tx rate from counter deltas."""
        now=time.time(); items=self.queue_stats(dpid,port_no); rows=[]
        for item in items:
            qid=int(item.get("queue_id",item.get("queue",0)))
            key=(str(dpid),int(port_no),qid); tx_bytes=int(item.get("tx_bytes",0))
            prev=self.queue_previous.get(key); self.queue_previous[key]=(now,tx_bytes)
            if prev is None: continue
            dt=now-prev[0]
            if dt<=0: continue
            rate=max(0,tx_bytes-prev[1])*8.0/dt/1_000_000.0
            pct=100.0*rate/max(float(port_tx_rate_mbps),1e-12)
            rows.append({"queue_id":qid,"tx_rate_mbps":rate,"tx_rate_pct_of_port":min(100.0,pct)})
        return rows
    def poll_port_metrics(self,dpid,capacity_mbps):
        now=time.time(); items=self.port_stats(dpid); result=[]
        for x in items:
            key=(str(dpid),int(x["port_no"]))
            current=PortCounters(str(dpid),int(x["port_no"]),now,int(x.get("rx_bytes",0)),
                int(x.get("tx_bytes",0)),int(x.get("rx_packets",0)),int(x.get("tx_packets",0)),
                int(x.get("rx_dropped",0)),int(x.get("tx_dropped",0)))
            prev=self.previous.get(key); self.previous[key]=current
            if prev is not None:
                result.append({"dpid":str(dpid),"port_no":current.port_no,
                               **port_delta(prev,current,capacity_mbps).__dict__})
        return result
