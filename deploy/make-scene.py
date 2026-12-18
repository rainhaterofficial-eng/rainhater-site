# Paints assets/img/scene.jpg + scene.webp: a small ray tracer. View: standing on the face of a glass skyscraper, looking straight up it into the clouds.
# Run: python3 deploy/make-scene.py assets/img/scene.jpg 2560 1600 1.25   (needs numpy + Pillow, ~1 min)
import numpy as np, sys, time
from PIL import Image
t0=time.time()
OUT=sys.argv[1]; W=int(sys.argv[2]); H=int(sys.argv[3]); SS=float(sys.argv[4]) if len(sys.argv)>4 else 1.0
RW,RH=int(W*SS),int(H*SS)
rng=np.random.default_rng(11)
def col(h): h=h.lstrip('#'); return np.array([int(h[i:i+2],16) for i in (0,2,4)],np.float32)/255
def lerp(a,b,t): return a+(b-a)*t
def sstep(e0,e1,x):
    t=np.clip((x-e0)/(e1-e0),0,1); return t*t*(3-2*t)
TS=256
tables=[rng.random((TS,TS)).astype(np.float32) for _ in range(8)]
def vnoise(u,v,k):
    T=tables[k%8]; xi=np.floor(u); yi=np.floor(v); fx=u-xi; fy=v-yi
    xi=xi.astype(np.int64)%TS; yi=yi.astype(np.int64)%TS; x1=(xi+1)%TS; y1=(yi+1)%TS
    fx=fx*fx*(3-2*fx); fy=fy*fy*(3-2*fy)
    return lerp(lerp(T[yi,xi],T[yi,x1],fx),lerp(T[y1,xi],T[y1,x1],fx),fy)
def fbm(u,v,oct,seed=0,fw=None):
    s=np.zeros_like(u); amp=.5; norm=0; f=1.0
    for i in range(oct):
        w=1.0 if fw is None else np.clip(1.6-fw*f*2.2,0,1)
        s+=amp*(w*vnoise(u,v,seed+i)+(1-w)*.5); norm+=amp; u=u*2.03+13.7; v=v*2.03+7.1; amp*=.5; f*=2.03
    return s/norm

FOV=np.radians(58); PA=FOV/RH
SUN=np.array([.10,.16,1.0],np.float32); SUN/=np.linalg.norm(SUN)
C_ZEN=col('#20242a'); C_MID=col('#3a4048'); C_HZ=col('#b9bec4'); C_NAD=col('#08090b')

def clouds(d, alt, scale, seed, ct):
    up=d[...,2]
    ok=up>1e-3
    t=np.where(ok, alt/np.where(ok,up,1), 0)
    px=d[...,0]*t; py=d[...,1]*t
    fw=t*PA/np.maximum(up,1e-3)/scale
    u=px/scale+3.3; v=py/scale+1.7
    wu=fbm(u*.5,v*.5,3,seed+20,fw*.5)-.5; wv=fbm(u*.5+3,v*.5+9,3,seed+30,fw*.5)-.5
    u=u+wu*1.0; v=v+wv*1.0
    dens=fbm(u,v,7,seed,fw)
    cover=sstep(ct,ct+.18,dens)
    # light: sun direction projected on the cloud plane
    sx,sy=SUN[0],SUN[1]; n=np.hypot(sx,sy)+1e-6
    acc=np.zeros_like(dens)
    for k in range(1,5):
        acc+=np.clip(fbm(u+sx/n*.05*k,v+sy/n*.05*k,5,seed,fw)-ct+.04,0,None)
    light=np.exp(-acc*1.1)
    sd=np.clip((d*SUN).sum(-1),0,1)
    glow=sd**10
    c=lerp(col('#5d636b'),col('#f6f7f8'),np.clip(light*.8+glow*.4,0,1)[...,None])
    edge=(1-cover)*cover*4
    c=c+(edge*glow*.6)[...,None]
    return c, cover*ok

