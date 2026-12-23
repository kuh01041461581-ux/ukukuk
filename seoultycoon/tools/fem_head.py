"""여자 시장 머리: 부드러운 얼굴 표정 9장(work/gpt/fem_faces.png, 110칸씩)에 옆으로 풍성하게 넘긴 갈색 머리(hair3.png 아래 줄 오른쪽)를 얹는다.
heads(M) → {표정 번호: 작업판(mayor_sheet 의 CW x CH) RGBA}. 모든 표정이 같은 자리·같은 머리카락이라 조각으로 나눠도 어긋나지 않는다. 4배 크기에서 합친 뒤 줄인다."""
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
ORDER = (3, 4, 5, 9, 10, 11, 12, 13, 14); K = 4
def crop(a): ys,xs=np.nonzero(a[...,3]>127); return a[ys.min():ys.max()+1,xs.min():xs.max()+1]
def plain(img):
    a=np.asarray(img.convert('RGB')).astype(int); bg=np.median(a[:3].reshape(-1,3),axis=0); m=np.abs(a-bg).sum(-1)>100; m&=~((a[...,2]>a[...,0]+18)); lab,n=ndi.label(m); m=lab==1+int(np.argmax(ndi.sum(m,lab,range(1,n+1)))); return crop(np.dstack([a,m*255]).astype(np.uint8))
ROSE=[(255,236,212),(255,219,190),(246,190,150),(226,150,112),(190,104,80),(150,70,56),(228,72,72),(190,40,52),(255,150,130),(36,20,22),(64,34,32),(96,52,44),(130,74,58),(166,102,78),(120,170,210),(255,255,255),(200,225,245)]
def heads(M):
    W4, H4 = M.CW * K, M.CH * K; cx = (M.OX + 42) * K; oy = M.OY * K; FS = np.asarray(Image.open(M.gp + '/fem_faces.png').convert('RGBA')); old = {i: crop(FS[:, n * 110:n * 110 + 110]) for n, i in enumerate(ORDER)}
    def lay(a,s,x,y,sy=None):
        im=Image.fromarray(a,'RGBA'); im=im.resize((round(im.width*s),round(im.height*(sy or s))),Image.LANCZOS if s<1 else Image.BICUBIC); L=Image.new('RGBA',(W4,H4)); L.paste(im,(round(x),round(y))); return L
    def facelayer(i,w=76):
        a=old[i]; h=a.shape[0]*w/a.shape[1]*.98; A=np.asarray(lay(a,w*K/a.shape[1],cx-w*K*.52,oy+57*K-h*K,h*K/a.shape[0])).copy(); yy,xx=np.mgrid[0:H4,0:W4]; A[(yy>oy+34*K)&((((xx-cx-2*K)/(25*K))**2+((yy-oy-30*K)/(21.5*K))**2)>1),3]=0; return A,M.face_mask(A.astype(float))
    def skinbase(A,F):
        """얼굴만 남기고 이마를 둥글게 채운다"""
        ys,xs=np.nonzero(F); o=np.zeros_like(A); o[F]=A[F]; mid=oy+14*K; r=np.nonzero(F[mid])[0]; x0,x1=r.min(),r.max(); yy,xx=np.mgrid[0:H4,0:W4]; dome=(((xx-(x0+x1)/2)/((x1-x0)/2*0.93))**2+((yy-mid)/(34*K))**2<1)&(yy<mid)&~F; tone=np.median(A[oy+22*K:oy+30*K,cx-8*K:cx+8*K][...,:3].reshape(-1,3),axis=0); o[dome,:3]=tone*0.97; o[dome,3]=255; return o,(x0,x1)
    def wig(a,i,ww=92,top=-33,hh=None,dx=0):
        """ww: 머리카락 전체 폭(HD), top: 정수리 높이. 얼굴 뒤에는 짙은 뒷머리를 깔아 옆머리와 얼굴 사이가 비지 않게 한다"""
        A,F=facelayer(i); b,(x0,x1)=skinbase(A,F); fy=oy+int(3.0*K); up=(b[...,3]>0)&(np.arange(H4)[:,None]<fy); tone=np.median(A[oy+22*K:oy+30*K,cx-8*K:cx+8*K][...,:3].reshape(-1,3),axis=0)
        up=ndi.binary_fill_holes(up|((b[...,3]>0)&(np.arange(H4)[:,None]<fy+2))); t=np.clip((fy-np.arange(H4))/(3*K),0,1)[:,None,None]; up2=(b[...,3]>0)&(np.arange(H4)[:,None]<fy); b=b.astype(float); g=tone*0.98; up3=up|up2; b[...,:3]=np.where((up3&(np.arange(H4)[:,None]<fy))[...,None],b[...,:3]*(1-t)+g*t,b[...,:3]); b[up3,3]=255; b=np.clip(b,0,255).astype(np.uint8)
        l=b[...,:3]@[.3,.59,.11]; tl=tone@[.3,.59,.11]; m=(b[...,3]>0)&(np.arange(H4)[:,None]<oy+6*K)&(l>.5*tl)&(l<.95*tl); b[m,:3]=tone.astype(np.uint8)
        sk=(a[...,3]>0)&(a[...,0]>150)&(a[...,0]>a[...,2].astype(int)+30); lb,n=ndi.label(sk); sk=(lb==1+int(np.argmax(ndi.sum(sk,lb,range(1,n+1))))); sk=ndi.binary_dilation(ndi.binary_fill_holes(sk),iterations=4); a=a.copy(); a[sk,3]=0; sx=ww*K/a.shape[1]; sy=(hh or a.shape[0]*sx/K)*K/a.shape[0]; e=lay(a,sx,cx+dx*K-ww*K/2,oy+top*K,sy); E=np.asarray(e); hc=np.median(E[(E[...,3]>200)][:,:3],axis=0)*0.55
        W=np.zeros_like(E); yy,xx=np.mgrid[0:H4,0:W4]; back=(np.abs((xx-cx-dx*K)/(ww*K*.40))**2.6+np.abs((yy-(oy+8*K))/(44*K))**2.6<1); W[back,:3]=hc; W[back,3]=255; I=Image.fromarray(W,'RGBA'); I.alpha_composite(Image.fromarray(b,'RGBA')); I.alpha_composite(e); return np.asarray(I)
    hair = plain(Image.open(M.gp + '/hair3.png').crop((415, 440, 840, 815))); res = {}; keep = M.TONE_MODE; M.TONE_MODE = 'mid'; M.use_palette(['ff3', 'ff4', 'fd1'], ROSE)
    for i in ORDER:
        rgb, m = M.shrink(wig(hair, i), M.CW, M.CH); near = ndi.distance_transform_edt(~m, return_distances=False, return_indices=True); f = rgb[tuple(near)]; bl = np.stack([ndi.gaussian_filter(f[..., c], 1.0) for c in range(3)], -1); f = np.clip(f + (f - bl) * .6, 0, 255)
        o = np.zeros((M.CH, M.CW, 4)); o[m, :3] = M.quant(f[m], 64); o[m, 3] = 255; res[i] = o
    M.TONE_MODE = keep; return res
