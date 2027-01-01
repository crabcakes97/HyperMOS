import tempfile,unittest
from pathlib import Path
from hyperdebloat import inspect,apply,check_base,PROFILES
class Test(unittest.TestCase):
    def test_exact_and_protected(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t); img=root/"images"
            for path,pkg in [("product/app/Market/a.apk","com.xiaomi.market"),("product/priv-app/Market/a.apk","com.xiaomi.market"),("vendor/app/Market/a.apk","com.xiaomi.market"),("system/system/app/Similar/a.apk","com.xiaomi.market.helper"),("system/system/app/Mixed/a.apk","com.miui.player"),("system/system/app/Mixed/b.apk","com.android.settings"),("product/app/Stk/a.apk","com.android.stk")]:
                p=img/path;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(pkg)
            data=inspect(img,lambda p:p.read_text())
            self.assertEqual([x["path"] for x in data if x["decision"]=="remove"],["product/app/Market"])
            apply(img,data,root/"quarantine",{})
            self.assertFalse((img/"product/app/Market").exists())
            self.assertTrue((root/"quarantine/product/app/Market/a.apk").exists())
            for row in data:
                if row["decision"]=="keep": self.assertTrue((img/row["path"]).exists())
    def test_profiles(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);info=root/"bin/ddevice";info.mkdir(parents=True)
            p=root/"build/baserom/images/system/system/build.prop";p.parent.mkdir(parents=True)
            for key,profile in PROFILES.items():
                for file,v in {"base_rom_code.txt":profile["rom"],"device_f.txt":"haotian","androidver.txt":profile["android"],"sdkLevel.txt":profile["sdk"],"rom_source.txt":"china"}.items():(info/file).write_text(str(v))
                p.write_text(f'ro.system.build.version.sdk={profile["sdk"]}\n')
                check_base(root,key)
                with self.assertRaises(ValueError):check_base(root,"android17" if key=="android16" else "android16")
if __name__=="__main__":unittest.main()
