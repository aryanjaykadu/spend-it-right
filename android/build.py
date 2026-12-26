"""Offline, no Gradle downloads. Run with Python 3.10+ on Windows."""
from pathlib import Path
import json, math, os, secrets, shutil, subprocess, tempfile, zipfile

SRC = Path(__file__).resolve().parent
ROOT = SRC.parent
SDK = Path(os.getenv("ANDROID_HOME", Path.home() / "AppData/Local/Android/Sdk"))
JDK = Path(os.getenv("JAVA_HOME", "C:/Program Files/Android/Android Studio/jbr")) / "bin"
TOOLS = SDK / "build-tools/36.0.0"
JAR = SDK / "platforms/android-35/android.jar"
APK = ROOT / "dist/Spend-It-Right.apk"
NAMES = {
    "camera": "Beginner camera", "sunscreen": "Sunscreen for daily use",
    "headset": "Budget gaming headset", "snack": "High-protein snack",
    "phone": "Budget smartphone", "shoes": "Running shoes", "knife": "Kitchen knife set",
    "lipstick": "Long-wear lipstick", "backpack": "Travel backpack", "dogfood": "Dog food",
    "carwax": "Car care kit", "course": "Online science course", "tools": "Home toolkit",
    "paints": "Acrylic paint set", "mobilegame": "Mobile strategy game", "hairoil": "Hair oil",
    "stroller": "Baby stroller", "boots": "Football boots", "yogamat": "Yoga mat",
    "fashion": "Fashion app", "crafts": "Craft supplies box"
}


def export_rehearsal(path):
    data = json.loads((ROOT / "reports/dev_campaigns.json").read_text(encoding="utf8"))["rehearsal"]
    table = [[data["own"][k] for k in ("typical_gain", "low", "high")]]
    assert data["campaigns"] == len(data["rows"]) == 105
    assert set(data["per_brief"]) == set(NAMES)
    for product, sums in data["per_brief"].items():
        rows = sorted((r for r in data["rows"] if r["brief"] == product), key=lambda r: r["date"])
        for key, k in (("ours_0.3","ours"), ("own","own"), ("most","most")):
            assert sum(r[key] for r in rows) == sums[k]
        for row in rows:
            outcomes = [row[k] for k in ("ours_0.3", "own", "most")]
            assert all(int(o) == o and o >= 0 for o in outcomes)
            assert len(row["range_0.3"]) == 3 and all(math.isfinite(x) for x in row["range_0.3"])
            table.append([NAMES[product], row["date"], row["candidates"], *map(int,outcomes), *row["range_0.3"]])
    path.write_text("".join("\t".join(map(str,r))+"\n" for r in table), encoding="utf8")
    return round(data["most"]["wins"]*105), round(data["inside"]*105)


def build(out):
    def run(*args, **kwargs):
        return subprocess.run(list(map(str,args)), cwd=out, check=True, **kwargs)
    res, assets, classes = out / "res/drawable-xxxhdpi", out / "assets", out / "classes"
    for d in (res, assets, classes):
        d.mkdir(parents=True)
    shutil.copyfile(ROOT / "web/brand/icon-192.png", res / "brand.png")
    data = assets / "rehearsal.tsv"
    wins, inside = export_rehearsal(data)
    java = JDK / "java.exe"
    aapt = TOOLS / "aapt2.exe"
    run(aapt, "compile", "--dir", "res", "-o", "resources.zip")
    run(aapt, "link", "-o", "base.apk", "-I", JAR, "--manifest", SRC / "AndroidManifest.xml",
        "-A", assets, "--java", out, "resources.zip")
    run(JDK / "javac.exe", "-encoding", "UTF-8", "--release", "8", "-classpath", JAR, "-d", classes,
        SRC / "Main.java", SRC / "Campaigns.java", SRC / "Checks.java", out / "in/spendright/replay/R.java")
    run(java, "-cp", classes, "in.spendright.replay.Checks", data, wins, inside)
    run(java, "-cp", TOOLS / "lib/d8.jar", "com.android.tools.r8.D8", "--min-api", "26",
        "--lib", JAR, "--output", out, *sorted(p for p in classes.rglob("*.class") if p.name != "Checks.class"))
    with zipfile.ZipFile(out / "base.apk", "a") as z:
        z.write(out / "classes.dex", "classes.dex", compress_type=zipfile.ZIP_DEFLATED)
    run(TOOLS / "zipalign.exe", "-f", "4", "base.apk", "aligned.apk")
    env = {**os.environ, "REPLAY_BUILD_PASSWORD":secrets.token_hex(24)}
    run(JDK / "keytool.exe", "-genkeypair", "-alias", "replay", "-keyalg", "RSA", "-keysize", "2048",
        "-validity", "3650", "-keystore", "demo.p12", "-storetype", "PKCS12", "-storepass:env", "REPLAY_BUILD_PASSWORD",
        "-dname", "CN=Spend It Right Demo", "-noprompt", env=env)
    signer = TOOLS / "lib/apksigner.jar"
    run(java, "-jar", signer, "sign", "--ks", "demo.p12", "--ks-pass", "env:REPLAY_BUILD_PASSWORD",
        "--out", "demo.apk", "aligned.apk", env=env)
    run(java, "-jar", signer, "verify", "--verbose", "demo.apk")
    run(TOOLS / "zipalign.exe", "-c", "4", "demo.apk")
    desc = run(aapt, "dump", "badging", "demo.apk", stdout=subprocess.PIPE).stdout.decode("utf8")
    assert "launchable-activity: name='in.spendright.replay.Main'" in desc and "uses-permission:" not in desc
    with zipfile.ZipFile(out / "demo.apk") as z:
        assert z.testzip() is None and z.read("assets/rehearsal.tsv") == data.read_bytes()
        assert not any(n.endswith((".p12", ".keystore", ".jks", ".json")) for n in z.namelist())
    APK.parent.mkdir(exist_ok=True)
    shutil.copyfile(out / "demo.apk", APK)
    print(f"Signed, aligned, verified {APK} ({APK.stat().st_size:,} bytes)")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="replay-") as folder:
        build(Path(folder))
