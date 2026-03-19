"""
WiFi Network Scanner - CLI Version
Real-time network monitoring with vendor detection
"""

from scapy.all import ARP, Ether, srp
from prettytable import PrettyTable
import requests
import socket
import time
import sys

def get_vendor(mac):
    """Get vendor/company name from MAC address"""
    try:
        url = f"https://api.macvendors.com/{mac}"
        response = requests.get(url, timeout=2)
        return response.text[:40]  # Limit length
    except:
        return "Unknown"

def get_hostname(ip):
    """Get hostname from IP address"""
    try:
        return socket.gethostbyaddr(ip)[0]
    except:
        return "Unknown"

def scan_network(ip_range):
    """Scan network using ARP protocol"""
    try:
        arp = ARP(pdst=ip_range)
        ether = Ether(dst="ff:ff:ff:ff:ff:ff")
        packet = ether / arp

        result = srp(packet, timeout=3, verbose=0)[0]

        devices = []

        for sent, received in result:
            devices.append({
                'ip': received.psrc,
                'mac': received.hwsrc,
                'vendor': get_vendor(received.hwsrc),
                'hostname': get_hostname(received.psrc)
            })

        return sorted(devices, key=lambda x: x['ip'])
    except Exception as e:
        print(f"❌ Scan error: {e}")
        return []

def display_table(devices):
    """Display devices in formatted table"""
    table = PrettyTable()
    table.field_names = ["IP Address", "MAC Address", "Vendor/Company", "Device Name"]
    table.align["IP Address"] = "l"
    table.align["MAC Address"] = "l"
    table.align["Vendor/Company"] = "l"
    table.align["Device Name"] = "l"

    if not devices:
        print("❌ No devices found!")
        return

    for device in devices:
        table.add_row([
            device['ip'],
            device['mac'],
            device['vendor'],
            device['hostname']
        ])

    print(table)

def run_once(ip_range):
    """Single scan"""
    print(f"\n🔍 Scanning network: {ip_range}")
    devices = scan_network(ip_range)
    display_table(devices)
    print(f"✅ Found {len(devices)} device(s)\n")
    return devices

def run_live(ip_range, interval=10):
    """Live monitoring with auto-refresh"""
    print(f"\n🔴 LIVE MONITORING - Scanning every {interval} seconds...")
    print("Press Ctrl+C to stop\n")
    
    try:
        while True:
            print(f"\n⏰ Scan at {time.strftime('%H:%M:%S')}")
            devices = scan_network(ip_range)
            display_table(devices)
            print(f"✅ Found {len(devices)} device(s)")
            print(f"⏳ Next scan in {interval} seconds...")
            time.sleep(interval)
    except KeyboardInterrupt:
        print("\n\n🛑 Live monitoring stopped")

if __name__ == "__main__":
    ip_range = "192.168.1.1/24"
    
    if len(sys.argv) > 1:
        if sys.argv[1] == "live":
            interval = int(sys.argv[2]) if len(sys.argv) > 2 else 10
            run_live(ip_range, interval)
        elif sys.argv[1].startswith("192.") or sys.argv[1].startswith("10."):
            ip_range = sys.argv[1]
            run_once(ip_range)
        else:
            print("Usage:")
            print("  python wifi_scanner_cli.py              # Single scan")
            print("  python wifi_scanner_cli.py live        # Live monitoring (10s)") 
            print("  python wifi_scanner_cli.py live 5      # Live monitoring (5s)")
            print("  python wifi_scanner_cli.py 10.0.0.1/24 # Custom network")
    else:
        run_once(ip_range)
