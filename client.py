import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox
import socket
import threading
import time
from datetime import datetime


class BrowserClient:

    # root:  Tkinter root window
    def __init__(self, root):
        self.root = root
        self.root.title("WebCacheX - Browser Client")
        self.root.geometry("900x700")
        self.root.resizable(True, True)

        # cache Server settings
        self.cache_server_host = 'localhost'
        self.cache_server_port = 8000

        # statistics
        self.request_count = 0
        self.cache_hits = 0
        self.cache_misses = 0
        self.request_history = []

        # setup GUI
        self.setup_gui()

    def setup_gui(self):

        # Main container
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))

        # Configure grid weights
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(0, weight=1)
        main_frame.rowconfigure(4, weight=1)

        # header
        header_frame = ttk.LabelFrame(main_frame, text="Client", padding="10")
        header_frame.grid(row=0, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        header_frame.columnconfigure(1, weight=1)

        ttk.Label(header_frame, text="File to Request:").grid(row=0, column=0, sticky=tk.W)
        # placeholder appear when there is nothing written in entry
        placeholder = "Enter you request ..."
        color_placeholder = "gray"
        color_text = "black"

        def on_focus_in(event):
            if self.filename_entry.get() == placeholder:
                self.filename_entry.delete(0, tk.END)
                self.filename_entry.config(fg=color_text)

        def on_focus_out(event):
            if not self.filename_entry.get():
                self.filename_entry.insert(0, placeholder)
                self.filename_entry.config(fg=color_placeholder)

        self.filename_entry = tk.Entry(header_frame, width=50)
        self.filename_entry.grid(row=0, column=1, sticky=(tk.W, tk.E), padx=(5, 5))

        self.filename_entry.insert(0, placeholder)
        self.filename_entry.bind("<FocusIn>", on_focus_in)
        self.filename_entry.bind("<FocusOut>", on_focus_out)

        # send button
        self.send_button = ttk.Button(header_frame, text="Send Request", command=self.send_request)
        self.send_button.grid(row=0, column=2, padx=5)
        # also select the button with "Enter"
        self.root.bind("<Return>", lambda event: self.send_request())
        self.send_button.configure(default="active")
        # clear button
        clear_button = ttk.Button(header_frame, text="Clear All", command=self.clear_all)
        clear_button.grid(row=0, column=3, padx=5)

        # request information
        info_frame = ttk.LabelFrame(main_frame, text="Request Information", padding="10")
        info_frame.grid(row=1, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        info_frame.columnconfigure(1, weight=1)
        info_frame.columnconfigure(3, weight=1)

        # Row 1: Status and Response Time
        ttk.Label(info_frame, text="Status:").grid(row=0, column=0, sticky=tk.W)
        self.status_label = ttk.Label(info_frame, text="Ready", foreground="blue")
        self.status_label.grid(row=0, column=1, sticky=tk.W, padx=(5, 0))

        ttk.Label(info_frame, text="Response Time:").grid(row=0, column=2, sticky=tk.W, padx=(20, 0))
        self.response_time_label = ttk.Label(info_frame, text="0 ms")
        self.response_time_label.grid(row=0, column=3, sticky=tk.W, padx=(5, 0))

        # Row 2: cache status and content type
        ttk.Label(info_frame, text="Cache Status: ").grid(row=1, column=0, sticky=tk.W, pady=(5, 0))
        self.cache_status_label = ttk.Label(info_frame, text="---", foreground="gray")
        self.cache_status_label.grid(row=1, column=1, sticky=tk.W, padx=(5, 0), pady=(5, 0))

        ttk.Label(info_frame, text="Content Type:").grid(row=1, column=2, sticky=tk.W, padx=(20, 0), pady=(5, 0))
        self.content_type_label = ttk.Label(info_frame, text="---")
        self.content_type_label.grid(row=1, column=3, sticky=tk.W, padx=(5, 0), pady=(5, 0))

        # response
        response_frame = ttk.LabelFrame(main_frame, text="Response", padding="10")
        response_frame.grid(row=2, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), pady=(0, 10))
        response_frame.columnconfigure(0, weight=1)
        response_frame.rowconfigure(0, weight=1)

        # response text area with scrollbar
        self.response_text = scrolledtext.ScrolledText(
            response_frame,
            width=100,
            height=12,
            wrap=tk.WORD,
            font=("Courier", 9)
        )
        self.response_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        self.response_text.config(state=tk.DISABLED)  # Read-only

        # statics (hits , miss , total requests ,....)
        stats_frame = ttk.LabelFrame(main_frame, text="Statistics", padding="10")
        stats_frame.grid(row=3, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        stats_frame.columnconfigure(1, weight=1)
        stats_frame.columnconfigure(3, weight=1)
        stats_frame.columnconfigure(5, weight=1)

        # total requests
        ttk.Label(stats_frame, text="Total Requests: ").grid(row=0, column=0, sticky=tk.W)
        self.total_requests_label = ttk.Label(stats_frame, text="0", font=("Arial", 12, "bold"), foreground="blue")
        self.total_requests_label.grid(row=0, column=1, sticky=tk.W, padx=(5, 0))

        # hits
        ttk.Label(stats_frame, text="Cache Hits: ").grid(row=0, column=2, sticky=tk.W, padx=(20, 0))
        self.cache_hits_label = ttk.Label(stats_frame, text="0", font=("Arial", 12, "bold"), foreground="green")
        self.cache_hits_label.grid(row=0, column=3, sticky=tk.W, padx=(5, 0))

        # misses
        ttk.Label(stats_frame, text="Cache Misses: ").grid(row=0, column=4, sticky=tk.W, padx=(20, 0))
        self.cache_misses_label = ttk.Label(stats_frame, text="0", font=("Arial", 12, "bold"), foreground="red")
        self.cache_misses_label.grid(row=0, column=5, sticky=tk.W, padx=(5, 0))

        # hit Rate (hit/total)
        ttk.Label(stats_frame, text="Hit Rate: ").grid(row=1, column=0, sticky=tk.W, pady=(5, 0))
        self.hit_rate_label = ttk.Label(stats_frame, text="0%", font=("Arial", 12, "bold"), foreground="purple")
        self.hit_rate_label.grid(row=1, column=1, sticky=tk.W, padx=(5, 0), pady=(5, 0))

        # request history
        history_frame = ttk.LabelFrame(main_frame, text="Request History", padding="10")
        history_frame.grid(row=4, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        history_frame.columnconfigure(0, weight=1)
        history_frame.rowconfigure(0, weight=1)

        # History text area
        self.history_text = scrolledtext.ScrolledText(
            history_frame,
            width=100,
            height=8,
            wrap=tk.WORD,
            font=("Courier", 8)
        )
        self.history_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        self.history_text.config(state=tk.DISABLED)  # Read-only

    def send_request(self):
        # send HTTP request to Cache Server (runs in separate thread)
        filename = self.filename_entry.get().strip()

        if not filename:
            messagebox.showerror("Error", "Please enter a filename!")
            return

        # disable button during request
        self.send_button.config(state=tk.DISABLED)
        self.status_label.config(text="Sending request.. .", foreground="orange")
        self.root.update()

        # run request in separate thread to avoid freezing GUI
        thread = threading.Thread(target=self._make_request, args=(filename,))
        thread.daemon = True
        thread.start()

    # filename (str): File to request
    def _make_request(self, filename):
        try:
            # record start time
            start_time = time.time()

            # create socket connection to cache server
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(5)

            # connect to cache server
            sock.connect((self.cache_server_host, self.cache_server_port))

            # create HTTP request
            http_request = f"GET /{filename} HTTP/1.1\r\nHost: {self.cache_server_host}\r\nConnection: close\r\n\r\n"
            sock.sendall(http_request.encode('utf-8'))

            # receive response
            response = b""
            while True:
                try:
                    chunk = sock.recv(4096)
                    if not chunk:
                        break
                    response += chunk
                except socket.timeout:
                    break

            sock.close()

            # calculate response time (convert to milliseconds)
            response_time = (time.time() - start_time) * 1000

            # decode response
            response_str = response.decode('utf-8', errors='ignore')

            # parse HTTP response
            self._parse_and_display_response(response_str, response_time, filename)

        except ConnectionRefusedError:
            self._display_error("Cannot connect to Cache Server!",
                                "Make sure Cache Server is running on localhost:8000")
        except socket.timeout:
            self._display_error("Request Timeout", "Cache Server did not respond in time")
        except Exception as e:
            self._display_error("Error", f"Request failed: {str(e)}")
        finally:
            # enable button
            self.send_button.config(state=tk.NORMAL)

    # response_str (str): full HTTP response
    # response_time (float): response time in milliseconds
    # filename (str): requested filename
    def _parse_and_display_response(self, response_str, response_time, filename):

        # Split headers and body
        parts = response_str.split('\r\n\r\n', 1)
        headers = parts[0] if len(parts) > 0 else ""
        body = parts[1] if len(parts) > 1 else ""

        # parse status line
        header_lines = headers.split('\r\n')
        status_line = header_lines[0] if header_lines else "Unknown"

        # extract status code
        status_code = status_line.split(' ')[1] if len(status_line.split(' ')) > 1 else "---"

        # parse headers to find content type and cache status
        content_type = "---"
        cache_status = "Unknown"
        cache_color = "gray"

        for line in header_lines[1:]:
            if line.lower().startswith('content-type:'):
                content_type = line.split(': ', 1)[1]
            elif line.lower().startswith('x-cache:'):
                cache_value = line.split(':', 1)[1].strip().upper()
                if cache_value == "HIT":
                    cache_status = "CACHE HIT"
                    cache_color = "green"
                    self.cache_hits += 1
                elif cache_value == "MISS":
                    cache_status = "CACHE MISS"
                    cache_color = "red"
                    self.cache_misses += 1

        # if no header is found
        if cache_status == "Unknown":
            if response_time < 10:
                cache_status = "LIKELY HIT"
                cache_color = "green"
                self.cache_hits += 1
            else:
                cache_status = "LIKELY MISS"
                cache_color = "red"
                self.cache_misses += 1

        self.request_count += 1

        # update status labels
        self.root.after(0, self._update_display, status_line, response_time, content_type, cache_status, cache_color,
                        response_str, filename)

    def _update_display(self, status_line, response_time, content_type, cache_status, cache_color, response_str,
                        filename):
        # update GUI based on response data (must run on main thread)
        # update status
        self.status_label.config(text=status_line, foreground="green")

        # update response time
        self.response_time_label.config(text=f"{response_time:.2f} ms")

        # update content type
        self.content_type_label.config(text=content_type)

        # update cache status
        self.cache_status_label.config(text=cache_status, foreground=cache_color)

        # update response text
        self.response_text.config(state=tk.NORMAL)
        self.response_text.delete(1.0, tk.END)
        self.response_text.insert(tk.END, response_str)
        self.response_text.config(state=tk.DISABLED)

        # update statistics
        self._update_statistics()

        # add to history
        timestamp = datetime.now().strftime("%H:%M:%S")
        history_entry = f"[{timestamp}] {filename} - {cache_status} - {response_time:.2f}ms\n"
        self.request_history.append(history_entry)

        self.history_text.config(state=tk.NORMAL)
        self.history_text.insert(tk.END, history_entry)
        self.history_text.see(tk.END)
        self.history_text.config(state=tk.DISABLED)

    def _update_statistics(self):
        # update statistics display
        self.total_requests_label.config(text=str(self.request_count))
        self.cache_hits_label.config(text=str(self.cache_hits))
        self.cache_misses_label.config(text=str(self.cache_misses))

        # Calculate hit rate
        if self.request_count > 0:
            hit_rate = (self.cache_hits / self.request_count) * 100
            self.hit_rate_label.config(text=f"{hit_rate:.1f}%")
        else:
            self.hit_rate_label.config(text="0%")

    def _display_error(self, title, message):
        # display error message and update status
        messagebox.showerror(title, message)
        self.status_label.config(text="Error", foreground="red")
        self.response_text.config(state=tk.NORMAL)
        self.response_text.delete(1.0, tk.END)
        self.response_text.insert(tk.END, f"ERROR: {message}")
        self.response_text.config(state=tk.DISABLED)

    def clear_all(self):
        # clear all displayed information
        self.response_text.config(state=tk.NORMAL)
        self.response_text.delete(1.0, tk.END)
        self.response_text.config(state=tk.DISABLED)

        self.history_text.config(state=tk.NORMAL)
        self.history_text.delete(1.0, tk.END)
        self.history_text.config(state=tk.DISABLED)

        self.status_label.config(text="Ready", foreground="blue")
        self.response_time_label.config(text="0 ms")
        self.cache_status_label.config(text="---", foreground="gray")
        self.content_type_label.config(text="---")

        # Reset statistics
        self.request_count = 0
        self.cache_hits = 0
        self.cache_misses = 0
        self.request_history = []
        self._update_statistics()


def main():
    root = tk.Tk()
    app = BrowserClient(root)
    root.mainloop()


if __name__ == '__main__':
    main()