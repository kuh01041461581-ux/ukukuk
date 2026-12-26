import sys; sys.path[:0]=['/home/user/ukukuk/seoultycoon/tools','/tmp/claude-0/s/193150759084/scratchpad']
import mv, mayor_sheet as M, portrait_sheet as P, numpy as np; from PIL import Image; from scipy import ndimage as ndi
S='/tmp/claude-0/s/193150759084/scratchpad/'
# --- 비서: 원본 시트의 색을 살리고, 살결은 고르게, 눈·입은 또렷하게, 외곽선은 같은 색 계열로
def fine(a,w,h,n=56):
    rgb,m=M.shrink(a,w,h); near=ndi.distance_transform_edt(~m,return_distances=False,return_indices=True); f=rgb[tuple(near)]
    g=lambda s:np.stack([ndi.gaussian_filter(f[...,c],s) for c in range(3)],-1)
    L=f@np.array([.3,.59,.11]); sk=M.is_skin(f)&m; ed=np.abs(L-ndi.gaussian_filter(L,1.4)); flat=np.clip(1-ed/9,0,1)*ndi.gaussian_filter(sk.astype(float),.7)
    med=np.stack([ndi.median_filter(f[...,c],3) for c in range(3)],-1); out=f+(f-g(1.0))*.7; out=out*(1-flat[...,None])+med*flat[...,None]
    s=sk[...,None]*1.0; out=out+s*np.array([2,5,9])                                   # 주황 기를 덜어 낸 살색
    out=np.clip(out,0,255); o=np.zeros((h,w,4),np.uint8); o[m,:3]=M.quant_free(out[m],n); o[m,3]=255
    e=m&~ndi.binary_erosion(m,border_value=1); o[e,:3]=(o[e,:3]*.86).astype(np.uint8); return Image.fromarray(o,'RGBA')
def fit(a,W,H,fn,tol=.97):
    r=(a.shape[1]/a.shape[0])/(W/H); w,h=(round(W*r/tol),H) if r<tol else ((W,round(H/r/tol)) if r>1/tol else (W,H)); w,h=min(w,W),min(h,H); o=Image.new('RGBA',(W,H)); o.paste(fn(a,w,h),((W-w)//2,H-h)); return o
C=P.cuts(); O=Image.new('RGB',(8*264,4*264),(88,140,210)); NEW={}
for i,a in C.items():
    im=M.orig(f'f{i}'); W,H=im.width*2,im.height*2; M.use_palette([f'f{i}'],[(255,255,255)])
    old=P.fit(a,W,H,'crisp'); new=fit(a,W,H,fine); NEW[i]=new
    for r,q in ((0,old),(1,new)): q=q.resize((W*2,H*2),0); O.paste(q,(i%8*264,(i//8*2+r)*264),q)
O.save(S+'sec2.png')
# --- 시장: 얼굴 시트의 머리(머리카락까지 한 장)를 상체에 맞춰 얹는다
fs=np.asarray(Image.open(M.gp+'/fem_faces.png').convert('RGBA')); print([ (np.nonzero(fs[:,k*110:k*110+110,3]>127)[1].min(),np.nonzero(fs[:,k*110:k*110+110,3]>127)[1].max(),np.nonzero(fs[:,k*110:k*110+110,3]>127)[0].max()) for k in range(9)])
T=[('fb','/tmp/claude-0/s/193150759084/scratchpad/fbj.d'),('fb',M.mod+'/fb1.d')]
