"""What a sonar picture is made of, and how alike two sets of pictures are. Used by tests/realism.py.
   features, sectors     some fifty numbers of one picture: grain, contrast, patches, noise, dots in the water, how the seabed fades in
   per_ping, per_pair    what sonar algorithms make of it: BRINA's leading edge and three others, AKAZE, ORB, SIFT and BRISK features, BRINA's odometry, phase correlation, SOCA-CFAR, speckle filters
   forest, cnn           a machine that learns to tell two sets apart, tested on pings that it has not seen: 0.5 is no better than a coin
Pictures are beams x ranges, beam 0 on the right."""
import numpy as np, cv2, scipy.ndimage as ndi


def _acf(X):
    """autocorrelation of locally flattened X along both axes, up to 12 cells"""
    Y=X-cv2.blur(X,(25,25)); Y=Y[8:-8,8:-8]; Y=Y-Y.mean(); v=(Y*Y).mean(); return [np.array([1]+[(Y[k:]*Y[:-k]).mean()/v for k in range(1,12)]),np.array([1]+[(Y[:,k:]*Y[:,:-k]).mean()/v for k in range(1,12)])]
def _half(a):
    k=int(np.argmax(a<.5)); return k-1+(a[k-1]-.5)/(a[k-1]-a[k]) if k else 12.