def sky(d):
    up=d[...,2]
    e=np.clip(up,0,1)
    # looking up: zenith deep graphite, toward the (unseen) horizon brighter
    base=lerp(C_HZ,C_MID,(sstep(0,.55,e)**.8)[...,None])
    base=lerp(base,C_ZEN,(sstep(.55,1,e)**1.2)[...,None])
    base=np.where(up[...,None]<0, C_NAD, base)
    sd=np.clip((d*SUN).sum(-1),0,1)
    base=base+col('#ffffff')*(sd**600*.9+sd**60*.25+sd**8*.08)[...,None]
    c1,a1=clouds(d, 2200.0, 520.0, 0, .45)
    c2,a2=clouds(d, 5200.0, 1300.0, 5, .5)   # higher, thinner layer
    out=lerp(base,c2,(a2*.6)[...,None]); out=lerp(out,c1,a1[...,None])
    return out

# towers: (min xyz, max xyz, long axis, floor h, mullion w, seed)
INF=1e5
B=[
 ((-8,-16,-300),(8,0,INF),2),            # the tower we stand on
 ((20,-30,-300),(38,-12,420),2),         # right
 ((-48,-22,-300),(-28,-2,300),2),        # left
 ((-16,30,-300),(10,52,640),2),          # across the street (overhead)
 ((30,24,-300),(52,46,260),2),           # overhead right
 ((-70,18,-300),(-46,40,520),2),         # overhead left
 ((60,-40,-300),(84,-16,900),2),         # far right
 ((-110,-30,-300),(-84,-6,380),2),       # far left
 ((-30,70,-300),(-6,94,1100),2),         # far overhead
 ((44,80,-300),(70,104,700),2),
 ((110,40,-300),(136,66,1400),2),
 ((-150,50,-300),(-124,76,800),2),
]
BOXMIN=np.array([b[0] for b in B],np.float32); BOXMAX=np.array([b[1] for b in B],np.float32)
CAM=np.array([2.8,3.2,0],np.float32)
pitch=np.radians(-9)

