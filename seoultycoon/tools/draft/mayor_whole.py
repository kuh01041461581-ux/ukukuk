import sys; sys.path[:0]=['/home/user/ukukuk/seoultycoon/tools','/tmp/claude-0/s/193150759084/scratchpad']
import mv, mayor_sheet as M, numpy as np; from PIL import Image, ImageDraw; from scipy import ndimage as ndi
S='/tmp/claude-0/s/193150759084/scratchpad/'; K=4; PX,PB=12,18
fs=np.asarray(Image.open(M.gp+'/fem_faces.png').convert('RGBA'))
def full(k):
    """잘린 시트 머리(84x86)를 오른쪽·아래로 넓혀 머리끝을 둥글게 만든다. 4배 크기 RGBA"""
    a=fs[:86,k*110:k*110+84]; b=np.asarray(Image.fromarray(a,'RGBA').resize((84*K,86*K),Image.LANCZOS)).astype(float); H,W=86*K,84*K
    o=np.zeros((H+PB*K,W+PX*K,4)); yy,xx=np.mgrid[0:H+PB*K,0:W+PX*K]/K
    # 오른쪽 끝: 마지막 16칸을 볼록하게 늘인다
    t=np.clip((yy-26)/64,0,1); bul=7.5*np.sin(np.pi*np.clip(t,0,1)**1.25)**.8; bul[yy<26]=0
    x0=68.; sx=np.where(xx<x0,xx,x0+(xx-x0)*16/(16+bul))
    # 아래: 머리카락 열만 아래로 늘이고 끝을 안쪽으로 둥글게
    L=np.clip((xx-0)/27,0,1); R=np.clip((xx-61)/30,0,1); dl=np.where(xx<27,11*np.sin(np.pi*np.clip((xx+3)/33,0,1))**.7,0); dr=np.where(xx>60,10*np.sin(np.pi*np.clip((xx-57)/36,0,1))**.7,0); d=dl+dr
    y0=66.; sy=np.where((yy<y0)|(d<=0),yy,y0+(yy-y0)*20/(20+np.maximum(d,1e-6)))
    al=ndi.map_coordinates(b[...,3],[sy*K,sx*K],order=1,cval=0); rgbp=b.copy(); m=b[...,3]>200; near=ndi.distance_transform_edt(~m,return_distances=False,return_indices=True); rgbp=b[...,:3][tuple(near)]
    for c in range(3): o[...,c]=ndi.map_coordinates(rgbp[...,c],[sy*K,sx*K],order=1,mode='nearest')
    o[...,3]=al
    sk=M.is_skin(o); CX,CY=47.,56.                                                     # 턱: 얼굴 타원 밖 아래쪽 살은 지운다(목은 상체 그림 것)
    low=(yy>66)&(((xx-CX)/27)**2+((yy-CY)/26.5)**2>1)&(xx>24)&(xx<66); o[low&(sk|(o[...,:3].sum(-1)>330)),3]=0; o[(yy>=85.5)&(xx>26)&(xx<62),3]=0
    # 머리끝은 안쪽으로 말린 곡선으로 자르고, 턱과 머리카락 사이 틈은 뒤쪽 머리(짙은 색)로 채운다
    for cx_,rx,by in ((16.,14.5,95.),(77.,15.5,94.5)):
        t=(xx-cx_)/rx; o[(yy>76)&(np.abs(xx-cx_)<rx+3)&(yy>by-13*np.clip(np.abs(t),0,1.3)**2.4),3]=0
    e=((xx-47)/36.)**2+((yy-52)/37.)**2<1; g=(o[...,3]<128)&e&(yy>52)&~((yy>76)&(np.abs(xx-46)<14)); o[g]=(44,26,28,255)
    return np.clip(o,0,255).astype(np.uint8)
def head(k,w,tall=1.06):
    a=full(k); s=w/84; W2,H2=round((84+PX)*s),round((86+PB)*s*tall); rgb,m=M.shrink(a,W2,H2); near=ndi.distance_transform_edt(~m,return_distances=False,return_indices=True); f=rgb[tuple(near)]
    bl=np.stack([ndi.gaussian_filter(f[...,c],1.) for c in range(3)],-1); f=np.clip(f+(f-bl)*.7,0,255); o=np.zeros((H2,W2,4),np.uint8); o[m,:3]=M.quant_free(f[m],56); o[m,3]=255; return Image.fromarray(o,'RGBA'),s,tall
def comp(fb,k,w,cx,chin,shade=True):
    W=Image.new('RGBA',(220,190)); dx,dy,im=mv.big(fb); b=np.asarray(im).astype(float); sk=M.is_skin(b)&(b[...,3]>0)&(b[...,1]>b[...,2]+18)
    L=b@np.array([.3,.59,.11,0]); 
    if 'fbj' in fb:                                                                    # 정장 목의 진한 주황 → 얼굴 살색 단계
        t=np.clip((L-135)/90,0,1); R=np.array([(214,150,114),(242,190,148),(255,219,178)],float)
        for c in range(3): b[...,c]=np.where(sk,np.interp(t,[0,.5,1],R[:,c]),b[...,c])
    W.alpha_composite(Image.fromarray(b.astype(np.uint8),'RGBA'),(70-30+dx,60+54+dy))
    H,s,tl=head(k,w); x=70+cx-round(47*s); y=60+chin-round(82.5*s*tl); A=np.asarray(W).copy(); h=np.asarray(H); 
    # 목: 머리 뒤 빈 곳을 상체 목 너비로 채우고 턱 밑은 그늘
    yy,xx=np.mgrid[0:190,0:220]; nx=70+(40 if 'fbj' in fb else 41); n=(np.abs(xx-nx)<15)&(yy>60+chin-16)&(yy<60+chin+4)&(A[...,3]==0); A[n]=(238,186,146,255)
    sh=(np.abs(xx-nx)<15)&(yy>60+chin-8)&(yy<60+chin+4-((xx-nx)/9)**2)&(A[...,3]>0)&M.is_skin(A.astype(float)); A[sh]=(222,160,122,255)
    W=Image.fromarray(A,'RGBA'); W.alpha_composite(H,(x,y)); return W
if __name__=='__main__':
    J,C=S+'fbj.d',M.mod+'/fb1.d'; O=Image.new('RGB',(4*480,2*500),(60,60,60)); bg=Image.new('RGBA',(220,190),(88,140,210,255))
    for r,(fb,w,ch) in enumerate(((J,78,56),(C,78,56))):
        for i,k in enumerate((None,0,2,6)):
            if k is None: im=mv.comp(3,fb)
            else: im=bg.copy(); im.alpha_composite(comp(fb,k,w,41,ch))
            O.paste(im.crop((25,18,185,184)).resize((480,498),0).convert('RGB'),(i*480,r*500))
    O.save(S+'mc.png')
