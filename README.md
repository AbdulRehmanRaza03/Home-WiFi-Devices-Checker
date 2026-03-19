📡 WiFi NETWORK SCANNER
======================

✨ Features:
✅ Real-time device scanning on local network
✅ MAC address detection
✅ Vendor/Company identification (Samsung, Apple, etc.)
✅ Device hostname resolution
✅ Live auto-refresh monitoring
✅ Beautiful table formatting
✅ GUI & CLI versions

📦 Installation:
pip install -r requirements.txt

🚀 Usage:

1️⃣ CLI VERSION (Command Line)
   
   Single scan:
   python wifi_scanner_cli.py
   
   Live monitoring (10 second refresh):
   python wifi_scanner_cli.py live
   
   Live monitoring with custom interval:
   python wifi_scanner_cli.py live 5
   
   Custom network range:
   python wifi_scanner_cli.py 10.0.0.1/24

2️⃣ GUI VERSION (Beautiful Interface)
   
   python wifi_scanner_gui.py
   
   Features:
   - 🔍 Scan Now - Single scan
   - 🔴 Start Live - Continuous monitoring
   - ⏹️ Stop - Stop scanning
   - 🗑️ Clear - Clear output
   - Customizable network range and scan interval

📋 Output Shows:
✓ IP Address
✓ MAC Address  
✓ Vendor/Company Name
✓ Device Hostname

⚙️ Default Settings:
- Network: 192.168.1.1/24 (your local WiFi)
- Scan Timeout: 3 seconds
- Live Interval: 10 seconds (adjustable)

💡 Tips:
- Run with admin/sudo privileges for best results
- API calls may take 1-2 seconds per device
- Works on Windows, Mac, Linux

🔧 Requirements:
- Python 3.6+
- scapy (network scanning)
- prettytable (formatted output)
- requests (vendor lookup)

Made with ❤️ for WiFi monitoring
