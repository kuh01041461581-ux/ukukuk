"""여자 시장 머리: 부드러운 얼굴 표정 9장(work/gpt/fem_faces.png, 110칸씩)에 옆으로 풍성하게 넘긴 갈색 머리(hair3.png 아래 줄 오른쪽)를 얹는다.
heads(M) → {표정 번호: 작업판(mayor_sheet 의 CW x CH) RGBA}. 모든 표정이 같은 자리·같은 머리카락이라 조각으로 나눠도 어긋나지 않는다. 4배 크기에서 합친 뒤 줄인다.
자리는 원본 여자 시장에 맞춘다(fd 왼쪽 위 기준 HD 화소): 눈높이 14, 턱 끝 (41,51), 정수리 -32, 목 중심 38. 머리끝은 목 양옆으로 내려오고 목 자리는 비워 상체의 목이 보인다."""
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
ORDER = (3, 4, 5, 9, 10, 11, 12, 13, 14); K = 4
def crop(a): ys,xs=np.nonzero(a[...,3]>127); return a[ys.min():ys.max()+1,xs.min():xs.max()+1]
def plain(img):
    a=np.asarray(img.convert('RGB')).astype(int); bg=np.median(a[:3].reshape(-1,3),axis=0); m=np.abs(a-bg).sum(-1)>100; m&=~((a[...,2]>a[...,0]+18)); lab,n=ndi.label(m); m=lab==1+int(np.argmax(ndi.sum(m,lab,range(1,n+1)))); return crop(np.dstack([a,m*255]).astype(np.uint8))
ROSE=[(255,236,212),(255,219,190),(246,190,150),(226,150,112),(190,104,80),(150,70,56),(228,72,72),(190,40,52),(255,150,130),(36,20,22),(64,34,32),(96,52,44),(130,74,58),(166,102,78),(120,170,210),(255,255,255),(200,225,245)]
def heads(M):
    W4,H4=M.CW*K,M.CH*K; ox=M.OX*K; oy=M.OY*K; FS=np.asarray(Image.open(M.gp+'/fem_faces.png').convert('RGBA')); OLD={i:FS[:,n*110:n*110+110][:86,:84] for n,i in enumerate(ORDER)}
    yy,xx=np.mgrid[0:H4,0:W4]; X=(xx-ox)/K; Y=(yy-oy)/K; hair=plain(Image.open(M.gp+'/hair3.png').crop((415,440,840,815)))
    def lay(a,w,h,x,y):
        im=Image.fromarray(a,'RGBA').resize((round(w*K),round(h*K)),Image.BICUBIC); L=Image.new('RGBA',(W4,H4)); L.paste(im,(round(ox+x*K),round(oy+y*K))); return np.asarray(L).copy()
    def over(*L):
        I=Image.new('RGBA',(W4,H4))
        for l in L: I.alpha_composite(Image.fromarray(l,'RGBA'))
        return np.asarray(I).copy()
    CHX,CHY=41,51      # 턱 끝
    def face(i,x=-11,y=-30):
        A=lay(OLD[i],84,86,x,y); sk=M.is_skin(A.astype(float)); low=(Y>30)&((((X-CHX)/25)**2+((Y-27)/(CHY-27))**2)>1)&(np.abs(X-CHX+4)<22)&(sk|(Y>49)); A[low&sk,3]=0; return A,M.face_mask(A.astype(float))
    def neck(W): h=(Y>30)&(X>23.5-np.clip(Y-50,0,9)*.35)&(X<47); W[h,3]=0; c=h&(Y>44)&(Y<54-((X-37)/11)**2*2)&(X>27); W[c]=(214,146,92,255); return W      # 턱 밑은 그늘진 살색
    def optA(i,ww=88,hx=-7,top=-32,hh=93):
        A,F=face(i); b=np.zeros_like(A); b[F]=A[F]; tone=np.median(A[(np.abs(X-42)<8)&(np.abs(Y-26)<4)][:,:3],axis=0)
        r=X[F&(np.abs(Y-14)<1)]; c=(r.min()+r.max())/2; w=(r.max()-r.min())/2; dome=(((X-c)/(w*.95))**2+((Y-14)/30)**2<1)&(Y<14)&~F; b[dome,:3]=tone; b[dome,3]=255
        a=hair.copy(); sk=(a[...,3]>0)&(a[...,0]>150)&(a[...,0]>a[...,2].astype(int)+30); lb,n=ndi.label(sk); sk=lb==1+int(np.argmax(ndi.sum(sk,lb,range(1,n+1)))); a[ndi.binary_dilation(ndi.binary_fill_holes(sk),iterations=4),3]=0
        q=int(a.shape[0]*.34); up=23; e=over(lay(a[q:],ww,hh-30,hx,top+up),lay(a[:q+2],ww,up+.4,hx,top)); hc=np.median(e[e[...,3]>200][:,:3],axis=0)*.55; W=np.zeros_like(e); cxh=hx+ww/2; back=(np.abs((X-cxh)/(ww*.42))**2.6+np.abs((Y-14)/(43))**2.6<1); W[back,:3]=hc; W[back,3]=255; return over(neck(W),b,e)
    res = {}; keep = M.TONE_MODE; M.TONE_MODE = 'mid'; M.use_palette(['ff3', 'ff4', 'fd1'], ROSE)
    for i in ORDER:
        rgb, m = M.shrink(optA(i), M.CW, M.CH); near = ndi.distance_transform_edt(~m, return_distances=False, return_indices=True); f = rgb[tuple(near)]; bl = np.stack([ndi.gaussian_filter(f[..., c], 1.0) for c in range(3)], -1); f = np.clip(f + (f - bl) * .6, 0, 255)
        o = np.zeros((M.CH, M.CW, 4)); o[m, :3] = M.quant(f[m], 64); o[m, 3] = 255; res[i] = o
    M.TONE_MODE = keep; return res
