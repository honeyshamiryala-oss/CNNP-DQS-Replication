"""Periodic live OpenFlow port, flow and queue counter polling through Ryu ofctl_rest."""
import argparse,csv,json,time
from pathlib import Path
from qnm.ryu_collector import RyuCollector

def write_csv(path,rows):
    if not rows: return
    out=Path(path); out.parent.mkdir(parents=True,exist_ok=True)
    with out.open("w",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)

def main():
    p=argparse.ArgumentParser(description="Poll real Ryu/OVS counters; no synthetic fallback.")
    p.add_argument("--url",default="http://127.0.0.1:8080")
    p.add_argument("--interval",type=float,default=10.0,help="Table 5 paper default is 10 sec")
    p.add_argument("--count",type=int,default=10)
    p.add_argument("--capacity-mbps",type=float,default=10.0)
    p.add_argument("--out",default="results/qnm_live_port_queue.csv")
    p.add_argument("--flow-out",default="results/qnm_live_flows.csv")
    a=p.parse_args()
    if a.interval<=0 or a.count<2 or a.capacity_mbps<=0: p.error("interval/capacity must be positive and count >= 2")
    client=RyuCollector(a.url); rows=[]; flow_rows=[]
    for sample in range(a.count):
        for dpid in client.switches():
            for flow in client.flow_stats(dpid):
                flow_rows.append({"sample":sample,"dpid":dpid,
                    "table_id":flow.get("table_id"),"priority":flow.get("priority"),
                    "packet_count":flow.get("packet_count"),"byte_count":flow.get("byte_count"),
                    "duration_sec":flow.get("duration_sec"),"match_json":json.dumps(flow.get("match",{}),sort_keys=True)})
            port_rows=client.poll_port_metrics(dpid,a.capacity_mbps)
            for port in port_rows:
                qrows=client.poll_queue_rates(dpid,port["port_no"],port["tx_rate_mbps"])
                if not qrows:
                    rows.append({"sample":sample,"dpid":dpid,**port,"queue_id":None,
                                 "queue_tx_rate_mbps":None,"queue_tx_rate_pct_of_port":None})
                for q in qrows:
                    rows.append({"sample":sample,"dpid":dpid,**port,**{
                        "queue_id":q["queue_id"],"queue_tx_rate_mbps":q["tx_rate_mbps"],
                        "queue_tx_rate_pct_of_port":q["tx_rate_pct_of_port"]}})
        if sample<a.count-1: time.sleep(a.interval)
    if not rows: raise SystemExit("No port counter deltas collected. Check Ryu REST, switch connectivity, and poll count.")
    write_csv(a.out,rows); write_csv(a.flow_out,flow_rows)
    print(f"Saved {len(rows)} live port/queue rows to {a.out}")
    print(f"Saved {len(flow_rows)} live flow-stat rows to {a.flow_out}")
    print("Port counters do not directly provide end-to-end delay or packet loss; collect active/LLDP probes separately.")
if __name__=="__main__": main()
