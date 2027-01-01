import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
import cronch_profile as cp
class ProfileTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.images=Path(self.tmp.name)
        self.root=self.images/"product/app"
        self.root.mkdir(parents=True)
    def tearDown(self): self.tmp.cleanup()
    def apk(self,folder,name,package):
        d=self.root/folder; d.mkdir(exist_ok=True); p=d/name; p.write_text(package); return p
    def test_exact_package_removal(self):
        self.apk("GmsCore","base.apk","com.google.android.gms")
        self.apk("GmsCore","split.apk","com.google.android.gms")
        remote=self.apk("XMRemoteController","MiRemote.apk","com.duokan.phone.remotecontroller")
        similar=self.apk("Other","other.apk","com.google.android.gms.example")
        with patch.object(cp,"package",side_effect=lambda p:p.read_text()):
            found=cp.google_containers(self.images,remove=True)
            self.assertEqual(found,{"product/app/GmsCore":["com.google.android.gms"]})
            self.assertFalse((self.root/"GmsCore").exists())
            self.assertTrue(remote.exists() and similar.exists())
            self.assertFalse(cp.google_containers(self.images))
    def test_mixed_and_unknown_fail_before_deletion(self):
        self.apk("GmsCore","base.apk","com.google.android.gms")
        mixed=self.apk("Mixed","base.apk","com.google.android.gsf")
        self.apk("Mixed","other.apk","example.good")
        with patch.object(cp,"package",side_effect=lambda p:p.read_text()):
            with self.assertRaises(RuntimeError): cp.google_containers(self.images,remove=True)
            self.assertTrue(mixed.exists() and (self.root/"GmsCore").exists())
    def test_badging_fallback(self):
        p=self.apk("SystemHelper","SystemHelper.apk","example")
        from subprocess import CompletedProcess
        a=CompletedProcess([],1,stdout="",stderr="badging failed")
        b=CompletedProcess([],0,stdout='E: manifest (line=1)\n  A: package="com.example.helper" (Raw: "com.example.helper")',stderr="")
        with patch.object(cp.subprocess,"run",side_effect=[a,b]):
            self.assertEqual(cp.package(p),"com.example.helper")
        with patch.object(cp.subprocess,"run",side_effect=[a,a]):
            with self.assertRaises(RuntimeError): cp.package(p)
    def test_utility_hashes(self):
        p=self.apk("XMRemoteController","MiRemote.apk","remote")
        self.apk("Stk","Stk.apk","stk")
        self.apk("Bloat","Bloat.apk","bloat")
        old=cp.utilities(self.images); self.assertEqual(len(old),2)
        p.write_text("changed")
        self.assertNotEqual(cp.utilities(self.images),old)
if __name__=="__main__": unittest.main()
