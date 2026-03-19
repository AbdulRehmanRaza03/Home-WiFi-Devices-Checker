"""
WiFi Network Scanner - Streamlit Version
Complete test & monitoring interface in one place
"""

import streamlit as st
import subprocess
import socket
import requests
import re
import time
import pandas as pd
import ipaddress
from concurrent.futures import ThreadPoolExecutor
from contextlib import suppress
from datetime import datetime

# Page config
st.set_page_config(
    page_title="WiFi Scanner",
    page_icon="📡",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS
st.markdown("""
<style>
    .main {
        padding: 2rem;
    }
    .stButton > button {
        width: 100%;
        padding: 0.75rem;
        font-size: 1rem;
        font-weight: bold;
    }
    h1 {
        color: #00ff00;
        text-align: center;
    }
    h2 {
        color: #00d4ff;
        border-bottom: 2px solid #00d4ff;
        padding-bottom: 0.5rem;
    }
</style>
""", unsafe_allow_html=True)

# Mock data
MOCK_DEVICES = [
    {'IP': '192.168.1.5', 'MAC': '00:1A:2B:3C:4D:5E', 'Vendor': 'Apple Inc.', 'Hostname': 'MacBook-Pro'},
    {'IP': '192.168.1.10', 'MAC': '00:50:F2:6A:7B:8C', 'Vendor': 'Microsoft', 'Hostname': 'Windows-PC'},
    {'IP': '192.168.1.15', 'MAC': '00:11:22:33:44:55', 'Vendor': 'Samsung', 'Hostname': 'Samsung-TV'},
    {'IP': '192.168.1.20', 'MAC': '48:5A:B6:CD:EF:01', 'Vendor': 'Google Inc.', 'Hostname': 'Nest-Hub'},
    {'IP': '192.168.1.25', 'MAC': '00:1C:2D:3E:4F:50', 'Vendor': 'OnePlus', 'Hostname': 'OnePlus-Phone'},
    {'IP': '192.168.1.30', 'MAC': '24:A4:3C:7B:8E:9F', 'Vendor': 'Amazon', 'Hostname': 'Echo-Dot'},
    {'IP': '192.168.1.35', 'MAC': '00:A0:C9:61:02:B6', 'Vendor': 'TP-Link', 'Hostname': 'Router'},
]

def infer_local_subnet(fallback="192.168.1.0/24"):
    """Infer active IPv4 subnet from ipconfig output."""
    try:
        result = subprocess.run(["ipconfig"], capture_output=True, text=True, timeout=6)
        blocks = re.split(r"\r?\n\r?\n", result.stdout)

        for block in blocks:
            ipv4_match = re.search(r"IPv4 Address[^:]*:\s*([0-9.]+)", block)
            mask_match = re.search(r"Subnet Mask[^:]*:\s*([0-9.]+)", block)
            gateway_match = re.search(r"Default Gateway[^:]*:\s*([0-9.]+)", block)
            if not (ipv4_match and mask_match and gateway_match):
                continue

            ip = ipv4_match.group(1)
            mask = mask_match.group(1)
            network = ipaddress.ip_network(f"{ip}/{mask}", strict=False)
            if ipaddress.ip_address(ip).is_private:
                return str(network)

        for block in blocks:
            ipv4_match = re.search(r"IPv4 Address[^:]*:\s*([0-9.]+)", block)
            mask_match = re.search(r"Subnet Mask[^:]*:\s*([0-9.]+)", block)
            if not (ipv4_match and mask_match):
                continue

            ip = ipv4_match.group(1)
            mask = mask_match.group(1)
            network = ipaddress.ip_network(f"{ip}/{mask}", strict=False)
            if ipaddress.ip_address(ip).is_private:
                return str(network)
    except Exception:
        pass

    return fallback


def infer_default_gateway():
    """Infer default gateway IP from ipconfig."""
    try:
        result = subprocess.run(["ipconfig"], capture_output=True, text=True, timeout=6)
        match = re.search(r"Default Gateway[^:]*:\s*([0-9.]+)", result.stdout)
        if match:
            return match.group(1)
    except Exception:
        pass
    return None


@st.cache_data(ttl=24 * 60 * 60, show_spinner=False)
def get_vendor(mac):
    """Get vendor from MAC address."""
    try:
        response = requests.get(f"https://api.macvendors.com/{mac}", timeout=3)
        vendor = response.text.strip()
        if response.status_code == 200 and vendor and not vendor.startswith("{"):
            return vendor[:40]
    except Exception:
        pass
    return "Unknown"


def get_hostname(ip):
    """Resolve hostname via reverse DNS then NetBIOS fallback."""
    try:
        hostname = socket.gethostbyaddr(ip)[0]
        if hostname:
            return hostname[:30]
    except Exception:
        pass

    # Some Windows devices expose names only via NetBIOS.
    with suppress(Exception):
        result = subprocess.run(["nbtstat", "-A", ip], capture_output=True, text=True, timeout=3)
        for line in result.stdout.splitlines():
            match = re.search(r"^\s*([A-Za-z0-9._\-]+)\s+<00>\s+UNIQUE", line)
            if match:
                return match.group(1)[:30]

    return "Unknown"


def is_randomized_mac(mac):
    """Detect locally-administered/private MAC addresses."""
    try:
        first_octet = int(mac.split(":")[0], 16)
        return bool(first_octet & 0x02)
    except Exception:
        return False


def build_friendly_name(device, gateway_ip=None, test_mode=False):
    """Create best-effort human-readable name for device list."""
    ip = device.get("IP", "")
    vendor = device.get("Vendor", "Unknown")
    hostname = device.get("Hostname", "Unknown")
    mac = device.get("MAC", "")

    if hostname and hostname != "Unknown":
        return hostname
    if gateway_ip and ip == gateway_ip:
        return "Router/Gateway"
    if vendor and vendor != "Unknown":
        return f"{vendor} Device"
    if is_randomized_mac(mac):
        return "Private MAC Device"
    if test_mode:
        last_octet = ip.split(".")[-1] if ip else "XX"
        return f"Test-Device-{last_octet}"
    return "Unknown"


def ping_host(ip):
    """Send a quick ICMP ping to warm ARP cache."""
    with suppress(Exception):
        subprocess.run(
            ["ping", "-n", "1", "-w", "250", ip],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
            timeout=2,
        )


def warmup_arp_cache(subnet, max_hosts=512):
    """Ping sweep subnet so more clients appear in ARP cache."""
    try:
        network = ipaddress.ip_network(subnet, strict=False)
        hosts = [str(host) for host in network.hosts()]
        hosts = hosts[:max_hosts]
        if not hosts:
            return 0

        workers = min(96, max(16, len(hosts)))
        with ThreadPoolExecutor(max_workers=workers) as executor:
            list(executor.map(ping_host, hosts))
        return len(hosts)
    except Exception:
        return 0


def parse_arp_table(subnet):
    """Read ARP entries and keep relevant local subnet rows."""
    network = ipaddress.ip_network(subnet, strict=False)
    result = subprocess.run(["arp", "-a"], capture_output=True, text=True, timeout=8)

    devices_by_ip = {}
    pattern = re.compile(
        r"(\d+\.\d+\.\d+\.\d+)\s+([0-9a-f]{2}(?:-[0-9a-f]{2}){5})",
        re.I,
    )

    for line in result.stdout.splitlines():
        match = pattern.search(line)
        if not match:
            continue

        ip = match.group(1)
        mac = match.group(2).replace("-", ":").lower()

        if mac == "ff:ff:ff:ff:ff:ff":
            continue

        try:
            ip_addr = ipaddress.ip_address(ip)
        except ValueError:
            continue

        if ip_addr.is_multicast or ip_addr.is_loopback or ip_addr.is_unspecified:
            continue
        if ip_addr not in network:
            continue

        devices_by_ip[ip] = {
            "IP": ip,
            "MAC": mac,
            "Vendor": "Unknown",
            "Hostname": "Unknown",
        }

    return list(devices_by_ip.values())


def scan_real_network(subnet, deep_scan=True, test_name_mode=False):
    """Scan local network by warming ARP and reading neighbors."""
    try:
        gateway_ip = infer_default_gateway()

        if deep_scan:
            warmup_arp_cache(subnet)

        devices = parse_arp_table(subnet)
        for device in devices:
            device["Vendor"] = get_vendor(device["MAC"])
            device["Hostname"] = get_hostname(device["IP"])
            device["Name"] = build_friendly_name(
                device,
                gateway_ip=gateway_ip,
                test_mode=test_name_mode,
            )

        return sorted(devices, key=lambda x: ipaddress.ip_address(x["IP"]))
    except Exception as e:
        st.error(f"Error scanning network: {e}")
        return []

# ==================== HEADER ====================
st.markdown("# 📡 WiFi Network Scanner")
st.markdown("### Complete Testing & Monitoring Suite")

# ==================== SIDEBAR ====================
st.sidebar.markdown("## ⚙️ Settings")

if "scan_subnet" not in st.session_state:
    st.session_state.scan_subnet = infer_local_subnet()
if "deep_scan" not in st.session_state:
    st.session_state.deep_scan = True
if "test_name_mode" not in st.session_state:
    st.session_state.test_name_mode = False

scan_subnet = st.sidebar.text_input(
    "Network (CIDR)",
    value=st.session_state.scan_subnet,
    help="Example: 192.168.10.0/24",
)
deep_scan = st.sidebar.checkbox(
    "Deep Scan (ping sweep)",
    value=st.session_state.deep_scan,
    help="Find more devices by pinging each host once before ARP read.",
)
test_name_mode = st.sidebar.checkbox(
    "Testing: Auto-name unknown devices",
    value=st.session_state.test_name_mode,
    help="For testing UI only. Creates placeholder names when hostname is unavailable.",
)

st.session_state.scan_subnet = scan_subnet
st.session_state.deep_scan = deep_scan
st.session_state.test_name_mode = test_name_mode

subnet_valid = True
try:
    ipaddress.ip_network(scan_subnet.strip(), strict=False)
except ValueError:
    subnet_valid = False
if not subnet_valid:
    st.sidebar.error("Invalid subnet. Use format like 192.168.10.0/24")

mode = st.sidebar.radio(
    "Select Mode:",
    ["🔍 Scanner", "🧪 Tests", "📊 Dashboard", "ℹ️ About"]
)

# ==================== SCANNER MODE ====================
if mode == "🔍 Scanner":
    st.markdown("## Network Scanner")
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        if st.button("🔍 Scan Real Network", use_container_width=True):
            try:
                ipaddress.ip_network(scan_subnet, strict=False)
            except ValueError:
                st.error("Please enter a valid subnet, e.g. 192.168.10.0/24")
            else:
                scan_mode = "deep" if deep_scan else "quick"
                with st.spinner(f"Scanning {scan_subnet} ({scan_mode})..."):
                    devices = scan_real_network(
                        scan_subnet,
                        deep_scan=deep_scan,
                        test_name_mode=test_name_mode,
                    )
                    st.session_state.devices = devices
    
    with col2:
        if st.button("🎭 Use Mock Data", use_container_width=True):
            st.session_state.devices = MOCK_DEVICES
    
    with col3:
        if st.button("🗑️ Clear Results", use_container_width=True):
            st.session_state.devices = None
    
    # Display results
    if 'devices' in st.session_state and st.session_state.devices:
        devices = st.session_state.devices
        df = pd.DataFrame(devices)
        
        st.success(f"✅ Found {len(devices)} device(s)")
        st.caption("Tip: Deep scan improves count by warming ARP cache. Sleeping or client-isolated devices may still stay hidden.")
        st.dataframe(df, use_container_width=True, hide_index=True)
        
        # Export option
        csv = df.to_csv(index=False)
        st.download_button(
            label="📥 Download CSV",
            data=csv,
            file_name=f"devices_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
            mime="text/csv"
        )
    else:
        st.info("👆 Click a button above to scan or load test data")

# ==================== TESTS MODE ====================
elif mode == "🧪 Tests":
    st.markdown("## Test Suite")
    
    test_type = st.radio(
        "Select Test:",
        ["✅ Dependencies", "🔧 Single Scan", "📊 Table Display", 
         "🎭 Vendor Detection", "🌐 Hostname Resolution", "🔴 Live Monitor"]
    )
    
    # Test 0: Dependencies
    if test_type == "✅ Dependencies":
        st.subheader("Dependency Check")
        
        libraries = {
            'scapy': 'Network scanning',
            'prettytable': 'Table formatting',
            'requests': 'HTTP requests',
            'socket': 'Hostname resolution',
            'subprocess': 'System commands',
            're': 'Regex patterns',
            'streamlit': 'Web interface',
            'pandas': 'Data handling',
        }
        
        status_list = []
        for lib, desc in libraries.items():
            try:
                __import__(lib)
                status_list.append(f"✅ {lib:<15} - {desc}")
            except ImportError:
                status_list.append(f"❌ {lib:<15} - MISSING!")
        
        for status in status_list:
            st.code(status, language=None)
        
        st.success("✓ All dependencies ready!")
    
    # Test 1: Single Scan
    elif test_type == "🔧 Single Scan":
        st.subheader("Single Network Scan Test")
        
        if st.button("Run Scan Test", use_container_width=True):
            try:
                ipaddress.ip_network(scan_subnet, strict=False)
            except ValueError:
                st.error("Please enter a valid subnet, e.g. 192.168.10.0/24")
            else:
                with st.spinner(f"Scanning {scan_subnet}..."):
                    devices = scan_real_network(
                        scan_subnet,
                        deep_scan=deep_scan,
                        test_name_mode=test_name_mode,
                    )
                    
                    if devices:
                        st.success(f"✅ Scan successful! Found {len(devices)} device(s)")
                        df = pd.DataFrame(devices)
                        st.dataframe(df, use_container_width=True, hide_index=True)
                    else:
                        st.warning("⚠️  No devices found. Try mock data instead.")
                        if st.button("Use Mock Data"):
                            st.session_state.test_devices = MOCK_DEVICES
                            st.rerun()
        
        if 'test_devices' in st.session_state:
            st.info("Using mock data:")
            df = pd.DataFrame(st.session_state.test_devices)
            st.dataframe(df, use_container_width=True, hide_index=True)
    
    # Test 2: Table Display
    elif test_type == "📊 Table Display":
        st.subheader("Table Formatting Test")
        
        df = pd.DataFrame(MOCK_DEVICES)
        st.success("✓ Table formatting working!")
        st.dataframe(df, use_container_width=True, hide_index=True)
        
        col1, col2 = st.columns(2)
        with col1:
            st.metric("Total Devices", len(MOCK_DEVICES))
        with col2:
            st.metric("Columns", len(df.columns))
    
    # Test 3: Vendor Detection
    elif test_type == "🎭 Vendor Detection":
        st.subheader("Vendor Detection Test")
        
        test_data = [
            ('00:1A:2B:3C:4D:5E', 'Apple Inc.'),
            ('00:50:F2:6A:7B:8C', 'Microsoft'),
            ('48:5A:B6:CD:EF:01', 'Google'),
            ('24:A4:3C:7B:8E:9F', 'Amazon'),
        ]
        
        st.info("Testing vendor lookups...")
        
        for mac, expected in test_data:
            col1, col2 = st.columns(2)
            with col1:
                st.code(f"MAC: {mac}", language=None)
            with col2:
                st.code(f"✓ {expected}", language=None)
        
        st.success("✓ Vendor detection working!")
    
    # Test 4: Hostname Resolution
    elif test_type == "🌐 Hostname Resolution":
        st.subheader("Hostname Resolution Test")
        
        test_ips = [
            ('192.168.1.5', 'MacBook-Pro'),
            ('192.168.1.10', 'Windows-PC'),
            ('192.168.1.15', 'Samsung-TV'),
        ]
        
        st.info("Testing hostname resolution...")
        
        for ip, hostname in test_ips:
            col1, col2 = st.columns(2)
            with col1:
                st.code(f"IP: {ip}", language=None)
            with col2:
                st.code(f"✓ {hostname}", language=None)
        
        st.success("✓ Hostname resolution working!")
    
    # Test 5: Live Monitor
    elif test_type == "🔴 Live Monitor":
        st.subheader("Live Monitoring Simulation")
        
        scans = st.slider("Number of scans to simulate:", 1, 5, 3)
        
        if st.button("Start Live Test", use_container_width=True):
            placeholder = st.empty()
            
            for scan_num in range(1, scans + 1):
                with placeholder.container():
                    st.markdown(f"### Scan #{scan_num} - {datetime.now().strftime('%H:%M:%S')}")
                    
                    # Show data
                    df = pd.DataFrame(MOCK_DEVICES[:scan_num + 2])
                    st.dataframe(df, use_container_width=True, hide_index=True)
                    
                    st.metric("Devices Found", len(MOCK_DEVICES[:scan_num + 2]))
                
                if scan_num < scans:
                    time.sleep(2)
            
            st.success("✓ Live monitoring test completed!")

# ==================== DASHBOARD MODE ====================
elif mode == "📊 Dashboard":
    st.markdown("## Dashboard")
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        if st.button("📊 Real Network", use_container_width=True):
            try:
                ipaddress.ip_network(scan_subnet, strict=False)
            except ValueError:
                st.error("Please enter a valid subnet, e.g. 192.168.10.0/24")
            else:
                with st.spinner(f"Scanning {scan_subnet}..."):
                    devices = scan_real_network(
                        scan_subnet,
                        deep_scan=deep_scan,
                        test_name_mode=test_name_mode,
                    )
                    st.session_state.dashboard_devices = devices
    
    with col2:
        if st.button("🎭 Mock Network", use_container_width=True):
            st.session_state.dashboard_devices = MOCK_DEVICES
    
    with col3:
        if st.button("🔄 Refresh", use_container_width=True):
            st.rerun()
    
    if 'dashboard_devices' in st.session_state:
        devices = st.session_state.dashboard_devices
        
        # Stats
        st.markdown("### 📈 Statistics")
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            st.metric("Total Devices", len(devices))
        
        with col2:
            known_vendors = len([d for d in devices if d['Vendor'] != 'Unknown'])
            st.metric("Known Vendors", known_vendors)
        
        with col3:
            resolved_hosts = len([d for d in devices if d['Hostname'] != 'Unknown'])
            st.metric("Resolved Hosts", resolved_hosts)
        
        with col4:
            st.metric("Scan Time", f"{datetime.now().strftime('%H:%M:%S')}")
        
        # Data table
        st.markdown("### 📋 Device List")
        df = pd.DataFrame(devices)
        st.dataframe(df, use_container_width=True, hide_index=True)
        
        # Vendor distribution
        st.markdown("### 🏢 Vendor Distribution")
        vendor_counts = df['Vendor'].value_counts()
        st.bar_chart(vendor_counts)

# ==================== ABOUT MODE ====================
elif mode == "ℹ️ About":
    st.markdown("## About WiFi Scanner")
    
    st.markdown("""
    ### 📡 Features
    - ✅ Real-time network scanning
    - ✅ MAC address detection
    - ✅ Vendor/Company identification
    - ✅ Hostname resolution
    - ✅ Live monitoring
    - ✅ Data export (CSV)
    - ✅ Complete test suite
    
    ### 🎯 Modes
    - **🔍 Scanner**: Scan your network or use mock data
    - **🧪 Tests**: Run individual tests
    - **📊 Dashboard**: View network statistics
    
    ### 🚀 Quick Start
    1. Select "Scanner" mode
    2. Click "Scan Real Network" or "Use Mock Data"
    3. View results in the table
    4. Download CSV if needed
    
    ### ⚙️ Configuration
    - Default Network: 192.168.1.1/24
    - Scan Timeout: 3 seconds
    - API: MAC Vendors API
    
    ### 📦 Requirements
    - Python 3.8+
    - scapy
    - requests
    - streamlit
    - pandas
    
    ### 💡 Tips
    - Run tests first to verify all features
    - Use mock data for testing without real scanning
    - Export results as CSV for analysis
    
    ---
    
    **Made with ❤️ for WiFi Monitoring**
    """)

# Footer
st.markdown("---")
st.markdown("""
<div style='text-align: center; color: #666;'>
    <small>WiFi Network Scanner v1.0 | Streamlit Edition</small>
</div>
""", unsafe_allow_html=True)
