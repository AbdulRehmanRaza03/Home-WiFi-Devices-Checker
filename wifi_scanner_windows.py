"""
WiFi Network Scanner - Windows Native Version
No external packet capture needed - uses Windows ARP command
"""

import subprocess
import socket
import requests
import re
from prettytable import PrettyTable
import time
import sys

def parse_arp_output():
    """Parse Windows ARP table"""
    try:
        result = subprocess.run(['arp', '-a'], capture_output=True, text=True)
        devices = []
        
        # Parse ARP table output
        for line in result.stdout.split('\n'):
            # Look for lines with IP and MAC format
            match = re.search(r'(\d+\.\d+\.\d+\.\d+)\s+([0-9a-f]{2}-[0-9a-f]{2}-[0-9a-f]{2}-[0-9a-f]{2}-[0-9a-f]{2}-[0-9a-f]{2})', line, re.I)
            if match:
                ip = match.group(1)
                mac = match.group(2).replace('-', ':')  # Convert to : format
                
                # Skip gateway and broadcast
                if not (ip.endswith('.0') or ip.endswith('.1') or ip.endswith('.255')):
                    devices.append({
                        'ip': ip,
                        'mac': mac
                    })
        
        return devices
    except Exception as e:
        print(f"Error parsing ARP: {e}")
        return []

def get_vendor(mac):
    """Get vendor name from MAC"""
    try:
        url = f"https://api.macvendors.com/{mac}"
        response = requests.get(url, timeout=2)
        vendor = response.text.strip()
        return vendor[:40] if vendor and vendor != "Unknown vendor" else "Unknown"
    except:
        return "Unknown"

def get_hostname(ip):
    """Get hostname from IP"""
    try:
        return socket.gethostbyaddr(ip)[0][:35]
    except:
        try:
            # Fallback: try using nslookup
            result = subprocess.run(['nslookup', ip], capture_output=True, text=True, timeout=2)
            if "Name:" in result.stdout:
                match = re.search(r'Name:\s+(.+)', result.stdout)
                if match:
                    return match.group(1).strip()[:35]
        except:
            pass
        return "Unknown"

def scan_network(ip_range=None):
    """Scan network using Windows ARP table"""
    print("📡 Reading network devices from ARP table...")
    
    devices = parse_arp_output()
    
    if not devices:
        print("⚠️  No devices found in ARP table yet.")
        print("ℹ️  Devices appear in ARP table after they communicate.")
        return []
    
    # Get additional info for each device
    enriched_devices = []
    for i, device in enumerate(devices, 1):
        print(f"  [{i}/{len(devices)}] Fetching info for {device['ip']}...", end='\r')
        device['vendor'] = get_vendor(device['mac'])
        device['hostname'] = get_hostname(device['ip'])
        enriched_devices.append(device)
    
    print(" " * 60, end='\r')  # Clear progress
    return sorted(enriched_devices, key=lambda x: x['ip'])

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

    print("\n" + str(table))

def run_once():
    """Single scan"""
    print("\n" + "="*80)
    print("🌐 WiFi Network Scanner - Windows Version")
    print("="*80)
    devices = scan_network()
    display_table(devices)
    print(f"\n✅ Found {len(devices)} device(s)\n")
    return devices

def run_live(interval=10):
    """Live monitoring"""
    print("\n" + "="*80)
    print("🌐 WiFi Network Scanner - LIVE MONITORING")
    print("="*80)
    print(f"🔴 Scanning every {interval} seconds...")
    print("Press Ctrl+C to stop\n")
    
    try:
        while True:
            print(f"\n⏰ Scan at {time.strftime('%H:%M:%S')}")
            print("="*80)
            devices = scan_network()
            display_table(devices)
            print(f"✅ Found {len(devices)} device(s)")
            print(f"⏳ Next scan in {interval} seconds... (Ctrl+C to stop)")
            time.sleep(interval)
    except KeyboardInterrupt:
        print("\n\n🛑 Live monitoring stopped")

if __name__ == "__main__":
    try:
        if len(sys.argv) > 1:
            if sys.argv[1] == "live":
                interval = int(sys.argv[2]) if len(sys.argv) > 2 else 10
                run_live(interval)
            else:
                print("Usage:")
                print("  python wifi_scanner_windows.py        # Single scan")
                print("  python wifi_scanner_windows.py live   # Live monitoring (10s)")
                print("  python wifi_scanner_windows.py live 5 # Live monitoring (5s)")
        else:
            run_once()
    except Exception as e:
        print(f"❌ Error: {e}")
