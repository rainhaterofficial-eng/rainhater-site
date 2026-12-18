# Paints assets/img/scene.jpg + scene.webp: a small ray tracer for the sideways glass skyscraper world.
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
SUN=np.array([-.04,.045,1.0],np.float32); SUN/=np.linalg.norm(SUN)
C_ZEN=col('#050607'); C_MID=col('#1c2026'); C_HZ=col('#aeb3b9'); C_NAD=col('#08090b')

def cloud_layer(d, y_plane, above, scale, seed, cover_t):
    # d: (...,3) dirs. returns (color, alpha)
    dy=d[...,1]
    ok=(dy>1e-3) if above else (dy<-1e-3)
    t=np.where(ok, y_plane/np.where(ok,dy,1), 0)
    px=d[...,0]*t; pz=d[...,2]*t
    fw=t*PA/np.maximum(np.abs(dy),1e-3)/scale
    u=px/scale; v=pz/scale
    wu=fbm(u*.45,v*.45,3,seed+20,fw*.45)-.5; wv=fbm(u*.45+3,v*.45+9,3,seed+30,fw*.45)-.5
    u=u+wu*1.1; v=v+wv*1.1
    dens=fbm(u,v,7,seed,fw)
    cover=sstep(cover_t,cover_t+.16,dens)
    # light march toward the sun projected onto plane
    sx,sz=SUN[0],SUN[2]
    acc=np.zeros_like(dens)
    for k in range(1,5):
        acc+=np.clip(fbm(u+sx*.06*k,v+sz*.06*k,5,seed,fw)-cover_t+.04,0,None)
    light=np.exp(-acc*(1.3 if above else .7))
    dist=np.clip(np.abs(dy),0,1)
    if above:
        dark=col('#15181d'); lit=col('#eef0f2')
    else:
        dark=col('#262a31'); lit=col('#e9ebee')
    # backlit: brighter toward sun
    sd=np.clip((d*SUN).sum(-1),0,1)
    glow=sd**8
    c=lerp(dark,lit,np.clip(light*.85+glow*.35,0,1)[...,None])
    # silver lining on thin edges toward the sun
    edge=(1-cover)*cover*4
    c=c+edge[...,None]*glow[...,None]*.5
    fade=np.exp(-t/ (scale*14))
    a=cover*fade*ok
    return c,a

def sky(d):
    dy=d[...,1]
    up=np.clip(dy,0,1); dn=np.clip(-dy,0,1)
    base=np.where(dy[...,None]>=0, lerp(C_HZ,C_MID,(up**.35)[...,None]), lerp(C_HZ,C_NAD,(dn**.3)[...,None]))
    base=np.where(dy[...,None]>=0, lerp(base,C_ZEN,(sstep(.25,1,up)**.8)[...,None]), base)
    sd=np.clip((d*SUN).sum(-1),0,1)
    base=base+col('#ffffff')*(sd**400*.55+sd**40*.18+sd**6*.06)[...,None]
    c1,a1=cloud_layer(d, 140.0, True, 190.0, 0, .47)
    c2,a2=cloud_layer(d, -110.0, False, 170.0, 3, .40)
    hz1=np.exp(-np.abs(dy)*14)[...,None]   # mist near horizon
    c1=lerp(c1,base,hz1*.7); c2=lerp(c2,base,hz1*.75)
    out=lerp(base,c1,a1[...,None]); out=lerp(out,c2,a2[...,None])
    return out

# towers: (min xyz, max xyz, long axis, floor h, mullion w, seed)
INF=1e5
B=[
 ((-8,-16,-30),(8,0,INF),2),             # the one we stand on (sideways)
 ((20,-38,30),(36,-22,INF),2),           # lower right, sideways
 ((-52,-14,70),(-34,4,INF),2),           # left, sideways
 ((-14,26,120),(8,44,INF),2),            # hanging above, sideways
 ((44,14,240),(62,32,INF),2),            # high right far
 ((-400,-80,700),(400,-62,718),0),       # crossing far below
 ((110,-400,520),(132,400,542),1),       # upright far right
 ((-210,-400,380),(-186,400,404),1),     # upright far left
 ((-90,-400,1100),(-70,400,1120),1),     # upright very far
]
BOXMIN=np.array([b[0] for b in B],np.float32); BOXMAX=np.array([b[1] for b in B],np.float32)
CAM=np.array([2.8,3.2,0],np.float32)
pitch=np.radians(-7)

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
        fog=(1-np.exp(-best/1400.0))**1.3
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
