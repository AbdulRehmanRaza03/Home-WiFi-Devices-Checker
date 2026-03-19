"""
WiFi Network Scanner - GUI Version (Tkinter)
Beautiful interface for network monitoring
"""

import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
import threading
import time
from scapy.all import ARP, Ether, srp
import requests
import socket

class WiFiScannerGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("WiFi Network Scanner 📡")
        self.root.geometry("1000x700")
        self.root.configure(bg="#2b2b2b")
        
        self.scanning = False
        self.live_scanning = False
        
        # Style
        style = ttk.Style()
        style.theme_use('clam')
        style.configure("Title.TLabel", font=("Arial", 14, "bold"), background="#2b2b2b", foreground="#00ff00")
        style.configure("TButton", font=("Arial", 10))
        
        self.setup_ui()
    
    def setup_ui(self):
        """Setup GUI elements"""
        
        # Header
        header = tk.Label(self.root, text="🌐 WiFi Network Scanner", 
                         font=("Arial", 16, "bold"), bg="#2b2b2b", fg="#00ff00")
        header.pack(pady=10)
        
        # Control Panel
        control_frame = ttk.Frame(self.root)
        control_frame.pack(padx=10, pady=10, fill=tk.X)
        
        ttk.Label(control_frame, text="Network Range:").pack(side=tk.LEFT, padx=5)
        self.ip_input = ttk.Entry(control_frame, width=20)
        self.ip_input.insert(0, "192.168.1.1/24")
        self.ip_input.pack(side=tk.LEFT, padx=5)
        
        ttk.Label(control_frame, text="Interval (sec):").pack(side=tk.LEFT, padx=5)
        self.interval_input = ttk.Spinbox(control_frame, from_=1, to=60, width=5)
        self.interval_input.set(10)
        self.interval_input.pack(side=tk.LEFT, padx=5)
        
        # Buttons
        button_frame = ttk.Frame(self.root)
        button_frame.pack(padx=10, pady=10, fill=tk.X)
        
        self.scan_btn = ttk.Button(button_frame, text="🔍 Scan Now", command=self.scan_once)
        self.scan_btn.pack(side=tk.LEFT, padx=5)
        
        self.live_btn = ttk.Button(button_frame, text="🔴 Start Live", command=self.start_live)
        self.live_btn.pack(side=tk.LEFT, padx=5)
        
        self.stop_btn = ttk.Button(button_frame, text="⏹️ Stop", command=self.stop_scan, state=tk.DISABLED)
        self.stop_btn.pack(side=tk.LEFT, padx=5)
        
        self.clear_btn = ttk.Button(button_frame, text="🗑️ Clear", command=self.clear_output)
        self.clear_btn.pack(side=tk.LEFT, padx=5)
        
        # Output Area
        output_label = tk.Label(self.root, text="📊 Network Devices:", 
                               bg="#2b2b2b", fg="#00ff00", font=("Arial", 10, "bold"))
        output_label.pack(padx=10, pady=(10, 5), anchor=tk.W)
        
        self.output = scrolledtext.ScrolledText(self.root, height=20, width=100, 
                                                bg="#1e1e1e", fg="#00ff00", 
                                                font=("Courier", 9), wrap=tk.WORD)
        self.output.pack(padx=10, pady=10, fill=tk.BOTH, expand=True)
        
        # Status
        self.status = tk.Label(self.root, text="✅ Ready", 
                              bg="#2b2b2b", fg="#00ff00", font=("Arial", 9))
        self.status.pack(pady=5)
    
    def get_vendor(self, mac):
        """Get vendor from MAC address"""
        try:
            url = f"https://api.macvendors.com/{mac}"
            response = requests.get(url, timeout=2)
            return response.text[:30]
        except:
            return "Unknown"
    
    def get_hostname(self, ip):
        """Get hostname from IP"""
        try:
            return socket.gethostbyaddr(ip)[0][:30]
        except:
            return "Unknown"
    
    def scan_network(self, ip_range):
        """Scan network"""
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
                    'vendor': self.get_vendor(received.hwsrc),
                    'hostname': self.get_hostname(received.psrc)
                })
            
            return sorted(devices, key=lambda x: x['ip'])
        except Exception as e:
            self.update_output(f"❌ Error: {e}\n")
            return []
    
    def format_devices(self, devices):
        """Format devices for display"""
        if not devices:
            return "❌ No devices found!\n"
        
        output = f"\n{'IP Address':<15} {'MAC Address':<20} {'Vendor/Company':<30} {'Device Name':<30}\n"
        output += "="*100 + "\n"
        
        for device in devices:
            output += f"{device['ip']:<15} {device['mac']:<20} {device['vendor']:<30} {device['hostname']:<30}\n"
        
        output += "="*100 + f"\n✅ Found {len(devices)} device(s)\n"
        return output
    
    def update_output(self, text, append=False):
        """Update output text area"""
        if append:
            self.output.insert(tk.END, text)
        else:
            self.output.delete("1.0", tk.END)
            self.output.insert(tk.END, text)
        self.output.see(tk.END)
        self.root.update()
    
    def scan_once(self):
        """Single scan"""
        if self.scanning:
            return
        
        self.scanning = True
        self.scan_btn.config(state=tk.DISABLED)
        self.live_btn.config(state=tk.DISABLED)
        self.stop_btn.config(state=tk.NORMAL)
        self.status.config(text="🔍 Scanning...")
        
        thread = threading.Thread(target=self._scan_thread)
        thread.daemon = True
        thread.start()
    
    def start_live(self):
        """Start live monitoring"""
        if self.live_scanning:
            return
        
        self.live_scanning = True
        self.scanning = True
        self.scan_btn.config(state=tk.DISABLED)
        self.live_btn.config(state=tk.DISABLED)
        self.stop_btn.config(state=tk.NORMAL)
        self.clear_output()
        
        thread = threading.Thread(target=self._live_thread)
        thread.daemon = True
        thread.start()
    
    def _scan_thread(self):
        """Scan thread"""
        try:
            ip_range = self.ip_input.get()
            devices = self.scan_network(ip_range)
            self.update_output(self.format_devices(devices))
            self.status.config(text="✅ Scan complete")
        except Exception as e:
            self.update_output(f"❌ Error: {e}\n")
            self.status.config(text="❌ Error during scan")
        finally:
            self.scanning = False
            self.scan_btn.config(state=tk.NORMAL)
            self.live_btn.config(state=tk.NORMAL)
            self.stop_btn.config(state=tk.DISABLED)
    
    def _live_thread(self):
        """Live scan thread"""
        try:
            ip_range = self.ip_input.get()
            interval = int(self.interval_input.get())
            
            self.update_output(f"🔴 LIVE MONITORING - Scanning every {interval}s\n")
            
            while self.live_scanning:
                self.status.config(text=f"🔴 Live scanning... {time.strftime('%H:%M:%S')}")
                devices = self.scan_network(ip_range)
                output = f"\n⏰ Scan at {time.strftime('%H:%M:%S')}\n"
                output += self.format_devices(devices)
                output += f"⏳ Next scan in {interval}s...\n"
                self.update_output(output, append=True)
                
                for _ in range(interval):
                    if not self.live_scanning:
                        break
                    time.sleep(1)
        
        except Exception as e:
            self.update_output(f"❌ Error: {e}\n", append=True)
            self.status.config(text="❌ Error during live scan")
        finally:
            self.live_scanning = False
            self.scanning = False
            self.scan_btn.config(state=tk.NORMAL)
            self.live_btn.config(state=tk.NORMAL)
            self.stop_btn.config(state=tk.DISABLED)
            self.status.config(text="✅ Stopped")
    
    def stop_scan(self):
        """Stop scanning"""
        self.scanning = False
        self.live_scanning = False
        self.status.config(text="🛑 Stopped")
    
    def clear_output(self):
        """Clear output"""
        self.output.delete("1.0", tk.END)

if __name__ == "__main__":
    root = tk.Tk()
    app = WiFiScannerGUI(root)
    root.mainloop()
