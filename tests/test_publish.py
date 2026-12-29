import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from scripts import publish_launcher as p

class PublishTests(unittest.TestCase):
    def test_new_entry_preserves_other_programs(self):
        raw={"schema":1,"programs":[{"id":"eks","app_id":"Elektra.KontoretSystem","extra_launchers":{"client":"old.exe"},"version":"2.1.5"}]}
        old=raw["programs"][0].copy()
        self.assertTrue(p.update(raw,"1.0.0","a"*40,"b"*64,123))
        self.assertEqual(raw["programs"][0],old)
        item=p.existing(raw)
        self.assertEqual(item["id"],"ecc")
        self.assertEqual(item["app_id"],"Elektra.ControlServer.Client")
        self.assertEqual(item["tag"],"ecc-v1.0.0")
        self.assertEqual(item["data_dirs"],["Elektra/Control Server - Client"])
        self.assertFalse(p.update(raw,"1.0.0","a"*40,"b"*64,123))
        with self.assertRaises(ValueError):p.update(raw,"1.0.0","c"*40,"d"*64,123)

    def test_apply_version(self):
        original_version = p.base_version()
        with tempfile.TemporaryDirectory() as tmp:
            tmp=Path(tmp)
            for filename in ("version.txt","installer.iss"):shutil.copyfile(p.ROOT/filename,tmp/filename)
            with patch.object(p,"ROOT",tmp):
                self.assertEqual(p.base_version(), original_version)
                p.apply_version("3.4.5")
                self.assertEqual(p.base_version(),(3,4,5))
                self.assertIn("filevers=(3, 4, 5, 0)",(tmp/"version.txt").read_text())
                self.assertIn("VersionInfoVersion=3.4.5.0",(tmp/"installer.iss").read_text(encoding="utf-8-sig"))

    def test_plan_without_secret_builds_only(self):
        expected_version = p.fmt(p.base_version())
        with tempfile.TemporaryDirectory() as tmp:
            output=Path(tmp)/"output"
            env={"GITHUB_REPOSITORY":p.SOURCE,"GITHUB_REF":"refs/heads/main","GITHUB_SHA":"a"*40,"GITHUB_OUTPUT":str(output),"GH_TOKEN":""}
            with patch.dict(os.environ,env,clear=True):
                p.prepare("auto")
            self.assertIn("publish=false",output.read_text())
            self.assertIn(f"version={expected_version}\n",output.read_text())

    def test_next_version(self):
        self.assertEqual(p.choose_version((1,0,0),(1,2,3),"patch"),(1,2,4))
        self.assertEqual(p.choose_version((1,0,0),None,"auto"),(1,0,0))

if __name__=="__main__":unittest.main()
