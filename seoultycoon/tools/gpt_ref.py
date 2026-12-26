"""GPT 건물 시트의 구도 참고 그림을 만든다: python3 tools/gpt_ref.py out.png 이름1 이름2 이름3 이름4 (직접 그린 새 건물만, 게임 원본 그림은 넣지 않는다)"""
import sys; sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import pixel_hd as A, pixel_hd2 as B, pixel_hd3 as C, dotify as DT; from PIL import Image
F={'mireuk':C.mireuk,'ballpark':C.ballpark,'church':B.church,'arts':B.arts,'palace':A.palace,'costco':A.costco,'buyoung':A.buyoung,'harim':A.harim,'maryong':A.maryong,'library':B.library,'jeonsu':B.jeonsu,'chunpo':B.chunpo,'horse':B.horse}
out=sys.argv[1]; W=Image.new('RGB',(1024,1024),(255,0,255))
for i,n in enumerate(sys.argv[2:]):
    F[n](); q=DT.LAST_HD; q=q.crop(q.getbbox()); q=q.resize((q.width*2,q.height*2),0); W.paste(q,(i%2*512+(512-q.width)//2,i//2*512+480-q.height),q)
W.save(out)
