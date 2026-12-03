import ctypes, time, sys
from ctypes import wintypes
ULONG_PTR = ctypes.c_size_t
class KI(ctypes.Structure): _fields_=[("wVk",wintypes.WORD),("wScan",wintypes.WORD),("dwFlags",wintypes.DWORD),("time",wintypes.DWORD),("dwExtraInfo",ULONG_PTR)]
class MI(ctypes.Structure): _fields_=[("dx",wintypes.LONG),("dy",wintypes.LONG),("mouseData",wintypes.DWORD),("dwFlags",wintypes.DWORD),("time",wintypes.DWORD),("dwExtraInfo",ULONG_PTR)]
class U(ctypes.Union): _fields_=[("ki",KI),("mi",MI)]
class INP(ctypes.Structure): _fields_=[("type",wintypes.DWORD),("u",U)]
def key(scan, up=False):
    i=INP(type=1); i.u.ki=KI(0,scan,0x0008|(0x0002 if up else 0),0,0)
    ctypes.windll.user32.SendInput(1,ctypes.byref(i),ctypes.sizeof(i))
def tap(scan, hold=0.08):
    key(scan); time.sleep(hold); key(scan, True)
SC={"t":0x14,"enter":0x1C,"esc":0x01,"f1":0x3B,"f2":0x3C,"1":0x02,"2":0x03,"3":0x04,"4":0x05,"5":0x06,"ctrl":0x1D,"v":0x2F,"bs":0x0E,"tab":0x0F,"shift":0x2A,"persp":0x1A}
if __name__=="__main__":
    import pygetwindow as gw
    w=[w for w in gw.getAllWindows() if w.title.startswith("Minecraft")][0]
    if not w.isActive: w.activate(); time.sleep(0.6)
    for k in sys.argv[1:]:
        if k=="paste":
            key(SC["ctrl"]); time.sleep(0.05); tap(SC["v"]); key(SC["ctrl"],True)
        elif k.startswith("w"): time.sleep(float(k[1:]))
        else: tap(SC[k])
        time.sleep(0.2)
