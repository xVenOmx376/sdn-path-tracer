import os

print("Running test scenarios...\n")

print("Ping test")
os.system("h1 ping h2 -c 4")

print("\nThroughput test")
os.system("h1 iperf -s &")
os.system("h2 iperf -c 10.0.0.1")

print("\nFlow table inspection")
os.system("sh ovs-ofctl -O OpenFlow13 dump-flows s1")
