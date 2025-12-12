import socket
import threading
import time
import json
from datetime import datetime
from urllib.parse import urlparse


class CacheEntry:

    # response (str): The HTTP response to cache
    # ttl (int): time to stay in cache (default 10 seconds)
    def __init__(self, response, ttl=10):
        # Initialize a cache entry

        self.response = response
        self.created_time = time.time()
        self.ttl = ttl

    def is_expired(self):
        # Check if this cache entry has expired
        elapsed = time.time() - self.created_time
        # pass more than 10s from creation
        return elapsed >= self.ttl

    def get_age(self):
        # get the age of this cache entry in seconds
        return time.time() - self.created_time


class CacheServer:
    """Cache Server that proxies requests and caches responses"""
    # host (str): Cache server hostname
    # port (int): Cache server port
    # web_server_host (str): Web server hostname
    # web_server_port (int): Web server port

    def __init__(self, host='localhost', port=8000, web_server_host='localhost', web_server_port=8001):

        # initialize the Cache Server

        self.host = host
        self.port = port
        self.web_server_host = web_server_host
        self.web_server_port = web_server_port
        self.server_socket = None
        # dictionary mapping filenames to CacheEntry objects
        self.cache = {}
        # a Lock to protect the shared cache dictionary when accessed by multiple threads
        self.cache_lock = threading.Lock()
        self.log_file = 'cache_log.txt'

        # initialize log file
        self.clear_log()

    def clear_log(self):
        # clear the cache log file
        with open(self.log_file, 'w') as f:
            f.write("=" * 80 + "\n")
            f.write(f"Cache Server Log - Started at {datetime.now()}\n")
            f.write("=" * 80 + "\n\n")

    # event_type (str): Type of event (HIT, MISS, EXPIRE, ERROR)
    # filename (str): Name of the requested file
    # details (str): Additional details about the event
    def log_event(self, event_type, filename, details=""):

        # log events to both console and file

        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S. %f")[:-3]

        # Create log message
        if event_type == "HIT":
            log_message = f"[{timestamp}] Request: {filename} {details} | Result : HIT | Served from Cache"
            console_message = f"[CACHE SERVER] ✓ CACHE HIT - {filename}"
        elif event_type == "MISS":
            log_message = f"[{timestamp}] Request: {filename} {details} | Result : MISS | Fetched from Cache"
            console_message = f"[CACHE SERVER] ✗ CACHE MISS - {filename} (fetching from Web Server)"
        elif event_type == "EXPIRE":
            log_message = f"[{timestamp}] Cache Expired: {filename} {details} | Removing from Cache"
            console_message = f"[CACHE SERVER]  CACHE EXPIRE - {filename} (removing from cache)"
        elif event_type == "ERROR":
            log_message = f"[{timestamp}] ERROR: {filename} - {details}"
            console_message = f"[CACHE SERVER] ✗ ERROR - {filename}:  {details}"
        else:
            log_message = f"[{timestamp}] {event_type} - {filename} {details}"
            console_message = f"[CACHE SERVER] {event_type} - {filename}"

        # write to file
        with open(self.log_file, 'a') as f:
            f.write(log_message + "\n")

        # print to console
        print(console_message)

    def start(self):
        # start the Cache Server and listen for connections
        self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

        try:
            self.server_socket.bind((self.host, self.port))
            # puts the server socket in listening mode with a backlog of 5 pending connections
            self.server_socket.listen(5)
            print(f"\n[CACHE SERVER] Started on {self.host}:{self.port}")
            print(f"[CACHE SERVER] Connected to Web Server at {self.web_server_host}:{self.web_server_port}")
            print("[CACHE SERVER] Waiting for client requests.. .\n")

            while True:
                client_socket, client_address = self.server_socket.accept()
                print(f"[CACHE SERVER] New connection from {client_address[0]}:{client_address[1]}")

                # handle each client in a separate thread
                client_thread = threading.Thread(
                    target=self.handle_client_request,
                    args=(client_socket, client_address)
                )
                # marks the thread as daemon,
                # so it won’t prevent program exit if main thread stops
                client_thread.daemon = True
                client_thread.start()

        except KeyboardInterrupt:
            print("\n[CACHE SERVER] Shutting down...")
        except Exception as e:
            print(f"[ERROR] {e}")
        finally:
            self.server_socket.close()

    # client_socket: Socket object for the client connection
    # client_address: Client's address information
    def handle_client_request(self, client_socket, client_address):
        # handle incoming request from client (runs in separate thread)

        try:
            # Receive HTTP request from client
            request = client_socket.recv(4096).decode('utf-8')

            if not request:
                return

            # Parse the HTTP request
            request_line = request.split('\r\n')[0]
            print(f"[CACHE SERVER] Client request: {request_line}")

            # Extract the requested file path
            parts = request_line.split(' ')
            if len(parts) >= 2:
                # remove leading '/'
                requested_file = parts[1].lstrip('/')
            else:
                requested_file = 'web_content/index.html'

            # check if content is in cache
            response = self.get_from_cache(requested_file)

            if response:
                # HIT - send cached response directly
                # add the hit to header (for showing the real status on client side)
                response_with_header = self.add_cache_header(response, "HIT")
                client_socket.sendall(response_with_header.encode('utf-8'))
            else:
                # MISS - fetch from Web Server
                response = self.fetch_from_web_server(requested_file)

                # if response is not None (web server returned something)
                if response:
                    status_code = self.get_status_code(response)
                    # if the request exist in web server
                    if status_code == 200:
                        # store in cache
                        # determine ttl
                        ttl = self.extract_ttl_from_response(response)
                        # acquire the cache lock
                        with self.cache_lock:
                            self.cache[requested_file] = CacheEntry(response, ttl=ttl)

                    # send response to client
                    # add the miss to header (for showing the real status on client side)
                    response_with_header = self.add_cache_header(response, "MISS")
                    client_socket.sendall(response_with_header.encode('utf-8'))
                else:
                    # web Server returned error
                    error_response = (
                        "HTTP/1.1 502 Bad Gateway\r\n"
                        "Content-Type:  text/plain\r\n"
                        "Content-Length:  19\r\n"
                        "Connection: close\r\n"
                        "\r\n"
                        "Web Server Error"
                    )
                    # send error 502 to client
                    client_socket.sendall(error_response.encode('utf-8'))
                    self.log_event("ERROR", requested_file, "Failed to fetch from Web Server")

        except Exception as e:
            print(f"[ERROR] Failed to handle client request: {e}")
            self.log_event("ERROR", "unknown", str(e))
        finally:
            client_socket.close()

    # full HTTP response
    # return (int) 200 , 404 , None or error
    def get_status_code(self, response):
        # for cache to understand not response hit to non-existing file
        try:
            # Status line is first line, e.g. "HTTP/1.1 200 OK"
            status_line = response.split('\r\n', 1)[0]
            parts = status_line.split(' ')
            if len(parts) >= 2:
                return int(parts[1])
        except:
            pass
        return None

    # response (str): full HTTP response
    # status : HIT / MISS
    def add_cache_header(self, response, status):
        try:
            headers, body = response.split('\r\n\r\n', 1)
            # avoid duplicating header if already present
            if 'X-Cache:' not in headers:
                headers += f"\r\nX-Cache: {status}"
            return headers + "\r\n\r\n" + body
        except ValueError:
            # if response is not right, just return it unchanged
            return response

    # response (str): HTTP response
    # int: TTL in seconds (default 10)
    def extract_ttl_from_response(self, response):
        try:
            # split headers and body
            headers = response.split('\r\n\r\n')[0]

            # find cache control header
            for line in headers.split('\r\n'):
                if line.lower().startswith('cache-control: '):
                    cache_control = line.split(':', 1)[1].strip()

                    # extract max-age value
                    parts = cache_control.split(',')
                    for part in parts:
                        part = part.strip()
                        if part.startswith('max-age='):
                            try:
                                ttl = int(part.replace('max-age=', ''))
                                return ttl
                            except ValueError:
                                return 10
            # default TTL
            return 10
        except:
            # default TTL on error
            return 10


    # filename (str): Name of the requested file
    # str:  Cached response if valid, None otherwise
    def get_from_cache(self, filename):
        # Locks the cache so only one thread can modify/read it at a time
        with self.cache_lock:
            if filename in self.cache:
                cache_entry = self.cache[filename]

                # Check if cache entry has expired
                if cache_entry.is_expired():
                    # Remove expired entry
                    del self.cache[filename]
                    self.log_event("EXPIRE", filename, f"(Age: {cache_entry.get_age():.2f}s, TTL: {cache_entry.ttl}s)")
                    return None
                else:
                    # Cache HIT - return cached response
                    self.log_event("HIT", filename, f"(Age: {cache_entry.get_age():.2f}s, TTL: {cache_entry.ttl}s)")
                    return cache_entry.response

            return None

    # filename (str): Name of the requested file
    # str: Response from Web Server, or None if error
    def fetch_from_web_server(self, filename):

        # fetch response from Web Server

        try:
            # create socket connection to Web Server
            web_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            # 5 second timeout
            web_socket.settimeout(5)

            # connect to Web Server
            web_socket.connect((self.web_server_host, self.web_server_port))

            # send HTTP request to Web Server
            http_request = f"GET /{filename} HTTP/1.1\r\nHost: {self.web_server_host}\r\nConnection: close\r\n\r\n"
            web_socket.sendall(http_request.encode('utf-8'))

            # receive response from Web Server
            # empty bytes object
            response = b""
            while True:
                try:
                    # receives up to 4096 bytes from the web server
                    chunk = web_socket.recv(4096)
                    # web server close the connection or there are no more data
                    if not chunk:
                        break
                    response += chunk
                except socket.timeout:
                    break

            web_socket.close()

            if response:
                self.log_event("MISS", filename, "(fetched from Web Server)")
                return response.decode('utf-8', errors='ignore')
            else:
                self.log_event("ERROR", filename, "Empty response from Web Server")
                return None

        except socket.timeout:
            self.log_event("ERROR", filename, "Web Server timeout")
            return None
        except ConnectionRefusedError:
            self.log_event("ERROR", filename, "Cannot connect to Web Server")
            return None
        except Exception as e:
            self.log_event("ERROR", filename, str(e))
            return None

    def print_cache_stats(self):
        # print current cache statistics
        with self.cache_lock:
            print(f"\n[CACHE SERVER] Current cache size: {len(self.cache)} items")
            for filename, entry in self.cache.items():
                age = entry.get_age()
                expired = "EXPIRED" if entry.is_expired() else "VALID"
                print(f"  - {filename}: {age:.2f}s old [{expired}]")
            print()


def main():
    cache_server = CacheServer(
        host='localhost',
        port=8000,
        web_server_host='localhost',
        web_server_port=8001
    )
    cache_server.start()


if __name__ == '__main__':
    main()