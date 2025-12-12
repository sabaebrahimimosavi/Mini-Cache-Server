# Mini Cache Server
WebCacheX is a **three‑tier educational web caching system** for computer networks.  
It simulates how a **browser client**, an intermediate **cache server**, and a **web server** interact over **TCP + HTTP** with caching, TTL, and multithreading.

For better understanding of :
- HTTP request/response structure
- Basic proxy / cache behavior (HIT / MISS / EXPIRE)
- `Cache-Control: max-age` and TTL handling
- Multithreaded servers handling multiple clients
- Logging and simple performance statistics

## Architecture Overview
WebCacheX consists of three main components:

1. **Web Server** (`web_server.py`)
2. **Cache Server** (`cache_server.py`)
3. **Browser Client (GUI)** (`client.py`)

````text
          HTTP                 HTTP    
client.py ---> cache_server.py ---> web_server.py  
                
````

### Web Server

- Listens on `localhost:8001` by default.
- Serves files from the `web_content/` directory.
- For existing files:
  - Responds with `HTTP/1.1 200 OK`
  - Sets appropriate `Content-Type` based on file extension:
    - `.html`, `.txt`, `.json`, `.css`, `.js`, `.jpg`, `.png`, `.gif`
  - Adds caching header:
    ```http
    Cache-Control: max-age=10
    ```
- For missing files:
  - Responds with `HTTP/1.1 404 Not Found`
  - Plain text body: `404 Not Found: <filename>`
- Uses plain TCP sockets and a simple HTTP/1.1 protocol (one request per connection).

### Cache Server

- Listens on `localhost:8000` by default.
- For each incoming client connection, spawns a **thread** to handle it.
- Acts as a **proxy** between the Browser Client and Web Server:
  1. Parses the incoming HTTP request.
  2. Extracts the requested path (file name).
  3. Checks in‑memory cache:
     - If present and **not expired** → **CACHE HIT**
     - If not present or expired → **CACHE MISS**
  4. On MISS:
     - Forwards request to Web Server on `localhost:8001`
     - Receives and stores the full HTTP response
     - Extracts TTL from `Cache-Control: max-age=...`
     - Stores a `CacheEntry(response, ttl)` in a dictionary
  5. Sends the HTTP response back to the client.

- Each cache entry (`CacheEntry`) stores:
  - Full HTTP response (`response` as string)
  - Creation time (`created_time`)
  - Time‑to‑live (`ttl` in seconds)

- **TTL & Expiration**
  - Reads `Cache-Control: max-age=N` from the Web Server response.
  - Default TTL is 10 seconds if header is missing or invalid.
  - An entry expires when `current_time - created_time >= ttl`.
  - On access:
    - If expired → log `EXPIRE`, remove it, and treat as MISS.
    - If valid → log `HIT`.

- **Concurrency**
  - Uses `threading.Thread` for each client connection.
  - Protects shared cache dictionary with `threading.Lock` (`self.cache_lock`).
  - Safe under multiple clients requesting the same or different files.

- **X-Cache Header**
  - Adds an extra response header to indicate cache behavior:
    - `X-Cache: HIT` for served‑from‑cache responses.
    - `X-Cache: MISS` for responses fetched from Web Server.
  - This is used by the GUI client to display accurate cache status.

- **Logging**
  - Logs human‑readable events to `cache_log.txt`, e.g.:
    - `Request: index.html (fetched from Web Server) | Result : MISS | Fetched from Cache`
    - `Request: index.html (Age: 5.58s, TTL: 10s) | Result : HIT | Served from Cache`
    - `Cache Expired: data.json (Age: 10.18s, TTL: 10s) | Removing from Cache`
  - Also prints concise messages to the console.

### Browser Client GUI

- Tkinter‑based GUI that simulates a simple browser:
  - **File to Request** entry with placeholder:
    - Shows text `"Enter you request ..."` initially.
    - Clears placeholder on focus.
  - **Send Request** button (also triggered by pressing Enter).
  - **Clear All** button to reset UI and statistics.

- Sends HTTP GET requests to the **Cache Server** at `localhost:8000`:
  - Measures response time in milliseconds.
  - Receives full HTTP response and parses:
    - Status line (`HTTP/1.1 ...`)
    - Headers (including `Content-Type` and `X-Cache`)
    - Body

- Displays in the GUI:
  - **Status:** full status line (`HTTP/1.1 200 OK`, `404 Not Found`, `502 Bad Gateway`, ...)
  - **Response Time:** in milliseconds.
  - **Cache Status:**
    - `CACHE HIT ✓` (green) if `X-Cache: HIT`.
    - `CACHE MISS ✗` (red) if `X-Cache: MISS`.
    - Falls back to a simple timing heuristic only when header is not present.
  - **Content Type:** extracted from `Content-Type` header.
  - **Response:** raw HTTP response text in a scrollable area.
  - **Statistics:**
    - Total Requests
    - Cache Hits
    - Cache Misses
    - Hit Rate (%)
  - **Request History:**
    - Each line: `[HH:MM:SS] filename - cache_status - latency ms`.
  
## How to Run

### 0. Create and populate `web_content/`

Before running anything, make sure the `web_content/` folder exists and contains some files, for example:

```bash
mkdir web_content

# minimal example files
echo "<!DOCTYPE html><html><body><h1>WebCacheX</h1></body></html>" > web_content/index.html
echo "console.log('hello from js.js');" > web_content/js.js
echo '{ "name": "WebCacheX", "version": "1.0" }' > web_content/data.json
```

### 1. Start the Web Server

```bash
python web_server.py
```

You should see:

```text
[WEB SERVER] Started on localhost:8001
[WEB SERVER] Serving files from 'web_content/' directory
[WEB SERVER] Waiting for requests.. .
```

### 2. Start the Cache Server

In a new terminal:

```bash
python cache_server.py
```

You should see:

```text
[CACHE SERVER] Started on localhost:8000
[CACHE SERVER] Connected to Web Server at localhost:8001
[CACHE SERVER] Waiting for client requests.. .
```

A fresh `cache_log.txt` is also created/reset.

### 3. Start the Browser Client

In another terminal:

```bash
python client.py
```

The GUI window opens.

### 4. Make Some Requests

1. In “File to Request”, type e.g. `index.html` and click **Send Request** (or press Enter).
   - First request:
     - Cache Server: logs `MISS` and fetches from Web Server.
     - GUI: shows `CACHE MISS ✗`, status `HTTP/1.1 200 OK`.
   - Second request (within 10 s):
     - Cache Server: logs `HIT`.
     - GUI: shows `CACHE HIT ✓`.

2. Try other existing files:
   - `js.js`
   - `data.json` 

3. Try a missing file, e.g. `missing-file.txt`:
   - Web Server: responds `404 Not Found`.
   - Cache Server: logs MISS but does **not** cache the 404.
   - GUI: always `CACHE MISS ✗` for that filename.

4. Wait > 10 seconds and request the same file again:
   - Cache Server: logs `CACHE EXPIRE` for that file and then `MISS`.
   - GUI: sees a MISS again (and subsequent HITs).
