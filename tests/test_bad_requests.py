import socket
from unittest.mock import patch
import test_server
import unittest

class BadRequests(unittest.TestCase):
    setUp = test_server.Tests.setUp
    tearDown = test_server.Tests.tearDown
    get = test_server.Tests.get
    j = test_server.Tests.j

    def test_bad_requests(self):
        with patch.object(self.server, 'handle_error') as errors:
            for payload in (b'GET / HTTP/nope\r\n\r\n', b'\x16\x03\x01\x00\x05\x01\r\n', b'GET http://[bad HTTP/1.1\r\nHost: localhost\r\n\r\n'):
                with socket.create_connection(self.server.server_address, timeout=3) as sock:
                    sock.sendall(payload)
                    sock.shutdown(socket.SHUT_WR)
                    while sock.recv(4096): pass
            self.assertEqual(self.j('/health')['status'], 'ok')
            errors.assert_not_called()

    def test_idle_timeout(self):
        original = self.server.get_request
        def short_timeout():
            sock, addr = original()
            sock.settimeout(.1)
            return sock, addr
        with patch.object(self.server, 'get_request', side_effect=short_timeout), patch.object(self.server, 'handle_error') as errors:
            with socket.create_connection(self.server.server_address, timeout=3) as sock:
                self.assertEqual(sock.recv(4096), b'')
            self.assertEqual(self.j('/health')['status'], 'ok')
            errors.assert_not_called()
