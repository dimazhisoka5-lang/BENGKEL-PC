#!/usr/bin/env python3
import zipfile, base64, hashlib, subprocess, os
import xml.etree.ElementTree as ET
import sys
OPENSSL=next((x for x in [r'C:\Program Files\Git\usr\bin\openssl.exe','openssl'] if os.path.exists(x) or x=='openssl'),'openssl')
SRC=sys.argv[1] if len(sys.argv)>1 else 'clone.msix'
OUT=sys.argv[2] if len(sys.argv)>2 else 'MuseClone-Red-Mod_7.19.0.1_x64.msix'
CERT=sys.argv[3] if len(sys.argv)>3 else 'clone-cert.pem'
KEY=sys.argv[4] if len(sys.argv)>4 else 'clone-key.pem'
zin=zipfile.ZipFile(SRC); payload={}
for n in zin.namelist():
    if n in ('AppxSignature.p7x','AppxBlockMap.xml') or n.endswith('/'): continue
    payload[n]=zin.read(n)
# manifest mod
man=payload['AppxManifest.xml'].decode('utf-8-sig')
assert 'Version="7.19.0.0"' in man
man=man.replace('Version="7.19.0.0"','Version="7.19.0.1"')
man=man.replace('Muse Clone (Red)','Muse Clone (Red) Mod')
payload['AppxManifest.xml']=b'\xef\xbb\xbf'+man.encode('utf-8')
# UI AMOLED mod
h=payload['Embed/hatch/index.html'].decode('utf-8')
edits=[('--ai-gray-1075:#181819','--ai-gray-1075:#000000'),
       ('--ai-gray-1050:#1f1f20','--ai-gray-1050:#050505'),
       ('--ai-gray-1000:#28292b','--ai-gray-1000:#0a0a0a'),
       ('--color-gray-1075:#181819','--color-gray-1075:#000000'),
       ('--color-gray-1050:#1f1f20','--color-gray-1050:#050505'),
       ('--color-gray-1000:#28292b','--color-gray-1000:#0a0a0a'),
       ('--color-gray-1100:#111112','--color-gray-1100:#000000'),
       ('<title>Hatch</title>','<title>Muse Clone (Red) Mod</title>')]
for a,b in edits:
    c=h.count(a); print(a,'count',c); assert c>=1, a
    h=h.replace(a,b)
inject='<style id="red-amoled-mod">html,body,#root{background:#000!important}</style>'
assert '</head>' in h
h=h.replace('</head>',inject+'</head>',1)
payload['Embed/hatch/index.html']=h.encode('utf-8')
# blockmap
NS='http://schemas.microsoft.com/appx/2010/blockmap'
ET.register_namespace('',NS)
root=ET.Element(f'{{{NS}}}BlockMap',{'HashMethod':'http://www.w3.org/2001/04/xmlenc#sha256'})
for n in sorted(payload):
    d=payload[n]
    fe=ET.SubElement(root,f'{{{NS}}}File',{'Name':n.replace('/','\\'),'Size':str(len(d)),'LfhSize':str(30+len(n.encode()))})
    for i in range(0,max(len(d),1),65536):
        chunk=d[i:i+65536]
        if not chunk and len(d)>0: break
        ET.SubElement(fe,f'{{{NS}}}Block',{'Hash':base64.b64encode(hashlib.sha256(chunk).digest()).decode()})
blockmap=b'<?xml version="1.0" encoding="UTF-8" standalone="no"?>\r\n'+ET.tostring(root,encoding='utf-8')
payload['AppxBlockMap.xml']=blockmap
open('blockmap.xml','wb').write(blockmap)
subprocess.run([OPENSSL,'smime','-sign','-binary','-in','blockmap.xml','-signer',CERT,'-inkey',KEY,'-outform','DER','-out','sig.p7','-md','sha256','-nodetach'],check=True)
payload['AppxSignature.p7x']=b'PKCX'+open('sig.p7','rb').read()
with zipfile.ZipFile(OUT,'w',zipfile.ZIP_DEFLATED) as z:
    for n,d in payload.items(): z.writestr(n,d)
print(OUT,os.path.getsize(OUT),hashlib.sha256(open(OUT,'rb').read()).hexdigest(),'files',len(payload))
# validate
z=zipfile.ZipFile(OUT); print('testzip',z.testzip())
m=z.read('AppxManifest.xml').decode('utf-8-sig')
print('identity ok','Red.MuseClone' in m,'7.19.0.1' in m,'Muse Clone (Red) Mod' in m)
hh=z.read('Embed/hatch/index.html').decode('utf-8')
print('amoled ok','--ai-gray-1075:#000000' in hh,'red-amoled-mod' in hh,'#181819' not in hh)
# blockmap verify
bm=ET.fromstring(z.read('AppxBlockMap.xml')); bad=0; tot=0
for fe in bm:
    name=fe.get('Name').replace('\\','/'); d=z.read(name); tot+=1
    if int(fe.get('Size'))!=len(d): bad+=1; continue
    for i,be in enumerate(fe):
        if base64.b64encode(hashlib.sha256(d[i*65536:(i+1)*65536]).digest()).decode()!=be.get('Hash'): bad+=1
print('blockmap files',tot,'bad',bad)
open('sig-verify.p7','wb').write(z.read('AppxSignature.p7x')[4:])
r=subprocess.run([OPENSSL,'smime','-verify','-binary','-inform','DER','-in','sig-verify.p7','-content','blockmap.xml','-noverify','-out',os.devnull],capture_output=True,text=True)
print('pkcs7 verify rc',r.returncode,r.stderr.strip()[-200:])
