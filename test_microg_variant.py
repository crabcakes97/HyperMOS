import unittest, tempfile
from pathlib import Path
from microg_variant import degoogle, MICROG, PROPRIETARY
from hyperdebloat import inspect, apply
class TestMicroG(unittest.TestCase):
    def test_exact_degoogle(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);img=p/"images"
            for f,pkg in [("product/priv-app/GmsCore/a.apk","com.google.android.gms"),("system/system/app/Store/a.apk","com.android.vending"),("product/app/Photos/a.apk","com.google.android.apps.photos"),("product/priv-app/PermissionController/a.apk","com.google.android.permissioncontroller"),("product/app/WebView/a.apk","com.google.android.webview"),("system/system/priv-app/Settings/a.apk","com.android.settings")]:
                dest=img/f;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_text(pkg)
            rows=degoogle(inspect(img,lambda p:p.read_text()))
            self.assertEqual({r["package"] for r in rows if r["decision"]=="remove"},{"com.google.android.gms","com.android.vending","com.google.android.apps.photos"})
            apply(img,rows,p/"quarantine",{})
            self.assertFalse({r["package"] for r in inspect(img,lambda p:p.read_text())}&PROPRIETARY)
            self.assertTrue((img/"product/app/WebView/a.apk").exists())
    def test_mixed_refuses(self):
        with self.assertRaises(ValueError): degoogle([{"path":"bad","package":None}])
    def test_vendor_refuses(self):
        with self.assertRaises(ValueError): degoogle([{"path":"vendor/Gms","package":"com.google.android.gms","partition":"vendor"}])
    def test_unknown_google_refuses(self):
        with self.assertRaises(ValueError): degoogle([{"path":"product/app/Unknown","package":"com.google.some.new.package","partition":"product"}])
    def test_pins(self):
        self.assertEqual(set(MICROG),{"com.google.android.gms","com.android.vending"})
        self.assertTrue(all(len(d)==64 for _,d in MICROG.values()))
if __name__=="__main__": unittest.main()
