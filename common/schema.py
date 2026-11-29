"""Canonical identifiers and typed records shared by DNC, QNM, DQS and controller."""
from dataclasses import dataclass, asdict, field
from typing import Any

FEATURES = ("protocol", "src_port", "des_port", "src_packets", "src_bytes", "des_packets", "des_bytes")
COS_NAMES = (
    "Network Control", "VoIP", "Multimedia Streaming Video", "Mission Critical Data",
    "Signaling", "Network Management (OAM)", "Transactional Data", "Bulk Data",
    "Scavenger (p2p)", "Best Effort",
)
COS_ID_TO_NAME = dict(enumerate(COS_NAMES))
COS_NAME_TO_ID = {v: k for k, v in COS_ID_TO_NAME.items()}
QUEUE_ID_BY_COS = {i: i for i in range(10)}
QUEUE_BW_KBPS = {0:500, 1:500, 2:1500, 3:500, 4:500, 5:500, 6:2000, 7:2000, 8:1500, 9:None}
QUEUE_DSCP = {0:48, 1:46, 2:34, 3:26, 4:24, 5:16, 6:18, 7:10, 8:8, 9:0}
COS_METADATA = {
    0: {"name":"Network Control","applications":"ICMP, NTP, ICMPv6, IGMP, RTP","phb":"CS6","dscp":48,"bandwidth_kbps":500},
    1: {"name":"VoIP","applications":"SkypeCall, WhatsAppVoice","phb":"EF","dscp":46,"bandwidth_kbps":500},
    2: {"name":"Multimedia Streaming Video","applications":"Youtube, AmazonVideo","phb":"AF41","dscp":34,"bandwidth_kbps":1500},
    3: {"name":"Mission Critical Data","applications":"DNS, LLMNR, DHCP, DHCPV6, NetBIOS","phb":"AF31","dscp":26,"bandwidth_kbps":500},
    4: {"name":"Signaling","applications":"TLS, QUIC, H323, STUN, SkypeCall, Signal","phb":"CS3","dscp":24,"bandwidth_kbps":500},
    5: {"name":"Network Management (OAM)","applications":"SSH, TELNET, SNMP, UPnP, SSDP, BJNP","phb":"CS2","dscp":16,"bandwidth_kbps":500},
    6: {"name":"Transactional Data","applications":"HTTP, HTTPS, RDP, TeamViewer","phb":"AF21","dscp":18,"bandwidth_kbps":2000},
    7: {"name":"Bulk Data","applications":"FTP, Backups, Email, Social Media, Instant messaging","phb":"AF11","dscp":10,"bandwidth_kbps":2000},
    8: {"name":"Scavenger (p2p)","applications":"BitTorrent, Gaming, Torrent, ApplePush","phb":"CS1","dscp":8,"bandwidth_kbps":1500},
    9: {"name":"Best Effort","applications":"Unclassified Traffic, SSDP, UPnP, Broadcast, Mining","phb":"BE","dscp":0,"bandwidth_kbps":None},
}

@dataclass(frozen=True)
class FlowRecord:
    flow_id: str
    features: dict[str, float]
    cos_id: int | None = None
    flow_type: str | None = None

@dataclass(frozen=True)
class PathMetrics:
    available_bandwidth_mbps: float
    delay_ms: float
    packet_loss_pct: float
    dropped_packets_pct: float
    queue_rates_pct: tuple[float, ...]
    utilization_pct: float = 0.0
    throughput_mbps: float = 0.0
    hop_count: int = 1

    def to_dict(self):
        return asdict(self)

@dataclass(frozen=True)
class PathCandidate:
    path_id: str
    nodes: tuple[str, ...]
    metrics: PathMetrics

@dataclass(frozen=True)
class RoutingDecision:
    flow_id: str
    cos_id: int
    path_id: str
    nodes: tuple[str, ...]
    action_index: int
    queue_id: int
    policy: str
    source: str
    metrics: dict[str, Any]
    match: dict[str, Any] = field(default_factory=dict)
