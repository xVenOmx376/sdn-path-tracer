#!/bin/bash

echo "Cleaning Mininet..."
sudo mn -c

echo "Starting Ryu controller..."
export PYTHONPATH=$PYTHONPATH:~/ryu
python3 ~/ryu/bin/ryu-manager controller/path_tracer.py &
sleep 3

echo "Starting topology..."
sudo python3 topology/custom_topology.py
