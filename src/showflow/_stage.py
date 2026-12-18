"""Arrange the two windows on the private display."""
import ctypes as c
import math
import sys
import time

x=c.CDLL("libX11.so.6")
x.XOpenDisplay.restype=c.c_void_p
d=c.c_void_p(x.XOpenDisplay(None))
if not d:
    raise RuntimeError("No desktop")
vs,browser=map(int,sys.argv[1:3])
ubuntu = sys.argv[3] == 'ubuntu'
blue_green = sys.argv[3] == 'blue-green'
import numpy as np
W,H=4080,1952
w,h,r=(1920 if browser else W-192),1760,30
palette = [(65,53),(20,78),(55,233)] if ubuntu else [(238,235),(142,62),(58,139)]
if blue_green:
 palette = [(238,125),(142,204),(58,33)]
accent = (14,9,-16) if blue_green else (10,-5,-6)
root=x.XDefaultRootWindow(d)
x.XDefaultVisual.restype=c.c_void_p
visual=c.c_void_p(x.XDefaultVisual(d,0))
pix=x.XCreatePixmap(d,root,W,H,24)
x.XCreateGC.restype=c.c_void_p
gc=c.c_void_p(x.XCreateGC(d,pix,0,None))
x.XCreateImage.restype=c.c_void_p
data=np.zeros((H,W,4),dtype='uint8')
for i in range(0,H,128):
 a=data[i:i+128]
 y,u=np.ogrid[i:i+len(a),:W]
 f=np.clip((u/W*.78+y/H*.22-.08)/.84,0,1)
 distance=lambda cx,cy:np.hypot(np.maximum(0,abs(u+.5-cx)-(w/2-r)),np.maximum(0,abs(y+.5-cy)-850))-30
 shade=1
 for cx in ([1056,3024] if browser else [W/2]):
  shade=shade*(1-.38*np.exp(-np.maximum(0,distance(cx,986))/24))*(1-.3*np.exp(-np.maximum(0,distance(cx,976))/3.8))
 for k,(start,end) in enumerate(palette):
  a[:,:,k]=shade*(start*(1-f)+end*f+accent[k]*np.sin(f*3.14159))
im=c.c_void_p(x.XCreateImage(d,visual,24,2,0,c.c_void_p(data.ctypes.data),W,H,32,0))
x.XPutImage(d,pix,gc,im,0,0,0,0,W,H)
x.XSetWindowBackgroundPixmap(d,root,pix)
x.XClearWindow(d,root);x.XSync(d,0)
ext=c.CDLL('libXext.so.6')
R=c.c_short*4

rows=[]
for i in range(h):
 a=max(0,r-min(i+.5,h-i-.5))
 m=round(r-math.sqrt(r*r-a*a))
 rows.append(R(m,i,w-2*m,1))
arr=(R*h)(*rows)
for win,left in [(vs,96),(browser,2064)]:
 if not win: continue
 x.XMoveResizeWindow(d,win,left,96,w,h)
 x.XFlush(d)
 time.sleep(.2)
 ext.XShapeCombineRectangles(d,win,0,0,0,arr,h,0,0)
x.XSync(d,0)
