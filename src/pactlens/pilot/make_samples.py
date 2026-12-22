"""Generate fictional PDF fixtures. Answer labels live in a separate file."""
from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen import canvas


def build():
    base = Path('data/pilot')
    for block in (base/'source.txt').read_text(encoding='utf8').split('# ')[1:]:
        header, *pages = block.strip().split('@ ')
        key, name, title = header.strip().split(' | ')
        c = canvas.Canvas(str(base / (key+'.pdf')), pagesize=(595,842), invariant=1)
        c.setTitle(name+' - '+title)
        for n, page in enumerate(pages,1):
            def line(x,y,t,size=12,bold=False,color='#142F44'):
                c.setFillColor(HexColor(color))
                c.setFont('Helvetica-Bold' if bold else 'Helvetica',size)
                c.drawString(x,y,t)
            heading,*items=page.strip().splitlines()
            line(48,784,name,15,True)
            line(351,784,'FICTIONAL   /   TEST DOCUMENT',10,True,'#107569')
            c.setStrokeColor(HexColor('#A6C6C0'))
            c.line(48,763,547,763)
            line(48,725,title.upper(),11,True,'#107569')
            line(48,681,heading,29,True)
            y=630
            for j,item in enumerate(items,1):
                label,text=item.split(' | ')
                line(48,y,f'{n}.{j}    {label}',13,True)
                y-=23
                for row in simpleSplit(text,'Helvetica',12,488):
                    line(48,y,row)
                    y-=18
                y-=28
            assert y>52
            c.line(48,70,547,70)
            line(48,46,'PactLens   /   Development sample only',10)
            line(495,46,f'{n}  of  {len(pages)}',10)
            c.showPage()
        c.save()

if __name__=='__main__':
    build()
