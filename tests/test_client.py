import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import json
import socket
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from eks_config import ConfigStore, validate
from eks_protocol import TcpClient, LinkClient, recv_request, encode


class ConfigTests(unittest.TestCase):
    def test_migration_is_copy_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp=Path(tmp)
            old=tmp/"old.json"
            old.write_text(json.dumps({"server_host":"192.168.10.136","elink_id":"Client-1"}))
            original=old.read_bytes()
            store=ConfigStore("Client",tmp/"new",old)
            self.assertEqual(store.load()["server_host"],"192.168.10.136")
            self.assertEqual(old.read_bytes(),original)
            self.assertTrue(store.path.is_file())
            store.save(dict(store.data,server_host="127.0.0.1"))
            self.assertEqual(store.load()["server_host"],"127.0.0.1")
            self.assertEqual(old.read_bytes(),original)
            self.assertTrue((store.folder/"config.backup.json").is_file())

    def test_invalid_config(self):
        with self.assertRaises(ValueError):validate({"server_port":0},"Client")
        with self.assertRaises(ValueError):validate({"elink_id":"same","elink_server_id":"same"},"Client")


class TransportTests(unittest.TestCase):
    def test_tcp_request_and_upload(self):
        errors=[]
        with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as listener:
            listener.bind(("127.0.0.1",0))
            listener.listen(2)
            listener.settimeout(5)
            port=listener.getsockname()[1]
            def server():
                try:
                    with listener.accept()[0] as conn:
                        cmd,args,extra=recv_request(conn)
                        assert (cmd,args,extra)==("get_lydklipp",[],b"")
                        conn.sendall(encode(["Test"]))
                    with listener.accept()[0] as conn:
                        cmd,args,extra=recv_request(conn)
                        assert cmd=="save_mp3" and args[0]=="test.mp3"
                        received=bytearray(extra)
                        while len(received)<args[1]:
                            chunk=conn.recv(65536)
                            if not chunk:break
                            received.extend(chunk)
                        assert received==b"test-data"
                        conn.sendall(encode("OK"))
                except Exception as e:errors.append(e)
            worker=threading.Thread(target=server,daemon=True);worker.start()
            client=TcpClient("127.0.0.1",port)
            self.assertEqual(client.request("get_lydklipp",[]),["Test"])
            with tempfile.TemporaryDirectory() as tmp:
                file=Path(tmp)/"test.mp3";file.write_bytes(b"test-data")
                progress=[]
                self.assertEqual(client.upload(file,progress.append),"OK")
                self.assertEqual(progress[-1],100)
            worker.join(6)
            self.assertFalse(worker.is_alive())
            self.assertEqual(errors,[])

    def test_elink_client_api(self):
        class FakeLink:
            def __init__(self,*args,**kw):self.cfg=(args,kw);self.sent=None
            def add_connection(self,target):self.target=target
            def start(self):return True
            def get_session(self,target):return 1 if target==self.target else None
            def send(self,target,message,session=None):self.sent=json.loads(message);return True
            def receive_event(self,timeout):
                from elink import StreamEvent
                message={"request_id":self.sent["request_id"],"success":True,"result":{"ok":True}}
                return StreamEvent("data",self.target,1,encode(message)+b"\n")
            def stop(self):pass
        with patch("eks_protocol.load_elink",return_value=FakeLink):
            cfg=validate({"elink_token":"test-token"},"Client")
            client=LinkClient(cfg)
            self.assertEqual(client.request("get_status",[]),{"ok":True})
            self.assertEqual(client.link.sent["token"],"test-token")
            self.assertEqual(client.link.cfg[1]["search_port"],25001)
            client.close()


class GuiTests(unittest.TestCase):
    def test_pages_and_settings(self):
        from PySide6.QtWidgets import QApplication
        from Client import ClientWindow
        app=QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp:
            store=ConfigStore("Client",Path(tmp))
            window=ClientWindow(store);window.resize(900,620);window.show()
            app.processEvents()
            self.assertEqual(window.windowTitle(),"Elektra Control Server - Client")
            self.assertEqual(set(window.chips),{"connection","target","remote"})
            self.assertEqual(set(window.buttons),set(window.pages))
            for name in window.pages:
                window.buttons[name].click();app.processEvents()
                self.assertIs(window.stack.currentWidget(),window.pages[name][0])
            window.settings.fields["server_host"].setText("192.168.10.136")
            window.settings.fields["transport"].setCurrentText("E-Link")
            window.settings.fields["elink_server_id"].setText("EKS-Server")
            window.settings.save()
            self.assertEqual(store.data["transport"],"E-Link")
            self.assertEqual(store.data["server_host"],"192.168.10.136")
            self.assertIn("EKS-Server",window.target.text())
            window.close();app.processEvents()


if __name__=="__main__":unittest.main()
