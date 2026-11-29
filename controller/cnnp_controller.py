import json
import os
import time
from datetime import datetime

from ryu.base import app_manager
from ryu.controller import ofp_event
from ryu.controller.handler import (
    CONFIG_DISPATCHER, MAIN_DISPATCHER, DEAD_DISPATCHER,
    set_ev_cls
)
from ryu.ofproto import ofproto_v1_3
from ryu.lib import hub
from ryu.lib.packet import packet, ethernet
from ryu.lib.packet import ether_types
from ryu.topology import event
from ryu.topology.api import get_link, get_switch
from ryu.app.wsgi import ControllerBase, WSGIApplication, route
from webob import Response


class CNNPController(app_manager.RyuApp):

    _CONTEXTS = {'wsgi': WSGIApplication}

    OFP_VERSIONS = [ofproto_v1_3.OFP_VERSION]

    def __init__(self, *args, **kwargs):
        super(CNNPController, self).__init__(*args, **kwargs)

        wsgi = kwargs['wsgi']
        wsgi.register(CNNPRestController, {'cnnnp_controller': self})

        self.datapaths = {}
        self.mac_to_port = {}
        self.topology = []
        self.statistics = {}

        os.makedirs("controller/logs", exist_ok=True)

        self.monitor_thread = hub.spawn(self._monitor)

        self.logger.info("CNNP Custom Controller initialized")

    @set_ev_cls(ofp_event.EventOFPStateChange,
                [MAIN_DISPATCHER, DEAD_DISPATCHER])
    def state_change(self, ev):
        datapath = ev.datapath

        if ev.state == MAIN_DISPATCHER:
            self.datapaths[datapath.id] = datapath
            self.logger.info("Switch %s connected", datapath.id)

        elif ev.state == DEAD_DISPATCHER:
            self.datapaths.pop(datapath.id, None)
            self.logger.info("Switch %s disconnected", datapath.id)

    @set_ev_cls(ofp_event.EventOFPSwitchFeatures,
                CONFIG_DISPATCHER)
    def switch_features(self, ev):
        datapath = ev.msg.datapath
        parser = datapath.ofproto_parser
        ofproto = datapath.ofproto

        match = parser.OFPMatch()

        actions = [
            parser.OFPActionOutput(
                ofproto.OFPP_CONTROLLER,
                ofproto.OFPCML_NO_BUFFER
            )
        ]

        instructions = [
            parser.OFPInstructionActions(
                ofproto.OFPIT_APPLY_ACTIONS,
                actions
            )
        ]

        mod = parser.OFPFlowMod(
            datapath=datapath,
            priority=0,
            match=match,
            instructions=instructions
        )

        datapath.send_msg(mod)

        self.logger.info(
            "OpenFlow 1.3 switch initialized: %s", datapath.id
        )

    @set_ev_cls(ofp_event.EventOFPPacketIn, MAIN_DISPATCHER)
    def packet_in(self, ev):
        msg = ev.msg
        datapath = msg.datapath
        parser = datapath.ofproto_parser
        ofproto = datapath.ofproto

        dpid = datapath.id
        in_port = msg.match["in_port"]

        pkt = packet.Packet(msg.data)
        eth = pkt.get_protocol(ethernet.ethernet)

        if eth is None:
            return

        if eth.ethertype == ether_types.ETH_TYPE_LLDP:
            return

        dst = eth.dst
        src = eth.src

        self.mac_to_port.setdefault(dpid, {})
        self.mac_to_port[dpid][src] = in_port

        out_port = self.mac_to_port[dpid].get(
            dst, ofproto.OFPP_FLOOD
        )

        actions = [parser.OFPActionOutput(out_port)]

        if out_port != ofproto.OFPP_FLOOD:
            match = parser.OFPMatch(
                in_port=in_port,
                eth_dst=dst,
                eth_src=src
            )

            mod = parser.OFPFlowMod(
                datapath=datapath,
                priority=1,
                match=match,
                instructions=[
                    parser.OFPInstructionActions(
                        ofproto.OFPIT_APPLY_ACTIONS,
                        actions
                    )
                ]
            )

            datapath.send_msg(mod)

        data = None if msg.buffer_id != ofproto.OFP_NO_BUFFER else msg.data

        out = parser.OFPPacketOut(
            datapath=datapath,
            buffer_id=msg.buffer_id,
            in_port=in_port,
            actions=actions,
            data=data
        )

        datapath.send_msg(out)

    @set_ev_cls(event.EventSwitchEnter)
    def switch_enter(self, ev):
        self._save_topology()

    @set_ev_cls(event.EventLinkAdd)
    def link_add(self, ev):
        self._save_topology()

    @set_ev_cls(event.EventLinkDelete)
    def link_delete(self, ev):
        self._save_topology()


    def _port_between(self, source, destination):
        for link in self.topology:
            if (int(link["source"]) == int(source)
                    and int(link["destination"]) == int(destination)):
                return int(link["source_port"])
        raise ValueError(
            "No discovered link from switch %s to switch %s"
            % (source, destination)
        )

    def install_dqs_route(self, payload):
        nodes = [int(n) for n in payload["nodes"]]
        if len(nodes) < 2:
            raise ValueError("Route requires at least two switches")

        src_ip = payload["match"]["ipv4_src"]
        dst_ip = payload["match"]["ipv4_dst"]
        final_port = int(payload["final_out_port"])

        installed = []

        for index, dpid in enumerate(nodes):
            datapath = self.datapaths.get(dpid)
            if datapath is None:
                raise ValueError("Switch %s is not connected" % dpid)

            if index < len(nodes) - 1:
                out_port = self._port_between(dpid, nodes[index + 1])
            else:
                out_port = final_port

            parser = datapath.ofproto_parser
            ofproto = datapath.ofproto

            match = parser.OFPMatch(
                eth_type=0x0800,
                ipv4_src=src_ip,
                ipv4_dst=dst_ip
            )

            actions = [parser.OFPActionOutput(out_port)]

            instructions = [
                parser.OFPInstructionActions(
                    ofproto.OFPIT_APPLY_ACTIONS,
                    actions
                )
            ]

            flow = parser.OFPFlowMod(
                datapath=datapath,
                priority=100,
                match=match,
                instructions=instructions
            )

            datapath.send_msg(flow)

            installed.append({
                "dpid": dpid,
                "out_port": out_port
            })

            self.logger.info(
                "DQS ROUTE INSTALLED: %s -> %s via port %s",
                src_ip, dst_ip, dpid
            )

        return {
            "installed": True,
            "mode": "live_openflow",
            "flow_id": payload.get("flow_id"),
            "path_id": payload.get("path_id"),
            "nodes": nodes,
            "switch_rules": installed
        }

    def _save_topology(self):
        try:
            switches = get_switch(self, None)
            links = get_link(self, None)

            self.topology = [
                {
                    "source": link.src.dpid,
                    "source_port": link.src.port_no,
                    "destination": link.dst.dpid,
                    "destination_port": link.dst.port_no
                }
                for link in links
            ]

            result = {
                "timestamp": datetime.now().isoformat(),
                "switches": [s.dp.id for s in switches],
                "links": self.topology
            }

            with open("controller/logs/topology.json", "w") as f:
                json.dump(result, f, indent=4)

            self.logger.info(
                "Topology updated: %s switches, %s links",
                len(switches), len(links)
            )

        except Exception as e:
            self.logger.error("Topology discovery error: %s", e)

    def _monitor(self):
        while True:
            for datapath in list(self.datapaths.values()):
                parser = datapath.ofproto_parser
                ofproto = datapath.ofproto

                datapath.send_msg(
                    parser.OFPFlowStatsRequest(datapath)
                )

                datapath.send_msg(
                    parser.OFPPortStatsRequest(
                        datapath, 0, ofproto.OFPP_ANY
                    )
                )

                datapath.send_msg(
                    parser.OFPQueueStatsRequest(
                        datapath, 0, ofproto.OFPP_ANY,
                        ofproto.OFPQ_ALL
                    )
                )

            hub.sleep(5)

    @set_ev_cls(ofp_event.EventOFPFlowStatsReply, MAIN_DISPATCHER)
    def flow_stats(self, ev):
        dp = ev.msg.datapath

        flows = [
            {
                "priority": stat.priority,
                "packets": stat.packet_count,
                "bytes": stat.byte_count,
                "match": str(stat.match)
            }
            for stat in ev.msg.body
        ]

        self._save_stats(dp.id, "flows", flows)

    @set_ev_cls(ofp_event.EventOFPPortStatsReply, MAIN_DISPATCHER)
    def port_stats(self, ev):
        dp = ev.msg.datapath

        ports = [
            {
                "port": stat.port_no,
                "rx_packets": stat.rx_packets,
                "tx_packets": stat.tx_packets,
                "rx_bytes": stat.rx_bytes,
                "tx_bytes": stat.tx_bytes,
                "rx_dropped": stat.rx_dropped,
                "tx_dropped": stat.tx_dropped,
                "rx_errors": stat.rx_errors,
                "tx_errors": stat.tx_errors
            }
            for stat in ev.msg.body
        ]

        self._save_stats(dp.id, "ports", ports)

    @set_ev_cls(ofp_event.EventOFPQueueStatsReply, MAIN_DISPATCHER)
    def queue_stats(self, ev):
        dp = ev.msg.datapath

        queues = [
            {
                "port": stat.port_no,
                "queue_id": stat.queue_id,
                "tx_bytes": stat.tx_bytes,
                "tx_packets": stat.tx_packets,
                "tx_errors": stat.tx_errors
            }
            for stat in ev.msg.body
        ]

        self._save_stats(dp.id, "queues", queues)

    def _save_stats(self, dpid, category, values):
        self.statistics.setdefault(str(dpid), {})
        self.statistics[str(dpid)][category] = values

        result = {
            "timestamp": datetime.now().isoformat(),
            "switches": self.statistics
        }

        path = "controller/logs/qnm_openflow.json"

        with open(path, "w") as f:
            json.dump(result, f, indent=4)


class CNNPRestController(ControllerBase):

    def __init__(self, req, link, data, **config):
        super(CNNPRestController, self).__init__(
            req, link, data, **config
        )
        self.cnnp_controller = data["cnnnp_controller"]

    @route("dqsroute", "/dqs/route", methods=["POST"])
    def dqs_route(self, req, **kwargs):
        try:
            payload = json.loads(req.body.decode("utf-8"))
            result = self.cnnp_controller.install_dqs_route(payload)
            return Response(
                content_type="application/json",
                body=json.dumps(result).encode("utf-8")
            )
        except Exception as exc:
            self.cnnp_controller.logger.exception(
                "DQS route installation failed"
            )
            return Response(
                status=400,
                content_type="application/json",
                body=json.dumps({
                    "installed": False,
                    "error": str(exc)
                }).encode("utf-8")
            )
