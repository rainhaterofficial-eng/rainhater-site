# Paints assets/img/scene.jpg + scene.webp (the sky and glass skyscraper).
# Run: python3 deploy/make-scene.py assets/img/scene.jpg 2560 1600 .9 2.0 .44 .7 0 1.0
# Needs numpy and Pillow.
import numpy as np, sys, time
from PIL import Image
t0=time.time()
W,H = int(sys.argv[2]), int(sys.argv[3])
SU,SV,CT,CW,CEL,ABS=[float(a) for a in sys.argv[4:10]]
OUT=sys.argv[1]
rng=np.random.default_rng(7)
HZ = 0.47*H           # horizon line
cx = W*0.5

def lerp(a,b,t): return a+(b-a)*t
def sstep(e0,e1,x):
    t=np.clip((x-e0)/(e1-e0),0,1); return t*t*(3-2*t)
def col(h): h=h.lstrip('#'); return np.array([int(h[i:i+2],16) for i in (0,2,4)],np.float32)/255

# --- tileable value-noise octaves, sampled at arbitrary coords ---
TS=256
tables=[rng.random((TS,TS)).astype(np.float32) for _ in range(8)]
def vnoise(u,v,k):
    T=tables[k%8]
    xi=np.floor(u).astype(np.int64); yi=np.floor(v).astype(np.int64)
    fx=u-xi; fy=v-yi
    fx=fx*fx*(3-2*fx); fy=fy*fy*(3-2*fy)
    x0=xi%TS; y0=yi%TS; x1=(x0+1)%TS; y1=(y0+1)%TS
    a=T[y0,x0]; b=T[y0,x1]; c=T[y1,x0]; d=T[y1,x1]
    return lerp(lerp(a,b,fx),lerp(c,d,fx),fy)
def fbm(u,v,oct=6,lac=2.03,g=.5,seed=0,fw=None):
    s=np.zeros_like(u); amp=.5; norm=0; f=1.0
    for i in range(oct):
        w=1.0 if fw is None else np.clip(1.6-fw*f*2.2,0,1)
        s+=amp*w*vnoise(u,v,seed+i)+amp*(1-w)*.5; norm+=amp; u=u*lac+13.7; v=v*lac+7.1; amp*=g; f*=lac
    return s/norm

ys,xs=np.mgrid[0:H,0:W].astype(np.float32)
xs+=.5; ys+=.5
img=np.zeros((H,W,3),np.float32)

# ---------------- SKY ----------------
sky_top=col('#06070a'); sky_mid=col('#1d222b'); sky_low=col('#646d78'); sky_hz=col('#c6cbd0')
yy=np.clip(ys/HZ,0,1)           # 0 top .. 1 horizon
def skygrad(yy):
    g=np.where(yy[...,None]<.55, lerp(sky_top,sky_mid,(yy/.55)[...,None]**1.2),
        np.where(yy[...,None]<.88, lerp(sky_mid,sky_low,((yy-.55)/.33)[...,None]),
                 lerp(sky_low,sky_hz,((yy-.88)/.12)[...,None]**1.5)))
    return g
def sky_at(x,y):
    """sky color incl. clouds at screen point (x,y) with y<HZ"""
    yy=np.clip(y/HZ,0,1)
    base=skygrad(yy)
    # cloud deck on a plane above the eye: perspective coords
    dy=np.maximum(HZ-y, 2.0)
    depth=(H*.9)/dy                        # 1 at top .. big near horizon
    u=(x-cx)/H*depth*1.0
    v=depth
    su=u*SU; sv=v*SV
    fw=np.maximum(depth/HZ*np.abs(u)/np.maximum(depth,1e-3)*0+depth*SU/H, depth*depth/(H*.9)*SV)
    # domain warp for billowy shapes
    wu=fbm(su*.5,sv*.5,4,seed=20,fw=fw*.5)-.5; wv=fbm(su*.5+5,sv*.5+3,4,seed=30,fw=fw*.5)-.5
    pu=su+wu*1.6; pv=sv+wv*1.6
    dens=fbm(pu,pv,7,seed=0,fw=fw)
    # light from far behind the clouds (toward horizon) -> sample toward larger v
    cover=sstep(CT,CT+.2*CW,dens)
    # march toward the light (behind clouds, near the vanishing point)
    acc=np.zeros_like(dens)
    lu=-u/(np.abs(u)+.5)*.03; lv=.07
    for k in range(1,5):
        dk=fbm(pu+lu*k,pv+lv*k,6,seed=0,fw=fw)
        acc+=np.clip(dk-CT+.05,0,None)
    light=np.exp(-acc*ABS)
    edge=np.clip(1-cover*1.6,0,1)                   # thin edges glow (silver lining)
    under=lerp(col('#101318'),col('#353c46'),yy[...,None]**.8)
    lit=lerp(col('#8a929b'),col('#f2f3f4'),yy[...,None]**.6)
    L=(light*.95+edge*.3+.06).clip(0,1)
    # proximity to the light behind the clouds (vanishing point) brightens
    prox=np.exp(-np.abs((x-cx)/W)*2.2)*yy**1.5
    L=np.clip(L*(.7+.6*prox),0,1)
    if CEL>0:
        n=CEL; q=L*n; fq=np.floor(q); L=np.clip((fq+sstep(.35,.65,q-fq))/n,0,1)
    c=lerp(under,lit,L[...,None])
    # haze: clouds blend into horizon mist with distance
    haze=sstep(.62,1,yy)[...,None]**1.3
    c=lerp(c,base,haze*.75)
    return lerp(base,c,cover[...,None])

