import os,subprocess
def pdf_escape(s):return s.replace('\\','\\\\').replace('(','\\(').replace(')','\\)')
def make_obj(n,c):
    if isinstance(c,bytes):
        return f"{n} 0 obj\n".encode() + c + b"\nendobj\n"
    else:
        return f"{n} 0 obj\n{c}\nendobj\n".encode()
def main():
    pth=os.path.expanduser('~/Downloads/christmas-tree.pdf')
    objs=[]
    objs.append(b"%PDF-1.4\n")
    # Catalog
    objs.append(make_obj(2,b"<< /Type /Catalog /Pages 3 0 R >>"))
    # Pages
    objs.append(make_obj(3,b"<< /Type /Pages /Count 1 /Kids [4 0 R] >>"))
    # Page
    # MediaBox A4: 595 842 pts
    content_stream="""q
1 0 0 1 0 0 cm
% Draw green triangles (3)
0 1 0 rg
% bottom triangle
150 150 m 300 450 l 450 150 l h f
% middle triangle
175 250 m 300 550 l 425 250 l h f
% top triangle
200 350 m 300 650 l 400 350 l h f
q
0.545 0.271 0.075 rg
% trunk rect x y w h fill
275 100 50 50 re f
Q
% Yellow star polygon
1 1 0 rg
300 700 m
306 715 l
321 715 l
310 725 l
315 740 l
300 730 l
285 740 l
290 725 l
279 715 l
294 715 l
closepath
f
% 12 coloured circles
"""+\
"".join(
 f"{c[0]} {c[1]} {c[2]} rg\n{cx} {cy} 10 0 360 arc fill\n"
 for (cx,cy,c) in [
  (150,700,(1,0,0)),(200,720,(0,1,0)),(250,700,(0,0,1)),
  (350,700,(1,0.5,0)),(400,720,(0.5,0,0.5)),(450,700,(0,1,1)),
  (175,650,(1,0,1)),(225,640,(0.5,0.3,0)),(375,650,(0.7,0.7,0)),
  (425,640,(0,0.5,0)),(300,600,(0.2,0.4,0.8)),(350,600,(0.8,0.2,0.4))
]) + \
"""Q
% Text Merry Christmas in Helvetica
BT /F1 36 Tf 200 50 Td (Merry Christmas) Tj ET
"""
    content = content_stream.encode('utf-8')
    contents_len = len(content)
    objs.append(make_obj(4,b"<< /Type /Page /Parent 3 0 R /MediaBox [0 0 595 842] /Contents 5 0 R /Resources << /Font << /F1 6 0 R >> >> >>"))
    stream_obj = b"5 0 obj\n<< /Length %d >>\nstream\n" % contents_len + content + b"\nendstream\nendobj\n"
    objs.append(stream_obj)
    fontobj=b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>'
    objs.append(make_obj(6,fontobj))
    # Calculate positions for xref
    positions = []
    pos = 0
    for o in objs:
        positions.append(pos)
        pos += len(o)
    xref_pos = pos
    pdf_data = b"".join(objs)
    # xref table
    xref = [b"xref\n0 %d\n" % (len(positions)+1)]
    xref.append(b"0000000000 65535 f \n")
    for off in positions:
        xref.append(f"{off:010} 00000 n \n".encode())
    xref_data = b"".join(xref)
    trailer = b"trailer\n<< /Size %d /Root 2 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(positions)+1, xref_pos)
    pdf_binary = pdf_data + xref_data + trailer
    with open(pth,"wb") as f:
        f.write(pdf_binary)
    try:
        subprocess.run(["lp",pth],check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    except FileNotFoundError:
        print("Error: 'lp' command not found. Please ensure CUPS is installed and 'lp' is available in your PATH.")
        try:
            out=subprocess.run(["lpstat","-p"],check=True,text=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE).stdout
            print("Available printers:\n"+out)
        except Exception:
            print("Could not list printers. Please ensure CUPS is installed and running.")
    except subprocess.CalledProcessError:
        print("Printing failed.")
        try:
            out=subprocess.run(["lpstat","-p"],check=True,text=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE).stdout
            print("Available printers:\n"+out)
        except Exception:
            print("Could not list printers. Please ensure CUPS is installed and running.")
if __name__=="__main__":main()