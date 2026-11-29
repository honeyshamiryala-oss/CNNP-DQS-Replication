from abc import ABC,abstractmethod

class ControllerAdapter(ABC):
    @abstractmethod
    def install_route(self,decision): ...

class SimulatedController(ControllerAdapter):
    def __init__(self): self.installed=[]
    def install_route(self,decision):
        self.installed.append(decision)
        return {"installed":True,"mode":"simulation","flow_id":decision.flow_id,"path_id":decision.path_id}

class RyuRESTController(ControllerAdapter):
    def __init__(self,base_url="http://127.0.0.1:8080",timeout=3):
        self.base=base_url.rstrip("/"); self.timeout=float(timeout)
    def install_route(self,decision):
        import requests
        from integration.adapters import to_dpid
        match=dict(decision.match or {})
        if not match.get("ipv4_src") or not match.get("ipv4_dst"):
            raise ValueError("Live route installation requires ipv4_src and ipv4_dst in decision.match")
        if "final_out_port" not in match:
            raise ValueError("Live route installation requires destination switch final_out_port in decision.match")
        payload={"flow_id":decision.flow_id,"cos_id":decision.cos_id,"queue_id":decision.queue_id,
                 "nodes":[to_dpid(n) for n in decision.nodes],"path_id":decision.path_id,
                 "match":match,"final_out_port":int(match["final_out_port"])}
        response=requests.post(self.base+"/dqs/route",json=payload,timeout=self.timeout)
        response.raise_for_status()
        return response.json()
