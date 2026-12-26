import sys,io; sys.path[:0]=['/home/user/ukukuk/seoultycoon/tools']
import mayor_sheet as M, numpy as np; from PIL import Image
def big(p):
    b=open(p,'rb').read(); i=b.find(b'BIGH')
    if i<0: return None
    return int.from_bytes(b[i+4:i+6],'big',signed=True),int.from_bytes(b[i+6:i+8],'big',signed=True),Image.open(io.BytesIO(b[i+8:])).convert('RGBA')
ANC={'fd':(0,0),'fb':(-30,54),'ff':(18,0)}
def comp(ff,fbp=None,mod=M.mod):
    W=Image.new('RGBA',(220,190),(88,140,210,255)); OX,OY=70,60
    fh=M.orig('fh1')
    for n,p,(ax,ay) in (('fb',fbp or f'{mod}/fb1.d',(-30,54)),('fd',f'{mod}/fd1.d',(0,0)),('ff',f'{mod}/ff{ff}.d',(18,0)),('fh',f'{mod}/fh1.d',(6,-fh.height*2))):
        dx,dy,im=big(p); W.alpha_composite(im,(OX+ax+dx,OY+ay+dy))
    return W
def orig(ff):
    W=Image.new('RGBA',(110,95),(88,140,210,255))
    for n,(x,y) in (('fb1',(-15,27)),('fd1',(0,0)),(f'ff{ff}',(9,0)),('fh1',(3,-M.orig('fh1').height))): W.alpha_composite(M.orig(n),(35+x,30+y))
    return W.resize((220,190),0)
if __name__=='__main__':
    L=[orig(3),comp(3),comp(4)]; O=Image.new('RGB',(4*560,500),(60,60,60))
    for i,a in enumerate(L): O.paste(a.crop((30,10,170,160)).resize((560,600),0).crop((0,0,560,500)).convert('RGB'),(i*560,0))
    O.save('/tmp/claude-0/s/193150759084/scratchpad/mv.png')