def render_rows(r0,r1):
    ys=(np.arange(r0,r1,dtype=np.float32)+.5); xs=np.arange(RW,dtype=np.float32)+.5
    X,Y=np.meshgrid(xs,ys)
    f=1/np.tan(FOV/2)
    sx=(X-RW/2)/(RH/2); sy=-(Y-RH/2)/(RH/2)
    d=np.stack([sx,sy,np.full_like(sx,f)],-1)
    cp,sp=np.cos(pitch),np.sin(pitch)
    d=np.stack([d[...,0], d[...,1]*cp+d[...,2]*sp, -d[...,1]*sp+d[...,2]*cp],-1)
    d/=np.linalg.norm(d,axis=-1,keepdims=True)
    inv=1/np.where(np.abs(d)<1e-6,1e-6,d)
    best=np.full(X.shape,np.inf,np.float32); bid=np.full(X.shape,-1); bax=np.zeros(X.shape,np.int64)
    for i in range(len(B)):
        t1=(BOXMIN[i]-CAM)*inv; t2=(BOXMAX[i]-CAM)*inv
        tn=np.minimum(t1,t2); tf=np.maximum(t1,t2)
        ax=np.argmax(tn,-1); tmin=tn.max(-1); tmax=tf.min(-1)
        hit=(tmax>np.maximum(tmin,1e-3))&(tmin>1e-3)&(tmin<best)
        best=np.where(hit,tmin,best); bid=np.where(hit,i,bid); bax=np.where(hit,ax,bax)
    skyc=sky(d)
    out=skyc.copy()
    m=bid>=0
    if m.any():
        P=CAM+d*np.where(m,best,0)[...,None]
        n=np.zeros_like(d)
        sgn=-np.sign(np.take_along_axis(d,bax[...,None],-1)[...,0])
        for a in range(3): n[...,a]=np.where(bax==a,sgn,0)
        long=np.array([b[2] for b in B])[np.maximum(bid,0)]
        # coords on the face: floor coord along long axis, across = remaining axis
        cap=(bax==long)
        flax=np.where(cap,np.where(long==1,0,1),long)
        floor=np.take_along_axis(P,flax[...,None],-1)[...,0]
        long=flax
        other=3-long-bax
        other=np.where(other==long,(long+1)%3,other)
        other=np.where(other==bax,(bax+1)%3,other)
        other=np.where(other==long,(long+2)%3,other)
        across=np.take_along_axis(P,np.clip(other,0,2)[...,None],-1)[...,0]
        FH=1.4; MW=.62
        fv=floor/FH; fu=across/MW
        # derivatives for AA (screen space)
        def fwidth(a):
            gx=np.abs(np.diff(a,axis=1,append=a[:,-1:])); gy=np.abs(np.diff(a,axis=0,append=a[-1:,:]))
            g=gx+gy; return np.where(np.isfinite(g),g,9)
        wv=np.maximum(fwidth(fv),1e-4); wu=np.maximum(fwidth(fu),1e-4)
        wv=np.where(wv>3,3,wv); wu=np.where(wu>3,3,wu)
        iv=np.floor(fv); iu=np.floor(fu); a_=fv-iv; b_=fu-iu
        # floor slab (spandrel) band: thick, mullion: thin
        SP=.20; ML=.05
        dv=np.minimum(a_,1-a_); du=np.minimum(b_,1-b_)
        spand=np.clip((SP/2-dv)/wv+.5,0,1); mull=np.clip((ML/2-du)/wu+.5,0,1)
        kv=np.clip(wv/SP-.4,0,1); ku=np.clip(wu/ML-.4,0,1)
        spand=lerp(spand,SP,kv); mull=lerp(mull,ML,ku)
        # pane jitter -> imperfect reflections
        h1=np.sin(iu*12.9898+iv*78.233+bid*3.1)*43758.5453; h1=h1-np.floor(h1)
        h2=np.sin(iu*39.346+iv*11.135+bid*7.7)*24634.6345; h2=h2-np.floor(h2)
        jit=(1-np.maximum(kv,ku))[...,None]
        nn=n+jit*np.stack([(h1-.5)*.05,(h2-.5)*.05,(h1-h2)*.03],-1)*(1-np.abs(n))
        nn/=np.linalg.norm(nn,axis=-1,keepdims=True)
        cos=np.clip(-(d*nn).sum(-1),0,1)
        r=d+2*cos[...,None]*nn
        refl=sky(r)
        F=(.06+.94*(1-cos)**5)
        F=np.clip(F*1.0+.10,0,1)
        interior=col('#050607')+ (h1>.97)[...,None]*col('#20252b')*jit
        glass=lerp(interior,refl,F[...,None])
        glass=glass*(1-.12*a_[...,None]*jit)
        frame=col('#0b0c0e')*(1+.6*(n[...,1]>0)[...,None])
        # spandrel reflects a bit (dark metal)
        spc=lerp(col('#0e1013'),refl*.35,F[...,None]*.6)
        c=lerp(glass,spc,spand[...,None]); c=lerp(c,frame,mull[...,None])
        # fog toward the sky behind
        fog=(1-np.exp(-best/2600.0))**1.2
        fog=np.where(m,fog,0)[...,None]
        c=lerp(c,skyc,fog)
        # silver rim along the edges of the tower we stand on
        rim=(bid==0)&(n[...,1]>0)
        ed=np.abs(np.abs(P[...,0])-8.0)
        rimw=np.clip((.09-ed)/np.maximum(fwidth(P[...,0]),1e-3)+.5,0,1)*rim
        c=lerp(c,col('#d9dde2'),(rimw*np.exp(-best/700))[...,None]*.8)
        out=np.where(m[...,None],c,out)
    return out

img=np.zeros((RH,RW,3),np.float32)
CH=max(16,int(160*640/RW))
for r0 in range(0,RH,CH):
    img[r0:r0+CH]=render_rows(r0,min(RH,r0+CH))
print('render',time.time()-t0)
# grade: vignette, filmic curve
yy,xx=np.mgrid[0:RH,0:RW].astype(np.float32)
vig=1-np.clip(((xx/RW-.5)**2*1.0+(yy/RH-.5)**2*1.3),0,1)*.6
img*=vig[...,None]
img=img/(1+img*.15)*1.12
img=np.clip(img,0,1)
im=Image.fromarray((img*255+.5).astype(np.uint8))
if SS!=1: im=im.resize((W,H),Image.LANCZOS)
a=np.asarray(im).astype(np.int16)+rng.integers(-1,2,(H,W,1))
im=Image.fromarray(np.clip(a,0,255).astype(np.uint8))
im.save(OUT,quality=86,progressive=True)
if OUT.endswith('.jpg'): im.save(OUT[:-4]+'.webp',quality=82,method=4)
print('done',time.time()-t0)
