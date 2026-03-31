import socket
import threading
import queue
import time
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import csv
import json
from datetime import datetime

COMMON_PORTS = {
    21: ('FTP', 'Medium'),
    22: ('SSH', 'Low'),
    23: ('Telnet', 'High'),
    25: ('SMTP', 'Medium'),
    53: ('DNS', 'Low'),
    80: ('HTTP', 'Medium'),
    110: ('POP3', 'Medium'),
    143: ('IMAP', 'Medium'),
    443: ('HTTPS', 'Low'),
    3306: ('MySQL', 'High'),
    3389: ('RDP', 'High'),
    8080: ('HTTP-Alt', 'Medium')
}

class SmartScanner:
    def __init__(self, target, ports, threads=200):
        self.target = target
        self.ports = ports
        self.thread_count = threads
        self.queue = queue.Queue()
        self.result_queue = queue.Queue()
        self.open_ports = []
        self.stop_flag = False

    def worker(self):
        while not self.queue.empty() and not self.stop_flag:
            port = self.queue.get()

            try:
                sock = socket.socket()
                sock.settimeout(0.5)
                result = sock.connect_ex((self.target, port))

                if result == 0:
                    service, risk = COMMON_PORTS.get(port, ('Unknown', 'Low'))
                    banner = self.get_banner(sock)

                    data = (port, service, risk, banner)
                    self.open_ports.append(data)
                    self.result_queue.put(("open", data))

                sock.close()

            except:
                pass

            self.result_queue.put(("progress", port))
            self.queue.task_done()

    def get_banner(self, sock):
        try:
            sock.send(b"Hello\r\n")
            return sock.recv(1024).decode().strip()
        except:
            return "No banner"

    def run(self):
        for port in self.ports:
            self.queue.put(port)

        threads = []
        for _ in range(self.thread_count):
            t = threading.Thread(target=self.worker, daemon=True)
            t.start()
            threads.append(t)

        for t in threads:
            t.join()

        self.result_queue.put(("done", None))


class ScannerApp:
    def __init__(self, root):
        self.root = root
        self.root.title("AI Smart Port Scanner 🔥")
        self.root.geometry("900x650")

        self.build_ui()
        self.scanner = None
        self.start_time = None

    def build_ui(self):
        top = ttk.LabelFrame(self.root, text="Scan Settings")
        top.pack(fill="x", padx=10, pady=10)

        ttk.Label(top, text="Target:").grid(row=0, column=0)
        self.target = ttk.Entry(top, width=30)
        self.target.grid(row=0, column=1)

        ttk.Label(top, text="Mode:").grid(row=0, column=2)
        self.mode = ttk.Combobox(top, values=["Quick", "Full", "Stealth"])
        self.mode.current(0)
        self.mode.grid(row=0, column=3)

        ttk.Button(top, text="Start", command=self.start_scan).grid(row=1, column=2)
        ttk.Button(top, text="Stop", command=self.stop_scan).grid(row=1, column=3)

        self.progress = ttk.Progressbar(self.root)
        self.progress.pack(fill="x", padx=10)

        stats = ttk.Frame(self.root)
        stats.pack(fill="x", padx=10, pady=5)

        self.lbl_ports = ttk.Label(stats, text="Open Ports: 0")
        self.lbl_ports.pack(side="left")

        self.lbl_time = ttk.Label(stats, text="Time: 0s")
        self.lbl_time.pack(side="right")

        self.text = tk.Text(self.root)
        self.text.pack(fill="both", expand=True, padx=10, pady=5)

        bottom = ttk.Frame(self.root)
        bottom.pack(fill="x", padx=10)

        ttk.Button(bottom, text="Save TXT", command=self.save_txt).pack(side="left")
        ttk.Button(bottom, text="Save CSV", command=self.save_csv).pack(side="left")
        ttk.Button(bottom, text="View History", command=self.show_history).pack(side="right")

    def get_ports(self):
        mode = self.mode.get()
        if mode == "Quick":
            return range(1, 1024)
        elif mode == "Full":
            return range(1, 65535)
        else:
            return range(1, 5000)

    def start_scan(self):
        target = self.target.get()
        if not target:
            messagebox.showerror("Error", "Enter target")
            return

        try:
            ip = socket.gethostbyname(target)
        except:
            messagebox.showerror("Error", "Invalid host")
            return

        self.text.delete("1.0", tk.END)
        self.text.insert(tk.END, f"Scanning {target} ({ip})...\n")

        ports = self.get_ports()
        self.scanner = SmartScanner(ip, ports)

        self.start_time = time.time()

        threading.Thread(target=self.scanner.run, daemon=True).start()
        self.root.after(100, self.update_ui)

    def stop_scan(self):
        if self.scanner:
            self.scanner.stop_flag = True

    def update_ui(self):
        try:
            while True:
                msg = self.scanner.result_queue.get_nowait()

                if msg[0] == "open":
                    port, service, risk, banner = msg[1]
                    self.text.insert(tk.END, f"[+] {port} ({service}) | Risk: {risk}\n{banner}\n\n")
                    self.lbl_ports.config(text=f"Open Ports: {len(self.scanner.open_ports)}")

                elif msg[0] == "progress":
                    self.progress.step(1)

                elif msg[0] == "done":
                    self.text.insert(tk.END, "\nScan Completed\n")
                    self.save_history()
                    return

        except queue.Empty:
            pass

        if self.start_time:
            elapsed = int(time.time() - self.start_time)
            self.lbl_time.config(text=f"Time: {elapsed}s")

        self.root.after(100, self.update_ui)

    def save_txt(self):
        file = filedialog.asksaveasfilename(defaultextension=".txt")
        if file:
            with open(file, "w") as f:
                f.write(self.text.get("1.0", tk.END))

    def save_csv(self):
        file = filedialog.asksaveasfilename(defaultextension=".csv")
        if file:
            with open(file, "w", newline="") as f:
                writer = csv.writer(f)
                writer.writerow(["Port", "Service", "Risk", "Banner"])
                for row in self.scanner.open_ports:
                    writer.writerow(row)

    def save_history(self):
        data = {
            "time": str(datetime.now()),
            "results": self.scanner.open_ports
        }
        try:
            with open("history.json", "a") as f:
                f.write(json.dumps(data) + "\n")
        except:
            pass

    def show_history(self):
        try:
            with open("history.json", "r") as f:
                history = f.readlines()
        except:
            messagebox.showinfo("History", "No history found")
            return

        win = tk.Toplevel(self.root)
        win.title("Scan History")

        txt = tk.Text(win)
        txt.pack(fill="both", expand=True)

        for line in history[-5:]:
            txt.insert(tk.END, line + "\n")


if __name__ == "__main__":
    root = tk.Tk()
    app = ScannerApp(root)
    root.mainloop()