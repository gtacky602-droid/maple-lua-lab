"""Replay the actual Lua frames through the lab's Canvas2D draw() in headless Chrome."""
import argparse,functools,gzip,hashlib,json,threading
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright
from check_farka_cross import OUT,ROOT,COLORS

class Static(SimpleHTTPRequestHandler):
    def log_message(self,*_):pass

def main(frames):
    states=json.loads(gzip.decompress(frames.read_bytes()))
    src=(ROOT/'app.js').read_text('utf8')
    assert src.endswith('requestAnimationFrame(tick);\n')
    # Only freeze the real-time loop and expose the existing renderer for exact tick replay.
    js=src.removesuffix('requestAnimationFrame(tick);\n')+'window.drawAuditFrame=draw;\n'
    server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Static,directory=str(ROOT)))
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    rows={}
    try:
        with sync_playwright() as p:
            b=p.chromium.launch(channel='chrome',headless=True,args=['--disable-gpu'])
            page=b.new_page(viewport={'width':1240,'height':940})
            page.route('**/app.js*',lambda route:route.fulfill(status=200,content_type='application/javascript',body=js))
            page.goto(f'http://127.0.0.1:{server.server_port}/')
            page.wait_for_function("typeof window.drawAuditFrame==='function'")
            for name,frame in states.items():
                probe=page.evaluate("""([f,colors])=>{
                 window.drawAuditFrame(f);
                 const canvas=document.querySelector('#game'),ctx=canvas.getContext('2d');
                 const pixels=ctx.getImageData(0,0,canvas.width,canvas.height).data;
                 const result={};
                 for(const hex of colors){
                  const n=parseInt(hex.slice(1),16),r=n>>16,g=(n>>8)&255,b=n&255;
                  let count=0,x0=canvas.width,x1=-1,y0=canvas.height,y1=-1;
                  for(let i=0;i<pixels.length;i+=4)if(pixels[i]===r&&pixels[i+1]===g&&pixels[i+2]===b&&pixels[i+3]===255){
                   const j=i/4,x=j%canvas.width,y=Math.floor(j/canvas.width);++count;
                   x0=Math.min(x0,x);x1=Math.max(x1,x);y0=Math.min(y0,y);y1=Math.max(y1,y);
                  }
                  result[hex]={count,bounds:count?[x0,y0,x1,y1]:null};
                 }
                 return {result,width:canvas.width,height:canvas.height};
                }""",[frame,COLORS])
                assert max(s['count'] for s in probe['result'].values())>0,(name,probe)
                rows[name]=probe
                page.locator('#game').screenshot(path=str(OUT/(name+'-chrome.png')))
            b.close()
    finally:
        server.shutdown();server.server_close();thread.join()
    (OUT/'chrome.json').write_text(json.dumps({'rendererSHA256':hashlib.sha256(src.encode()).hexdigest(),'frames':rows},indent=2)+'\n','utf8')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('frames',type=Path);main(p.parse_args().frames)
