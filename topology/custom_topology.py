"""
=============================================================================
  Custom SDN Topology  —  custom_topology.py
=============================================================================
  TOPOLOGY DIAGRAM:
                        10.0.0.1            10.0.0.2
                          h1                  h2
                          |                    |
                        (s1:1)              (s3:2)
                           s1 ---(s1:2/s2:1)--- s2 ---(s2:2/s3:1)--- s3
                           |
                        (s1:3/s4:1)
                           s4
                           |
                        (s4:2)
                          h3
                        10.0.0.3

  Switch DPIDs:  s1=1, s2=2, s3=3, s4=4
  Link port assignments (match TOPO_LINKS in controller):
    s1: port1=h1, port2=s2, port3=s4
    s2: port1=s1, port2=s3
    s3: port1=s2, port2=h2
    s4: port1=s1, port2=h3

  OpenFlow version: 1.3
  Controller: 127.0.0.1:6633
=============================================================================
"""

from mininet.net import Mininet
from mininet.node import RemoteController, OVSKernelSwitch
from mininet.cli import CLI
from mininet.log import setLogLevel, info
from mininet.link import TCLink
import time
import subprocess
import sys


# ---------------------------------------------------------------------------
def build_topology():
    """Construct and return a configured Mininet instance."""

    net = Mininet(
        controller=RemoteController,
        switch=OVSKernelSwitch,
        link=TCLink,
        autoSetMacs=True,   # auto-assign MACs: 00:00:00:00:00:01, etc.
        autoStaticArp=False,
    )

    # ── Controller ──────────────────────────────────────────────────────────
    info("*** Adding Ryu controller\n")
    c0 = net.addController(
        "c0",
        controller=RemoteController,
        ip="127.0.0.1",
        port=6633,
    )

    # ── Hosts ────────────────────────────────────────────────────────────────
    info("*** Adding hosts\n")
    h1 = net.addHost("h1", ip="10.0.0.1/24", mac="00:00:00:00:00:01")
    h2 = net.addHost("h2", ip="10.0.0.2/24", mac="00:00:00:00:00:02")
    h3 = net.addHost("h3", ip="10.0.0.3/24", mac="00:00:00:00:00:03")

    # ── Switches ─────────────────────────────────────────────────────────────
    info("*** Adding switches\n")
    s1 = net.addSwitch("s1", dpid="0000000000000001",
                        protocols="OpenFlow13")
    s2 = net.addSwitch("s2", dpid="0000000000000002",
                        protocols="OpenFlow13")
    s3 = net.addSwitch("s3", dpid="0000000000000003",
                        protocols="OpenFlow13")
    s4 = net.addSwitch("s4", dpid="0000000000000004",
                        protocols="OpenFlow13")

    # ── Links (order determines port numbers!) ──────────────────────────────
    info("*** Adding links\n")
    #  h1 — s1  (s1 port 1)
    net.addLink(h1, s1, bw=100, delay="1ms")

    #  s1 — s2  (s1 port 2, s2 port 1)
    net.addLink(s1, s2, bw=100, delay="2ms")

    #  s2 — s3  (s2 port 2, s3 port 1)
    net.addLink(s2, s3, bw=100, delay="2ms")

    #  h2 — s3  (s3 port 2)
    net.addLink(h2, s3, bw=100, delay="1ms")

    #  s1 — s4  (s1 port 3, s4 port 1)
    net.addLink(s1, s4, bw=100, delay="2ms")

    #  h3 — s4  (s4 port 2)
    net.addLink(h3, s4, bw=100, delay="1ms")

    return net


# ---------------------------------------------------------------------------
def configure_ovs(net):
    """Force all switches to OpenFlow 1.3 after net.start()."""
    info("*** Configuring OVS switches for OpenFlow 1.3\n")
    for sw_name in ["s1", "s2", "s3", "s4"]:
        sw = net.get(sw_name)
        sw.cmd(f"ovs-vsctl set bridge {sw_name} protocols=OpenFlow13")
        sw.cmd(f"ovs-vsctl set-controller {sw_name} tcp:127.0.0.1:6633")
    time.sleep(1)


# ---------------------------------------------------------------------------
def print_banner():
    info("\n")
    info("=" * 60 + "\n")
    info("  SDN PATH TRACER — Custom Topology Ready\n")
    info("=" * 60 + "\n")
    info("  Hosts  : h1=10.0.0.1  h2=10.0.0.2  h3=10.0.0.3\n")
    info("  Switches: s1  s2  s3  s4\n")
    info("  Controller: 127.0.0.1:6633  (OpenFlow 1.3)\n")
    info("=" * 60 + "\n")
    info("  Useful CLI commands:\n")
    info("    pingall              — test all-pair connectivity\n")
    info("    h1 ping h2 -c 4     — ping h1→h2\n")
    info("    h1 iperf -s &        — start iperf server on h1\n")
    info("    h2 iperf -c 10.0.0.1 — throughput h2→h1\n")
    info("    sh ovs-ofctl dump-flows s1  — show s1 flow table\n")
    info("=" * 60 + "\n")


# ---------------------------------------------------------------------------
def main():
    setLogLevel("info")

    net = build_topology()

    info("*** Starting network\n")
    net.start()

    configure_ovs(net)

    # Brief pause so the controller can connect and push table-miss rules
    info("*** Waiting for controller connection (3 s) ...\n")
    time.sleep(3)

    print_banner()

    # Drop into interactive Mininet CLI
    CLI(net)

    info("*** Stopping network\n")
    net.stop()


if __name__ == "__main__":
    main()

