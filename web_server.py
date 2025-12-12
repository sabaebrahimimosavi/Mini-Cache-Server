import socket
import os
from datetime import datetime


class WebServer:
    # host (string) server host name
    # port (int) port number of server
    def __init__(self, host='localhost', port=8001):
        # initialize the web server
        self.host = host
        self.port = port
        self.server_socket = None
        self.content_directory = 'web_content'

        # Create web_content directory if it doesn't exist
        if not os.path.exists(self.content_directory):
            os.makedirs(self.content_directory)
            # logs a message to the console
            print(f"[INFO] Created '{self.content_directory}' directory")

    def start(self):
        # start the web server and listen for connections
        # socket.AF_INET = IPv4 address , socket.SOCK_STREAM = TCP
        self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

        try:
            # bind the socket to given host and port
            # make the server reachable at that address
            self.server_socket.bind((self.host, self.port))
            self.server_socket.listen(1)
            # logs messages to the console
            print(f"[WEB SERVER] Started on {self.host}:{self.port}")
            print(f"[WEB SERVER] Serving files from '{self.content_directory}/' directory")
            print("[WEB SERVER] Waiting for requests.. .\n")

            while True:
                # wait for client to connect
                # client_socket = specific socket for client
                client_socket, client_address = self.server_socket.accept()
                # logs messages to the console
                print(f"[WEB SERVER] New connection from {client_address}")
                self.handle_request(client_socket, client_address)

        except KeyboardInterrupt:
            # Ctrl+C in terminal
            # Logs that the server is shutting down
            print("\n[WEB SERVER] Shutting down...")
        except Exception as e:
            print(f"[ERROR] {e}")
        finally:
            # always run
            # close the server socket to close the port
            self.server_socket.close()

    # client_socket: Socket object for the client connection
    # client_address: Client's address information
    def handle_request(self, client_socket, client_address):
        # Handle incoming HTTP request
        try:
            # receive HTTP request from client
            # receives up to 4096 bytes of data from the client,
            # then decodes the bytes into a string using UTF‑8 encoding
            request = client_socket.recv(4096).decode('utf-8')

            # if nothing is received
            if not request:
                return

            # Parse the HTTP request (GET request line)
            # get the first line (end by \r\n)
            request_line = request.split('\r\n')[0]
            # logs messages to the console
            print(f"[WEB SERVER] Request: {request_line}")

            # extract the file path
            # format: GET /filename.html HTTP/1.1
            # split request_line by space
            # result = ["GET", "/filename.html", "HTTP/1.1"]
            parts = request_line.split(' ')
            if len(parts) >= 2:
                # Remove leading '/'
                requested_file = parts[1].lstrip('/')
            else:
                # if there are not enough part
                requested_file = 'web_content/index.html'

            # build full file path (example : web_content/index.html)
            file_path = os.path.join(self.content_directory, requested_file)

            # Send HTTP response
            self.send_response(client_socket, file_path, requested_file)

        except Exception as e:
            print(f"[ERROR] Failed to handle request: {e}")
        finally:
            # ensures the client socket is closed after handling the request,
            # whether successful or not
            client_socket.close()

    # client_socket: Socket to send response
    # file_path: Full path to the requested file
    # requested_file: Name of requested file (for log)
    def send_response(self, client_socket, file_path, requested_file):
        # Send HTTP response back to client

        if os.path.exists(file_path) and os.path.isfile(file_path):
            # File found - send 200 (OK)
            try:
                # if the path exist, and it is not directory
                # read the content
                with open(file_path, 'rb') as file:
                    file_content = file.read()

                # Determine content type based on file extension
                content_type = self.get_content_type(file_path)

                # Build HTTP response header
                response_header = (
                    "HTTP/1.1 200 OK\r\n"
                    f"Content-Type: {content_type}\r\n"
                    f"Content-Length: {len(file_content)}\r\n"
                    "Cache-Control: max-age=10\r\n"  # Cache for 10 seconds
                    "Connection: close\r\n"
                    "\r\n"
                )

                # Send header + content
                # encodes the header string as UTF‑8 bytes and sends them through the socket
                client_socket.sendall(response_header.encode('utf-8'))
                # sends file bytes as the HTTP body
                client_socket.sendall(file_content)

                print(f"[WEB SERVER] ✓ 200 OK - Sent: {requested_file}")

            except Exception as e:
                print(f"[ERROR] Failed to read file {file_path}: {e}")
                self.send_404(client_socket, requested_file)
        else:
            # if file not found -> send 404
            self.send_404(client_socket, requested_file)

    # client_socket:  Socket to send response
    # requested_file: Name of the file that was not found
    def send_404(self, client_socket, requested_file):

        # send HTTP 404 Not Found response

        error_body = f"404 Not Found:  {requested_file}".encode('utf-8')

        response = (
            "HTTP/1.1 404 Not Found\r\n"
            "Content-Type: text/plain\r\n"
            f"Content-Length: {len(error_body)}\r\n"
            "Connection: close\r\n"
            "\r\n"
        )

        client_socket.sendall(response.encode('utf-8'))
        client_socket.sendall(error_body)

        print(f"[WEB SERVER] ✗ 404 Not Found - File not found: {requested_file}")

    # file_path (str): Full path to the file
    #  str: Content-Type value
    def get_content_type(self, file_path):

        # Determine the MIME type based on file extension

        content_types = {
            '.html': 'text/html',
            '.txt': 'text/plain',
            '.json': 'application/json',
            '.jpg': 'image/jpeg',
            '.jpeg': 'image/jpeg',
            '.png': 'image/png',
            '.gif': 'image/gif',
            '.css': 'text/css',
            '.js': 'application/javascript',
        }

        _, file_extension = os.path.splitext(file_path)
        return content_types.get(file_extension.lower(), 'text/plain')


def main():
    # starting the web server
    server = WebServer(host='localhost', port=8001)
    server.start()


if __name__ == '__main__':
    main()