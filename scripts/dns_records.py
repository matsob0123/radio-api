"""Print exact suggested DNS records without changing any DNS configuration."""
import argparse
import ipaddress
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "radio_api"))
from protocols import profiles

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("ip", type=ipaddress.IPv4Address)
p.add_argument("--profile", choices=["all", "airable", "frontier", "vtuner"], default="all")
p.add_argument("--format", choices=["adguard", "hosts", "dnsmasq"], default="hosts")
a = p.parse_args()
data = profiles()
for group, hosts in data.items():
    if group == "do_not_rewrite" or (a.profile != "all" and not group.startswith(a.profile)):
        continue
    for host in hosts:
        if a.format == "adguard":
            print(f"- domain: {host}\n  answer: {a.ip}")
        elif a.format == "dnsmasq":
            print(f"host-record={host},{a.ip}")
        else:
            print(f"{a.ip} {host}")
