#!/usr/bin/env python3
"""Rakit ulang klon Muse PC dari paket resmi Store, resep sama dengan
LAPORAN-BEDAH-MUSE-PC.md (31 Des 2026). Dijalankan di Windows runner."""
import base64, hashlib, os, re, subprocess, sys, zipfile
import xml.etree.ElementTree as ET

DL = sys.argv[1] if len(sys.argv) > 1 else "downloads"
OUT = "MuseClone-Red_x64.msix"

files = os.listdir(DL)
print("downloads:", files)
bundle = next((f for f in files if f.lower().endswith(".msixbundle")), None)
framework = next((f for f in files if "WindowsAppRuntime" in f and "x64" in f.lower()
                  and f.lower().endswith((".msix", ".appx"))), None)
print("bundle:", bundle, "framework:", framework)
assert bundle, "msixbundle tidak ketemu"

with zipfile.ZipFile(os.path.join(DL, bundle)) as z:
    inner = [n for n in z.namelist() if n.lower().endswith("_x64.msix")]
    print("inner x64:", inner)
    assert inner
    data = z.read(inner[0])
open("orig_x64.msix", "wb").write(data)

zin = zipfile.ZipFile("orig_x64.msix")
names = zin.namelist()
manifest = zin.read("AppxManifest.xml").decode("utf-8")
edits = [
    ("Facebook.Muse", "Red.MuseClone"),
    ('Publisher="CN=6E08453F-9BA7-4311-999C-D22FBA2FB1B8"', 'Publisher="CN=Red Muse Clone"'),
    ('DisplayName="Muse"', 'DisplayName="Muse Clone (Red)"'),
    ('PublisherDisplayName="Meta"', 'PublisherDisplayName="Red"'),
    ('Name="hatch"', 'Name="hatchred"'),
    ("MuseChromeHost.exe", "MuseCloneChromeHost.exe"),
    ("985EBEF0-2D7D-4C64-9878-C7EED22FBB02", "9E292768-F8B4-4564-B62B-A26C6C12FD12"),
]
for a, b in edits:
    if a not in manifest:
        print("WARN pola tidak ketemu:", a)
    manifest = manifest.replace(a, b)
# TaskId startup diganti bila ada
manifest = re.sub(r'(TaskId=")[^"]+(")', r"\g<1>RedMuseCloneStartup\g<2>", manifest)
assert "Facebook.Muse" not in manifest
print("manifest Identity:", re.search(r"<Identity[^>]+>", manifest).group(0))

skip = {"AppxSignature.p7x", "AppxBlockMap.xml", "AppxMetadata/CodeIntegrity.cat"}
payload = {}
for n in names:
    if n in skip or n.endswith("/"):
        continue
    payload[n] = manifest.encode("utf-8") if n == "AppxManifest.xml" else zin.read(n)

# BlockMap regenerasi: Size + LfhSize + hash SHA-256 per blok 64KB
NS = "http://schemas.microsoft.com/appx/2010/blockmap"
ET.register_namespace("", NS)
root = ET.Element(f"{{{NS}}}BlockMap", {"HashMethod": "http://www.w3.org/2001/04/xmlenc#sha256"})
for n in sorted(payload):
    d = payload[n]
    fe = ET.SubElement(root, f"{{{NS}}}File",
                       {"Name": n.replace("/", "\\"), "Size": str(len(d)),
                        "LfhSize": str(30 + len(n.encode()))})
    for i in range(0, max(len(d), 1), 65536):
        chunk = d[i:i + 65536]
        if not chunk and len(d) > 0:
            break
        ET.SubElement(fe, f"{{{NS}}}Block",
                      {"Hash": base64.b64encode(hashlib.sha256(chunk).digest()).decode()})
blockmap = b'<?xml version="1.0" encoding="UTF-8" standalone="no"?>\r\n' + \
    ET.tostring(root, encoding="utf-8")
payload["AppxBlockMap.xml"] = blockmap

# Cert self-signed CN=Red Muse Clone + tanda tangan PKCX+PKCS7 atas BlockMap
openssl = next((p for p in [r"C:\Program Files\Git\usr\bin\openssl.exe", "openssl"]
                if os.path.exists(p) or p == "openssl"), "openssl")
subprocess.run([openssl, "req", "-x509", "-newkey", "rsa:2048", "-nodes",
                "-keyout", "clone-key.pem", "-out", "clone-cert.pem", "-days", "3650",
                "-subj", "/CN=Red Muse Clone",
                "-addext", "extendedKeyUsage=codeSigning",
                "-addext", "basicConstraints=critical,CA:FALSE"], check=True)
open("blockmap.xml", "wb").write(blockmap)
subprocess.run([openssl, "smime", "-sign", "-binary", "-in", "blockmap.xml",
                "-signer", "clone-cert.pem", "-inkey", "clone-key.pem",
                "-outform", "DER", "-out", "sig.p7", "-md", "sha256", "-nodetach"],
               check=True)
payload["AppxSignature.p7x"] = b"PKCX" + open("sig.p7", "rb").read()

with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
    for n, d in payload.items():
        z.writestr(n, d)
print(OUT, os.path.getsize(OUT), hashlib.sha256(open(OUT, "rb").read()).hexdigest())
if framework:
    print("FRAMEWORK=" + os.path.join(DL, framework))