sky_mask=ys<HZ
print('setup',time.time()-t0)
# render sky rows in chunks
chunk=200
for y0 in range(0,int(np.ceil(HZ)),chunk):
    y1=min(int(np.ceil(HZ)),y0+chunk)
    img[y0:y1]=sky_at(xs[y0:y1],ys[y0:y1])
print('sky',time.time()-t0)

# light glow at the vanishing point
d=np.sqrt(((xs-cx)/W*1.6)**2+((ys-HZ)/H*3.2)**2)
glow=np.exp(-d*3.2)[...,None]*col('#dfe3e6')*.35

# ---------------- GLASS PLANE (side of the endless skyscraper) ----------------
gy=ys[ys>=HZ].reshape(-1,W) if False else None
r0=int(np.floor(HZ))
for y0 in range(r0,H,chunk):
    y1=min(H,y0+chunk)
    X=xs[y0:y1]; Y=ys[y0:y1]
    dy=np.maximum(Y-HZ,.6)
    depth=(H*.55)/dy                       # distance along the building
    U=(X-cx)/H*depth*1.0                   # across
    V=depth
    # pane grid: columns every 0.33 across, rows every 0.55 along
    PW,PH=.30,.5
    pu=U/PW; pv=V/PH
    iu=np.floor(pu); iv=np.floor(pv)
    fu=pu-iu; fv=pv-iv
    # pixel footprint for AA
    fwu=np.abs(depth/H/PW)+1e-6; fwv=np.abs(depth/dy/PH)+1e-6
    lw=.06; lh=.10                         # mullion widths (fraction of pane)
    du=np.minimum(fu,1-fu); dv=np.minimum(fv,1-fv)
    mu=np.clip((lw-du)/fwu+.5,0,1); mv=np.clip((lh-dv)/fwv+.5,0,1)
    # major spines every 4 columns (thicker)
    mj=(np.mod(iu,4)==0)
    mu=np.maximum(mu,np.where(mj,np.clip((lw*2.2-fu)/fwu+.5,0,1),0))
    ku=np.clip(fwu/lw*.9-.4,0,1); kv=np.clip(fwv/lh*.9-.4,0,1)
    mu=lerp(mu,lw*2,ku); mv=lerp(mv,lh*2,kv)
    frame=np.maximum(mu,mv)
    # per-pane wobble -> distorted reflection
    h1=np.sin(iu*12.9898+iv*78.233)*43758.5453; h1=h1-np.floor(h1)
    h2=np.sin(iu*39.346+iv*11.135)*24634.6345; h2=h2-np.floor(h2)
    # mirror: reflected sky row
    jit=(1-np.maximum(ku,kv))
    ry=HZ-(Y-HZ)*1.0 - ((h1-.5)*18*(1+dy/H*4) + fv*6)*jit
    rx=X+((h2-.5)*30*(dy/H*3+.3)+ (fu-.5)*8)*jit
    ry=np.clip(ry,1,HZ-1)
    refl=sky_at(rx,ry)
    # fresnel: more mirror near horizon, darker interior near viewer
    n=np.clip(dy/(H-HZ),0,1)
    fres=lerp(.92,.32,n**.7)[...,None]
    interior=lerp(col('#0b0d11'),col('#050608'),n[...,None])
    # some panes lit faintly from inside (rare)
    lit=(h1>.985)&(h2>.4)
    interior=np.where(lit[...,None],interior+col('#2a2d30')*(1-n[...,None])*.6,interior)
    pane=lerp(interior,refl,fres*(.85+.3*lerp(.5,h2,jit)[...,None]))
    # gentle vertical gradient per pane (glass sheen)
    pane=pane*(1-.18*(fv*jit+.5*(1-jit))[...,None])+.04*(1-n[...,None])*(1-(fu*jit+.5*(1-jit))[...,None])
    framec=lerp(col('#121418'),col('#030405'),n[...,None])
    c=lerp(pane,framec,frame[...,None])
    # distance haze into horizon
    hz=np.exp(-dy/(H*.025))[...,None]
    c=lerp(c,col('#9aa1a8'),hz*.85)
    img[y0:y1]=c
print('glass',time.time()-t0)
img+=glow
# horizon mist band
band=np.exp(-((ys-HZ)/(H*.018))**2)[...,None]*col('#c9cdd0')*.25
img+=band
# vignette + grade (lift blacks a touch, slight cool-neutral)
vx=(xs/W-.5); vy=(ys/H-.5)
vig=1-np.clip((vx**2*1.1+vy**2*1.4),0,1)*.55
img*=vig[...,None]
img=np.clip(img,0,1)**np.array([1.0,0.99,0.97],np.float32)
img=img*0.97+0.012
out=(np.clip(img,0,1)*255+rng.random((H,W,1))*1.5).astype(np.uint8)
Image.fromarray(out).save(OUT,quality=84,progressive=True)
Image.fromarray(out).save(OUT.replace(".jpg",".webp"),quality=82,method=4)
print('done',time.time()-t0)
