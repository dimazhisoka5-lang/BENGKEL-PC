import sys
src,dst=sys.argv[1],sys.argv[2]
d=bytearray(open(src,'rb').read())
def rep(old,new):
    global d
    assert len(old)==len(new),(old,new)
    n=d.count(old); print(old,'->',new,'count',n)
    assert n>=1,old
    d=bytearray(bytes(d).replace(old,new))
# mutex instance tunggal + buka-lagi + papan (UTF-16LE), panjang sama
rep('GegeVisionMuseHub'.encode('utf-16le'),'RedClone00MuseHub'.encode('utf-16le'))
# env folder data sendiri buat klon
rep(b'MUSEHUB_DATA_DIR',b'REDCLONE_DATA_DI')
# label tray
rep(b'musehub-tray',b'redclone-tray'[:12])
open(dst,'wb').write(d)
print('patched',len(d))
