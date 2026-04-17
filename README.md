# SDN Path Tracing Tool (Mininet + Ryu)

## Overview

This project implements an SDN path tracing system using:

- Mininet network emulator
- Ryu SDN controller
- OpenFlow 1.3

The controller dynamically learns host locations and traces packet paths across switches.

Example output:

[PATH TRACE] h1 -> s1 -> s2 -> s3 -> h2

---

## Network Topology

Hosts:
h1, h2, h3

Switches:
s1, s2, s3, s4

Controller:
Ryu (OpenFlow 1.3)

---

## Installation

Install dependencies:

sudo apt update
sudo apt install mininet
pip install ryu

---

## Run Project

Controller:

export PYTHONPATH=$PYTHONPATH:~/ryu
python3 ~/ryu/bin/ryu-manager controller/path_tracer.py

Topology:

sudo python3 topology/custom_topology.py

---

## Test Commands

Ping test:

h1 ping h2 -c 4

Flow table:

sh ovs-ofctl -O OpenFlow13 dump-flows s1

---

## Expected Output

[PATH TRACE] h1 -> s1 -> s2 -> s3 -> h2

---

## Proof of Execution

Screenshots included in the `results/` folder.

- ping_test.png
- flow_table.png
- path_trace.png

---

## Technologies Used

- Python
- Ryu Controller
- Mininet
- OpenFlow 1.3
