"""
SDN Path Tracing Controller
---------------------------
This Ryu controller performs the following:

1. Learns host MAC addresses and their switch ports.
2. Installs OpenFlow forwarding rules dynamically.
3. Computes the path between hosts using BFS.
4. Logs the path taken by packets across switches.

Designed for:
Mininet + Ryu + OpenFlow 1.3
"""

from ryu.base import app_manager
from ryu.controller import ofp_event
from ryu.controller.handler import CONFIG_DISPATCHER, MAIN_DISPATCHER
from ryu.controller.handler import set_ev_cls
from ryu.ofproto import ofproto_v1_3
from ryu.lib.packet import packet, ethernet

import logging
from collections import deque
import time


# ------------------------------
# Logging configuration
# ------------------------------

logging.basicConfig(level=logging.INFO)
LOG = logging.getLogger("PathTracer")


# ------------------------------
# Hardcoded topology map
# ------------------------------
# Switch connections
# Format:
# switch : {neighbor_switch : output_port}

TOPO_LINKS = {
    1: {2: 2, 4: 3},
    2: {1: 1, 3: 2},
    3: {2: 1},
    4: {1: 1}
}


# ------------------------------
# Host learning tables
# ------------------------------

# MAC -> (switch_id, port)
HOST_LOCATIONS = {}

# MAC -> switch_id
MAC_TO_DPID = {}


# ==========================================================
# MAIN CONTROLLER CLASS
# ==========================================================

class PathTracerController(app_manager.RyuApp):

    # Use OpenFlow 1.3
    OFP_VERSIONS = [ofproto_v1_3.OFP_VERSION]

    def __init__(self, *args, **kwargs):
        super(PathTracerController, self).__init__(*args, **kwargs)

        # MAC learning table per switch
        self.mac_to_port = {}

        # Path logs
        self.path_log = []

        LOG.info("SDN PATH TRACER CONTROLLER STARTED")


    # ======================================================
    # Switch connection handler
    # ======================================================

    @set_ev_cls(ofp_event.EventOFPSwitchFeatures, CONFIG_DISPATCHER)
    def switch_features_handler(self, ev):

        datapath = ev.msg.datapath
        dpid = datapath.id

        ofproto = datapath.ofproto
        parser = datapath.ofproto_parser

        LOG.info("Switch s%s connected", dpid)

        self.mac_to_port.setdefault(dpid, {})

        # Default rule: send unknown packets to controller
        match = parser.OFPMatch()

        actions = [
            parser.OFPActionOutput(
                ofproto.OFPP_CONTROLLER,
                ofproto.OFPCML_NO_BUFFER
            )
        ]

        self.add_flow(datapath, 0, match, actions)


    # ======================================================
    # Packet-In handler
    # ======================================================

    @set_ev_cls(ofp_event.EventOFPPacketIn, MAIN_DISPATCHER)
    def packet_in_handler(self, ev):

        msg = ev.msg
        datapath = msg.datapath
        dpid = datapath.id

        ofproto = datapath.ofproto
        parser = datapath.ofproto_parser

        in_port = msg.match["in_port"]

        pkt = packet.Packet(msg.data)
        eth = pkt.get_protocols(ethernet.ethernet)[0]

        # Ignore LLDP packets
        if eth.ethertype == 0x88cc:
            return

        src_mac = eth.src
        dst_mac = eth.dst

        LOG.info("[PKT_IN] s%s port%s %s -> %s", dpid, in_port, src_mac, dst_mac)

        # -------------------------
        # MAC learning
        # -------------------------

        self.mac_to_port.setdefault(dpid, {})
        self.mac_to_port[dpid][src_mac] = in_port

        HOST_LOCATIONS[src_mac] = (dpid, in_port)
        MAC_TO_DPID[src_mac] = dpid


        # -------------------------
        # Determine output port
        # -------------------------

        if dst_mac in self.mac_to_port[dpid]:
            out_port = self.mac_to_port[dpid][dst_mac]
        else:
            out_port = ofproto.OFPP_FLOOD

        actions = [parser.OFPActionOutput(out_port)]


        # -------------------------
        # Install flow rule
        # -------------------------

        if out_port != ofproto.OFPP_FLOOD:

            match = parser.OFPMatch(
                in_port=in_port,
                eth_src=src_mac,
                eth_dst=dst_mac
            )

            self.add_flow(datapath, 10, match, actions)

            LOG.info(
                "[FLOW] s%s src=%s dst=%s in=%s out=%s",
                dpid, src_mac, dst_mac, in_port, out_port
            )


        # -------------------------
        # Compute path between hosts
        # -------------------------

        path = self.compute_path(src_mac, dst_mac)

        if path:

            switch_path = ["s" + str(d) for d in path]

            host_map = {
                "00:00:00:00:00:01": "h1",
                "00:00:00:00:00:02": "h2",
                "00:00:00:00:00:03": "h3"
            }

            full_path = []

            if src_mac in host_map:
                full_path.append(host_map[src_mac])

            full_path += switch_path

            if dst_mac in host_map:
                full_path.append(host_map[dst_mac])

            path_str = " -> ".join(full_path)

            hop_count = len(full_path) - 2
            path_str = f"{path_str} ({hop_count} hops)"

            LOG.info("[PATH TRACE] %s", path_str)

            # store path log
            self.path_log.append({
                "src": src_mac,
                "dst": dst_mac,
                "path": full_path,
                "timestamp": time.strftime("%H:%M:%S")
            })


        # -------------------------
        # Send packet out
        # -------------------------

        data = None
        if msg.buffer_id == ofproto.OFP_NO_BUFFER:
            data = msg.data

        out = parser.OFPPacketOut(
            datapath=datapath,
            buffer_id=msg.buffer_id,
            in_port=in_port,
            actions=actions,
            data=data
        )

        datapath.send_msg(out)


    # ======================================================
    # Install flow rule
    # ======================================================

    def add_flow(self, datapath, priority, match, actions):

        ofproto = datapath.ofproto
        parser = datapath.ofproto_parser

        instructions = [
            parser.OFPInstructionActions(
                ofproto.OFPIT_APPLY_ACTIONS,
                actions
            )
        ]

        flow_mod = parser.OFPFlowMod(
            datapath=datapath,
            priority=priority,
            match=match,
            instructions=instructions
        )

        datapath.send_msg(flow_mod)


    # ======================================================
    # Compute path using BFS
    # ======================================================

    def compute_path(self, src_mac, dst_mac):

        src = MAC_TO_DPID.get(src_mac)
        dst = MAC_TO_DPID.get(dst_mac)

        if src is None or dst is None:
            return []

        if src == dst:
            return [src]

        queue = deque([[src]])
        visited = {src}

        while queue:

            path = queue.popleft()
            node = path[-1]

            for neighbor in TOPO_LINKS.get(node, {}):

                if neighbor == dst:
                    return path + [neighbor]

                if neighbor not in visited:
                    visited.add(neighbor)
                    queue.append(path + [neighbor])

        return []