def edge(X,r,smooth=5,frac=.5,lo=None,hi=None):
    """range where each beam first rises half way (in dB) from water to seabed and stays there for 11 cm; the rule of BRINA with frac = .75"""
    P=cv2.blur(X.astype(np.float32),(11,smooth)); a=np.percentile(P,8,axis=1,keepdims=True) if lo is None else lo; b=np.percentile(P,85,axis=1,keepdims=True) if hi is None else hi; up=P>a+frac*(b-a); n=max(2,int(.11/(r[1]-r[0]))); run=ndi.minimum_filter1d(up.astype(np.uint8),n,axis=1,origin=-(n//2)); k=run.argmax(1); return np.where(run.any(1),r[k],np.nan)
def features(X,r,th,water=1.6):
    """X in dB (beams x range), r in m, th in deg"""
    X=X.astype(np.float32); e=edge(X,r); em=np.nanmedian(e); f={}; dr=r[1]-r[0]; dt=np.radians(th[1]-th[0]); ix=lambda a:int(np.clip((a-r[0])/dr,0,len(r)-1))
    R=r[-1]-.05; em=min(em,R-2.2); near=X[:,ix(em+.7):ix(em+1.7)]; far=X[:,ix(min(em+2.0,R-1.0)):ix(min(em+3.6,R))]; e10=np.nanpercentile(e,10); wat=X[:,ix(water):max(ix(water)+40,ix(e10-.35))]
    for n,Z in (("near",near),("far",far)):
        a,b=_acf(Z); f["grain across "+n]=_half(a); f["grain along "+n]=_half(b); m=cv2.blur(Z,(25,25)); s=np.sqrt(np.maximum(cv2.blur((Z-m)**2,(25,25)),1e-6)); q=((Z-m)/s)[6:-6,6:-6]; f["contrast "+n]=float(np.median(s)); f["skew "+n]=float((q**3).mean()); f["peaks "+n]=float((q**4).mean())
    for n,a_,b_ in (("before the edge",-.6,-.05),("at the edge",0.,.55)):
        Z=X[:,ix(em+a_):ix(em+b_)]; q=_acf(Z)[0] if Z.shape[1]>34 else None; f["grain across "+n]=_half(q) if q is not None else np.nan
    f["fall with range"]=float(np.median(near)-np.median(far))
    T=ndi.gaussian_filter1d(np.median(X,0),12); D=X-T; bed=np.arange(len(r))[None]>((np.where(np.isfinite(e),e,em)-r[0])/dr)[:,None]+40
    # patches: how much the mean over s metres changes from place to place, dB; speckle taken out by its own size
    rm=r[None]; 
    for s in (.15,.3,.6,1.2):
        w=(max(3,int(s/dr))|1); hb=max(3,int(s/(em+1.7)/dt))|1; m=cv2.blur(D,(w,hb)); m2=m-cv2.blur(D,(min(2*w+1,len(r)-1)|1,2*hb+1)); v=m2[bed]; f["patches %.2f m"%s]=float(v.std()) if v.size>99 else np.nan
    f["water under bed"]=float(np.median(near)-np.median(wat)); f["water spread"]=float(wat.std())
    f["level of bed"]=float(np.median(near)); f["level of water"]=float(np.median(wat)); w1=np.sort(cv2.blur(wat,(1,5)).mean(1)); f["ray over water"]=float(w1[-9:].mean()-np.median(w1))
    for s in (2.0,): w=(max(3,int(s/dr))|1); hb=min(max(3,int(s/(em+1.7)/dt))|1,2*(X.shape[0]//2)-1); m=cv2.blur(D,(min(w,2*(len(r)//2)-1),hb)); v=m[bed]; f["patches %.1f m"%s]=float(v.std()) if v.size>99 else np.nan
    ef=ndi.median_filter(np.where(np.isfinite(e),e,em),3)
    for g in (1,4,12): k=max(1,int(round(g/(th[1]-th[0])))); f["edge change over %d deg"%g]=float(np.mean(np.abs(ef[k:]-ef[:-k])))
    i=((ef-r[0])/dr).astype(int); ok=(i>45)&(i<len(r)-60); al=np.mean([X[b,i[b]-40:i[b]+60] for b in np.flatnonzero(ok)],0) if ok.sum()>9 else np.zeros(100); lo,hi=al[:20].mean(),al[60:].mean(); up=(al-lo)/(hi-lo+1e-6); a=np.argmax(up>.2); c=np.argmax(up>.8); f["edge width"]=float((c-a)*dr)
    # single bright dots: peaks well over their surroundings, on the bed and in the water in front of it
    M=cv2.blur(X,(41,41)); pk=(X==ndi.maximum_filter(X,(7,7))); area=lambda k:float((k*(rm*dt*dr)).sum())+1e-6; wtr=(rm<ef[:,None]-.1)&(rm>water); f["dots on bed per m2"]=float((pk&(X>M+9)&bed).sum()/area(bed)); dot=pk&(X>np.median(wat)+10); lo_,hi_=(rm<ef[:,None]-1.4)&(rm>water),(rm<ef[:,None]-.1)&(rm>=ef[:,None]-1.4)&(rm>water); f["dots in open water per m2"]=float((dot&lo_).sum()/area(lo_)) if lo_.sum()>2000 else np.nan; f["dots just before the bed per m2"]=float((dot&hi_).sum()/area(hi_))
    q=(dot&wtr); nb_,nr_=max(1,X.shape[0]//20),max(1,int(.4/dr)); a_,b_=X.shape[0]//nb_*nb_,X.shape[1]//nr_*nr_; c_=q[:a_,:b_].reshape(a_//nb_,nb_,b_//nr_,nr_).sum((1,3)); w_=wtr[:a_,:b_].reshape(a_//nb_,nb_,b_//nr_,nr_).mean((1,3))>.9; c_=c_[w_]; f["dots in water: how clumped"]=float(np.log((c_.var()+.05)/(c_.mean()+.05))) if len(c_)>8 else np.nan
    ow=X[lo_&(np.abs(th)[:,None]%21.6>1.2)] if lo_.any() else np.zeros(1); hi95=np.percentile(ow,[50,95,99,99.8]) if ow.size>400 else np.full(4,np.nan)      # open water: how far its brightest cells stand over the middle
    for n,v in (("95",hi95[1]),("99",hi95[2]),("99.8",hi95[3])): f["dots in water: %s %% over the middle"%n]=float(v-hi95[0])
    # how the bed fades in: level before the edge over the open water
    ec=np.clip(((ef-r[0])/dr).astype(int),0,len(r)-1); w0=float(np.median(wat))
    for d_ in (.25,.7,1.3): k_=np.maximum(ec-int(d_/dr),0); ok_=k_>int((water-r[0])/dr); f["level %.2g m before the edge"%d_]=float(np.median([X[b,max(k_[b]-8,0):k_[b]+8].mean() for b in np.flatnonzero(ok_)])-w0) if ok_.sum()>9 else np.nan
    for d_ in (.3,.6,1.0): k_=int((em-d_-r[0])/dr); z_=X[:,max(k_-int(.12/dr),0):k_+int(.12/dr)] if k_>int(.25/dr) else np.zeros((1,1)); q_=np.percentile(z_,(90,99))-w0 if z_.size>99 else (np.nan,np.nan); f["bright tenth %.1f m before the edge"%d_]=float(q_[0]); f["brightest %.1f m before the edge"%d_]=float(q_[1])
    # inside each array of a BlueView the outer edge gains on the inner part with range: the frequency falls from the inner to the outer edge
    u=(np.abs(th)%21.35)/21.35; o,i_=u>.75,(u>.2)&(u<.45); lv=lambda a,b:X[:,ix(a):ix(b)].mean(1)
    for n,v in (("near",lv(4.2,5.4)),("far",lv(6.4,7.8))): f["outer edge over inner, "+n]=float(v[o].mean()-v[i_].mean()) if o.any() and i_.any() else np.nan
    z_=[X[b,max(ix(em)-int(.6/dr),0):ix(em)+int(.2/dr)].mean() for b in range(len(th))]; z_=np.array(z_); f["outer edge over inner, at the first echo"]=float(z_[o].mean()-z_[i_].mean()) if o.any() and i_.any() else np.nan
    # does the level climb smoothly towards the bed, or in a step where the ground straight below comes in?
    pf=cv2.blur(np.median(X,0)[None].astype(np.float32),(max(1,int(.05/dr)),1))[0]; k0,k1,g_=ix(water),max(ix(em-.3),ix(water)+2),max(1,int(.1/dr)); f["steepest step before the edge"]=float((pf[k0+g_:k1+g_]-pf[k0:k1]).max())
    # fingers: how much the level just before the bed changes across the fan, at widths of 2 to 8 degrees, dB
    fz=X[:,max(ix(em)-int(.5/dr),0):ix(em)+int(.35/dr)]; fb_=cv2.blur(fz,(max(3,int(.25/dr)),max(3,int(2/(th[1]-th[0]))))); fw=fb_-cv2.blur(fb_,(1,2*int(4/(th[1]-th[0]))+1)); f["fingers in the first echo"]=float(fw.std())
    az_=X[:,max(ix(em)-int(.8/dr),0):ix(em)+int(.3/dr)]; q_=len(th)//2; az_=np.stack([az_[k:k+q_].mean(0) for k in (0,len(th)-q_)]); f["arcs before the bed"]=float((az_-cv2.blur(az_.astype(np.float32),(2*int(.12/dr)+1,1))).std())
    mid=float(np.median(X[:,ix(em+.3):ix(min(em+3.3,R))]))
    for n,(a,b) in enumerate(((.3,.9),(.9,1.6),(1.6,2.4),(2.4,3.3))): f["level at %.1f m past the edge"%((a+b)/2)]=float(np.median(X[:,ix(min(em+a,R-.4)):ix(min(em+b,R))])-mid)
    m=cv2.blur(D,(15,9)); f["dark spots"]=float((m[bed]<-6).mean()); f["bright spots"]=float((m[bed]>5).mean())
    return f
def sectors(X,r,th,n=4):
    """the same numbers for n parts of the fan, as n samples"""
    k=len(th)//n; return [features(X[i*k:(i+1)*k],r,th[i*k:(i+1)*k]) for i in range(n)]
def table(sets,scale=None):
    """sets: name -> list of feature dicts"""
    keys=list(next(iter(sets.values()))[0]); M={n:np.array([[f[k] for k in keys] for f in v],float) for n,v in sets.items()}; return keys,M


u8=lambda V:(np.clip(V,0,1)*255).astype(np.uint8)
# ---- where the seabed starts
def edge_brina(V,r): return edge(V,r,frac=.75)                                            # 75 % of the way from water to seabed, held for 11 cm (BRINA, Sec. II)
def edge_gradient(V,r):                                                                       # steepest rise of the smoothed profile
    P=cv2.GaussianBlur(V.astype(np.float32),(0,0),6,sigmaY=3); g=P[:,16:]-P[:,:-16]; return r[g.argmax(1)+8]
def edge_threshold(V,r):                                                                      # one threshold for the whole picture (Otsu)
    P=cv2.blur(V.astype(np.float32),(11,5)); t,_=cv2.threshold(u8(P),0,255,cv2.THRESH_OTSU); k=(P>t/255).argmax(1); return r[k]
def edge_path(V,r,stiff=3):                                                                   # best path across the beams (dynamic programming)
    P=cv2.GaussianBlur(V.astype(np.float32),(0,0),5,sigmaY=2); g=np.maximum(P[:,16:]-P[:,:-16],0); C=np.zeros_like(g); B=np.zeros(g.shape,np.int16); C[0]=g[0]; w=2*stiff+1
    for b in range(1,len(g)): m=ndi.maximum_filter1d(C[b-1],w); off=np.stack([np.roll(C[b-1],-k) for k in range(-stiff,stiff+1)]); B[b]=off.argmax(0)-stiff; C[b]=g[b]+m
    k=np.zeros(len(g),int); k[-1]=C[-1].argmax()
    for b in range(len(g)-1,0,-1): k[b-1]=np.clip(k[b]+B[b][k[b]],0,g.shape[1]-1)
    return r[k+8]
# ---- features and motion between two pings
def ground(kp,r,th,h): b=np.array([k.pt[1] for k in kp]); c=np.array([k.pt[0] for k in kp]); R=np.interp(c,np.arange(len(r)),r); a=np.radians(np.interp(b,np.arange(len(th)),th)); g=np.sqrt(np.maximum(R*R-h*h,1e-6)); return np.c_[g*np.cos(a),g*np.sin(a)]
def rigid(P,Q): p,q=P.mean(0),Q.mean(0); H=(P-p).T@(Q-q); a=np.arctan2(H[0,1]-H[1,0],H[0,0]+H[1,1]); c,s=np.cos(a),np.sin(a); R=np.array([[c,-s],[s,c]]); return R,q-R@p,a
def odometry(A,B,r,th,h,make,yaw=None,tol=.06,far=.5,ratio=.8,seed=0):
    """BRINA's F1: features beyond the edge, laid on a flat seabed, matched, held to the gyro, three numbers by RANSAC and least squares"""
    d=make(); n=getattr(d,"defaultNorm",lambda:cv2.NORM_HAMMING)(); F=[]
    for V in (A,B):
        kp,ds=d.detectAndCompute(u8(V),None); e=edge_brina(V,r); e=np.where(np.isfinite(e),e,9); k=[i for i,q in enumerate(kp) if np.interp(q.pt[0],np.arange(len(r)),r)>max(e[int(np.clip(round(q.pt[1]),0,len(e)-1))]+.05,h+.05)]; F.append(([kp[i] for i in k],ds[k] if ds is not None and k else None))
    (ka,da),(kb,db)=F; out=dict(features=(len(ka)+len(kb))/2,matches=0,inliers=0,share=0.,step=(np.nan,)*3)
    if da is None or db is None or len(ka)<3 or len(kb)<3: return out
    m=[p for p in cv2.BFMatcher(n).knnMatch(da,db,k=2) if len(p)==2]; m=[p[0] for p in m if p[0].distance<ratio*p[1].distance]; P,Q=ground(ka,r,th,h),ground(kb,r,th,h); i,j=np.array([q.queryIdx for q in m],int),np.array([q.trainIdx for q in m],int); out["matches"]=len(m)
    if len(m)<3: return out
    P,Q=P[i],Q[j]; ok=np.hypot(*(P-Q).T)<far; P,Q=P[ok],Q[ok]; rng=np.random.default_rng(seed); best=None
    if len(P)<3: return out
    for _ in range(400):
        a=rng.choice(len(P),2,replace=False); R,t,ang=rigid(Q[a],P[a])
        if yaw is not None and abs(np.degrees(ang)-yaw)>2.: continue
        e=np.hypot(*(Q@R.T+t-P).T)<tol
        if best is None or e.sum()>best.sum(): best=e
    if best is None or best.sum()<3: return out
    for _ in range(3): R,t,ang=rigid(Q[best],P[best]); best=np.hypot(*(Q@R.T+t-P).T)<tol
    out.update(inliers=int(best.sum()),share=float(best.mean()),step=(float(t[0]),float(t[1]),float(np.degrees(ang))),rest=float(np.sqrt(np.mean(np.sum((Q@R.T+t-P)[best]**2,1)))));  return out
def flat(V,r,th,h,res=.02,reach=5.5,wide=4.5):
    """the ping laid on a flat seabed: x ahead, y left"""
    nx,ny=int(reach/res),int(2*wide/res); X,Y=np.meshgrid((np.arange(nx)+.5)*res+1.0,(np.arange(ny)+.5)*res-wide,indexing="ij"); R=np.sqrt(X*X+Y*Y+h*h); a=np.degrees(np.arctan2(Y,X)); return cv2.remap(V.astype(np.float32),((R-r[0])/(r[1]-r[0])).astype(np.float32),((a-th[0])/(th[1]-th[0])).astype(np.float32),cv2.INTER_LINEAR,borderValue=0)
def fourier(A,B,r,th,h,yaw=0.):
    """phase correlation of the two pings laid on the ground, the turn taken from the gyro"""
    a,b=[ndi.gaussian_filter(q,1.2)-ndi.gaussian_filter(q,12) for q in (flat(A,r,th,h),flat(B,r,th+yaw,h))]; w=cv2.createHanningWindow(a.shape[::-1],cv2.CV_32F); (dx,dy),p=cv2.phaseCorrelate(b.astype(np.float32)*w,a.astype(np.float32)*w); return dict(step=(dy*.02,dx*.02),peak=float(p))
def cfar(V,guard=4,train=14,pfa_db=.13):
    """smallest-of cell averaging along the range, as in Bruce-SLAM: cells that stand out from both sides"""
    P=V.astype(np.float32); k=np.zeros(2*(guard+train)+1,np.float32); k[:train]=1/train; a=cv2.filter2D(P,-1,k[None]); b=cv2.filter2D(P,-1,k[::-1][None].copy()); return P>np.minimum(a,b)+pfa_db+.0*P
def looks(V): Z=V-cv2.blur(V.astype(np.float32),(21,21)); return float(Z.var())
MORE=cv2 if hasattr(cv2,"AKAZE_create") else getattr(cv2,"xfeatures2d",None)      # OpenCV 5 keeps AKAZE and BRISK in its contrib package
MAKERS=dict(AKAZE=lambda:MORE.AKAZE_create(threshold=.0008),ORB=lambda:cv2.ORB_create(1500,fastThreshold=8),SIFT=lambda:cv2.SIFT_create(1500,contrastThreshold=.02),BRISK=lambda:MORE.BRISK_create(18)); [MAKERS.pop(n) for n in ("AKAZE","BRISK") if not hasattr(MORE,n+"_create")]


def iqr(x): x=x[np.isfinite(x)]; return float(np.subtract(*np.percentile(x,(75,25)))) if len(x)>4 else np.nan
def per_ping(V,r,th,h):
    """V: picture 0..1. What single-ping algorithms say"""
    f={}; e=edge_brina(V,r); g=edge_gradient(V,r); t=edge_threshold(V,r); p=edge_path(V,r); k=max(1,round(1/(th[1]-th[0]))); ok=np.isfinite(e)
    f["edge: beams found"]=float(ok.mean()); d=lambda a:float(np.nanmedian(np.abs(a[k:]-a[:-k]))); f["edge (BRINA): jump between beams, m"]=d(e)+.005; f["edge (gradient): jump, m"]=d(g)+.005; f["edge (path): jump, m"]=d(p)+.005; m=lambda a:float(np.nanmedian(np.abs(a-e))); f["gradient against BRINA, m"]=m(g)+.01; f["threshold against BRINA, m"]=m(t)+.01; f["path against BRINA, m"]=m(p)+.01
    for n,mk in MAKERS.items(): kp=mk().detect(u8(V),None); f["features "+n]=len(kp)+1.; f["size of features "+n]=float(np.median([q.size for q in kp])) if kp else 0.
    c=cfar(V); f["CFAR: cells, %"]=100*float(c.mean())+.01; n,_,st,_=cv2.connectedComponentsWithStats(c.astype(np.uint8)); f["CFAR: blobs"]=float((st[1:,4]>=6).sum())+1; f["CFAR: size of blobs"]=float(np.median(st[1:,4][st[1:,4]>=6])) if (st[1:,4]>=6).any() else 0.
    em=np.nanmedian(e) if ok.any() else r[len(r)//2]; bed=V[:,min(int((em+.5-r[0])/(r[1]-r[0])),len(r)-80):]; v0=looks(bed)+1e-9; f["speckle left by median filter"]=looks(cv2.medianBlur(u8(bed),5)/255.)/v0; w=bed.astype(np.float32); mu=cv2.blur(w,(7,7)); va=np.maximum(cv2.blur((w-mu)**2,(7,7)),1e-9); lee=mu+np.maximum(va-np.median(va),0)/va*(w-mu); f["speckle left by Lee filter"]=looks(lee)/v0; f["speckle left by bilateral filter"]=looks(cv2.bilateralFilter(w,7,.2,3))/v0
    return f
def per_pair(V,W,r,th,h,yaw=None):
    """what two pings in a row give: BRINA's odometry with four kinds of features, phase correlation, and how well the edge comes back"""
    f={}
    for n in [n for n in ("AKAZE","ORB","SIFT") if n in MAKERS]: o=odometry(V,W,r,th,h,MAKERS[n],yaw=yaw); f["odometry %s: matches"%n]=o["matches"]+1.; f["odometry %s: inliers"%n]=o["inliers"]+1.; f["odometry %s: share of inliers"%n]=o["share"]+.02; f["odometry %s: rest, m"%n]=o.get("rest",.06)
    f["phase correlation: peak"]=fourier(V,W,r,th,h,yaw=yaw or 0.)["peak"]+.01; a,b=edge_brina(V,r),edge_brina(W,r); f["edge change from ping to ping, m"]=float(np.nanmedian(np.abs(a-b)))+.01; return f
def off(real,other):
    """how many times off, on average over the measures: exp of the mean |log ratio| of the medians"""
    K=list(real[0]); R={k:np.nanmedian([q[k] for q in real]) for k in K}; O={k:np.nanmedian([q[k] for q in other]) for k in K}; l={k:float(np.log((O[k]+1e-6)/(R[k]+1e-6))) for k in K}; return float(np.exp(np.mean(np.abs(list(l.values()))))),l
# ---- the machine
def patches(V,r,th,n,rng,size=64,rmin=None):
    """square pieces that hold the edge or the bed: 64 beams x 64 cells of 1 cm"""
    e=edge_brina(V,r); em=np.nanmedian(e); lo=max(0,int((em-.6-r[0])/(r[1]-r[0]))); b=rng.integers(4,V.shape[0]-size-4,n); c=rng.integers(min(lo,V.shape[1]-size-5),V.shape[1]-size-4,n); return np.stack([V[i:i+size,j:j+size] for i,j in zip(b,c)]).astype(np.float32)
def look(P):
    """numbers of a piece for the forest: spectrum, histogram, local patterns"""
    out=[]; w=np.hanning(P.shape[1])[:,None]*np.hanning(P.shape[2])[None]; fy,fx=np.meshgrid(np.fft.fftfreq(P.shape[1]),np.fft.rfftfreq(P.shape[2]),indexing="ij"); k=np.hypot(fx,fy); a=np.arctan2(np.abs(fy),fx)
    for p in P:
        z=(p-p.mean())/(p.std()+1e-6); S=np.log(np.abs(np.fft.rfft2(z*w))**2+1e-3); s=[S[(k>=u)&(k<v)&(a>=c)&(a<d)].mean() for u,v in zip((.02,.05,.1,.16,.24,.33),(.05,.1,.16,.24,.33,.5)) for c,d in ((0,.5),(.5,1.07),(1.07,1.6))]; q=np.quantile(z,(.01,.05,.25,.5,.75,.95,.99)); g=cv2.blur(z.astype(np.float32),(15,15)); n=[(z[1:]>z[:-1]).mean(),((z[1:-1,1:-1]>z[:-2,1:-1])&(z[1:-1,1:-1]>z[2:,1:-1])&(z[1:-1,1:-1]>z[1:-1,:-2])&(z[1:-1,1:-1]>z[1:-1,2:])).mean()]
        out.append([*s,*q,(z**3).mean(),(z**4).mean(),g.std(),*n,p.mean(),p.std()])
    return np.array(out,np.float32)
def forest(Xr,gr,Xs,gs,seed=0,same=False):
    """balanced accuracy and AUC on pings left out, real and simulated ones alike. g: which ping a piece is from"""
    from sklearn.ensemble import RandomForestClassifier; from sklearn.metrics import roc_auc_score
    rng=np.random.default_rng(seed); ur,us=np.unique(gr),rng.permutation(np.unique(gs)); acc,auc=[],[]; parts=[[q] for q in ur] if same else np.array_split(us,len(ur))
    for i,q in enumerate(ur):
        a,b=gr!=q,~np.isin(gs,parts[i]); X=np.r_[Xr[a],Xs[b]]; y=np.r_[np.ones(a.sum()),np.zeros(b.sum())]; m=RandomForestClassifier(300,min_samples_leaf=3,class_weight="balanced",random_state=seed,n_jobs=2).fit(X,y); p=m.predict_proba(np.r_[Xr[~a],Xs[~b]])[:,1]; t=np.r_[np.ones((~a).sum()),np.zeros((~b).sum())]; acc.append(.5*((p[t==1]>.5).mean()+(p[t==0]<=.5).mean())); auc.append(roc_auc_score(t,p))
    return float(np.mean(acc)),float(np.mean(auc))
def cnn(Pr,gr,Ps,gs,seed=0,epochs=12,same=False):
    """the same with a small network that looks at the pieces themselves, each set to mean 0 and spread 1"""
    import torch,torch.nn as nn; from sklearn.metrics import roc_auc_score; torch.set_num_threads(2); rng=np.random.default_rng(seed); ur,us=np.unique(gr),rng.permutation(np.unique(gs)); parts=[[q] for q in ur] if same else np.array_split(us,len(ur)); acc,auc=[],[]; N=lambda P:torch.from_numpy(((P-P.mean((1,2),keepdims=True))/(P.std((1,2),keepdims=True)+1e-3))[:,None])
    for i,q in enumerate(ur):
        torch.manual_seed(seed); a,b=gr!=q,~np.isin(gs,parts[i]); X=torch.cat([N(Pr[a]),N(Ps[b])]); y=torch.cat([torch.ones(int(a.sum())),torch.zeros(int(b.sum()))]); w=torch.where(y>0,.5/y.mean(),.5/(1-y.mean())); C=lambda i,o:nn.Sequential(nn.Conv2d(i,o,3,padding=1,bias=False),nn.BatchNorm2d(o),nn.ReLU(),nn.MaxPool2d(2)); m=nn.Sequential(C(1,16),C(16,32),C(32,48),C(48,64),nn.AdaptiveAvgPool2d(1),nn.Flatten(),nn.Dropout(.3),nn.Linear(64,1)); o=torch.optim.AdamW(m.parameters(),2e-3,weight_decay=.02); sch=torch.optim.lr_scheduler.OneCycleLR(o,4e-3,epochs*(len(X)//48+1))
        for _ in range(epochs):
            for k in torch.randperm(len(X)).split(48):
                x=X[k]; x=torch.flip(x,[2]) if rng.random()<.5 else x; o.zero_grad(); l=(nn.functional.binary_cross_entropy_with_logits(m(x)[:,0],y[k],weight=w[k])); l.backward(); o.step(); sch.step()
        m.eval()
        with torch.no_grad(): p=torch.sigmoid(m(torch.cat([N(Pr[~a]),N(Ps[~b])]))[:,0]).numpy()
        t=np.r_[np.ones((~a).sum()),np.zeros((~b).sum())]; acc.append(.5*((p[t==1]>.5).mean()+(p[t==0]<=.5).mean())); auc.append(roc_auc_score(t,p))
    return float(np.mean(acc)),float(np.mean(auc))
