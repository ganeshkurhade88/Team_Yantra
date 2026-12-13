"""Run with python3 practice.py. Only the loopback interface is used."""
import json,sys,os,select,time,subprocess,secrets,webbrowser,threading,urllib.parse
from pathlib import Path
from http.server import HTTPServer,BaseHTTPRequestHandler
import duel, duel9, argparse, queue
SEEDS={9:901,27:904}
ROOT=Path(__file__).resolve().parent
class Player:
    def __init__(self,entry):
        self.name=entry['name'][:64]
        self.p=subprocess.Popen([sys.executable,'-I','-B','-u',str(ROOT/'isolated.py')],
           stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
           env={'LANG':'C.UTF-8'},cwd='/',bufsize=0)
        try:
            deadline=time.monotonic()+2
            if self.read(deadline)!='ready':raise ValueError('Worker unavailable')
            self.write(entry['code'],deadline)
            self.keys=self.read(deadline)
            k=self.keys
            if type(k)!=list or any(type(i)!=str or i not in duel.COST for i in k) or len(set(k))!=len(k) or sum(duel.COST[i] for i in k)>3:
                raise ValueError('Invalid SENSORS. Use unique names within 3 points.')
        except Exception as e:
            self.close()
            raise ValueError(self.name+' — '+str(e))
    def close(self):
        self.p.kill()
        self.p.wait()
        self.p.stdin.close()
        self.p.stdout.close()
    def write(self,obj,end):
        data=memoryview((json.dumps(obj)+'\n').encode())
        while data:
            if not select.select([],[self.p.stdin],[],max(0,end-time.monotonic()))[1]:raise ValueError('Write timeout')
            data=data[os.write(self.p.stdin.fileno(),data[:4096]):]
    def read(self,end):
        buf=b''
        while len(buf)<4096:
            if time.monotonic()>=end or not select.select([self.p.stdout],[],[],max(0,end-time.monotonic()))[0]:
                raise ValueError('Controller timeout')
            chunk=os.read(self.p.stdout.fileno(),4096)
            if not chunk:raise ValueError('Controller stopped')
            buf+=chunk
            if b'\n' in buf:
                val=json.loads(buf)
                if type(val)==dict:raise ValueError(str(val.get('error','Invalid reply'))[:250])
                return val
        raise ValueError('Reply too long')
    def decide(self,data):
        start=time.monotonic()
        try:
            self.write(data,start+.25)
            action=self.read(start+.25)
            if type(action)!=str or action not in ('F','L','R','W'):raise ValueError('Expected F, L, R or W')
            return action,round((time.monotonic()-start)*1000,3)
        except Exception as e:raise ValueError(self.name+' — '+str(e))
LINUX=sys.platform.startswith("linux")

class PortablePlayer:
    """For the locally chosen trusted script only. No browser source execution."""
    def __init__(self,entry):
        self.name=entry['name']
        self.p=subprocess.Popen([sys.executable,'-I','-B','-u',str(ROOT/'portable.py')],
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
        self.q=queue.Queue(2)
        def reader():
            while True:
                line=self.p.stdout.readline(4096)
                if not line:return
                self.q.put_nowait(line)
        threading.Thread(target=reader,daemon=True).start()
        try:
            self.keys=self.ask(entry['code'],2)
            k=self.keys
            if type(k)!=list or any(type(i)!=str or i not in duel.COST for i in k) or len(set(k))!=len(k) or sum(duel.COST[i] for i in k)>3:
                raise ValueError('Invalid sensor list')
        except Exception:
            self.close()
            raise
    def ask(self,data,limit):
        self.p.stdin.write((json.dumps(data)+chr(10)).encode())
        self.p.stdin.flush()
        try:val=json.loads(self.q.get(timeout=limit))
        except queue.Empty:raise ValueError('Controller timeout')
        if isinstance(val,dict):raise ValueError(str(val.get('error','Invalid result'))[:250])
        return val
    def decide(self,s):
        t=time.monotonic()
        action=self.ask(s,.25)
        if action not in ('F','L','R','W'):raise ValueError('Expected F, L, R or W')
        return action,round(1000*(time.monotonic()-t),3)
    def close(self):
        self.p.kill()
        self.p.wait()
        self.p.stdin.close()
        self.p.stdout.close()

class Match:
    def __init__(self):
        self.players=[]
    def close(self):
        for p in self.players:p.close()
        self.players=[]
    def start(self,data):
        self.close()
        entries=data['bots']
        if len(entries)!=1:raise ValueError('Select one controller.')
        engine = duel9 if data['size']==9 else duel
        self.a=engine.Arena(SEEDS[data['size']])
        if len(entries)==1:self.a.pos[1]=(-10,-10)
        self.blocks=[0,0]
        self.steps=[0,0]
        for b in entries:self.players.append(Player(b) if LINUX else PortablePlayer(b))
        return dict(self.frame([]),floor=sorted(self.a.floor))
    def advance(self):
        if not self.players:raise ValueError('Start a new race.')
        a=self.a
        readings=[a.sense(i,p.keys) for i,p in enumerate(self.players)]
        replies=[p.decide(s) for p,s in zip(self.players,readings)]
        actions=[r[0] for r in replies]
        a.advance(actions+['W']*(2-len(actions)))
        for i,m in enumerate(actions):
            self.blocks[i]+=int(a.blocked[i])
            self.steps[i]+=int(m=='F' and not a.blocked[i])
        return self.frame(replies)
    def frame(self,replies):
        a=self.a
        bots=[]
        for i,p in enumerate(self.players):
            action,ms=replies[i] if replies else ('-',0)
            bots.append(dict(name=p.name,pos=a.pos[i],heading=a.heading[i],token=a.token[i],
                blocked=a.blocked[i],blocks=self.blocks[i],steps=self.steps[i],time=ms,action=action,
                distance=-a.rank(i)[1],sensors={k:v for k,v in a.sense(i,p.keys).items() if k in p.keys}))
        done=any(b['token'] and b['distance']==0 for b in bots) or a.turn>=240
        result=''
        if done:
            result='Finished' if bots[0]['token'] and not bots[0]['distance'] else 'Time limit'
            self.close()
        return dict(turn=a.turn,bots=bots,result=result)
match=Match()
key='/'+secrets.token_urlsafe(24)+'/'
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def send(self,data,kind='application/json'):
        body=data.encode() if kind.startswith('text') else json.dumps(data).encode()
        self.send_response(200)
        self.send_header('Content-Type',kind+'; charset=utf-8')
        self.send_header('Content-Length',str(len(body)))
        self.send_header('Cache-Control','no-store')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Content-Security-Policy',"default-src 'none'; connect-src 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; frame-ancestors 'none'; img-src data:")
        self.end_headers()
        self.wfile.write(body)
    def do_GET(self):
        if self.headers.get('Host')!=host or self.path!=key:return self.send_error(404)
        self.send((ROOT/'index.html').read_text(),'text/html')
    def do_POST(self):
        if self.headers.get('Host')!=host or self.headers.get('Origin')!='http://'+host or self.path!=key or self.headers.get('Content-Type')!='application/json':return self.send_error(403)
        try:
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<=1600000:raise ValueError('Request size limit')
            data=json.loads(self.rfile.read(n))
            op=data['op']
            size=data.get('size',27)
            if size not in (9,27):raise ValueError('Select 9 or 27')

            if op=='info':
                out=dict(name=source.name,upload=LINUX)
            elif op=='start':
                if data.get('entry') is not None and LINUX:
                    entry=data['entry']
                else:
                    entry=local_entry() if data.get('newBatch',True) else match.batch
                if data.get('newBatch',True):match.batch=entry
                out=match.start(dict(bots=[match.batch],size=size))
            elif op=='preview':
                engine=duel9 if size==9 else duel
                a=engine.Arena(SEEDS[size])
                out=dict(turn=0,floor=sorted(a.floor),result='',bots=[dict(name='Blue',pos=a.pos[0],heading=1,token=False,blocked=False,blocks=0,steps=0,time=0,action='-',distance=-a.rank(0)[1],sensors={})])
            elif op=='step':out=match.advance()
            elif op=='stop':match.close();out={}
            else:raise ValueError('Unknown operation')
        except Exception as e:
            match.close()
            out=dict(error=str(e)[:350])
        self.send(out)
def local_entry():
    if source.suffix.lower()!='.py' or source.stat().st_size>100000:
        raise ValueError('Choose a Python file up to 100 KB.')
    return dict(name=source.name,code=source.read_text(encoding='utf-8-sig'))

def main():
    global host,source
    parser=argparse.ArgumentParser(description='Run your own controller on two practice mazes.')
    parser.add_argument('file',type=Path,nargs='?',default=ROOT.parent/'team.py')
    parser.add_argument('--check',action='store_true')
    parser.add_argument('--no-browser',action='store_true')
    args=parser.parse_args()
    source=args.file.resolve()
    if not LINUX: print('Use only trusted code. This platform runs the selected local script without Linux isolation.')
    if args.check:
        failed=False
        entry=local_entry()
        for size in SEEDS:
            try:
                f=match.start(dict(size=size,bots=[entry]))
                while not f['result']:f=match.advance()
                b=f['bots'][0]
                print(f"{source.name}   {size}x{size}   {f['result']}   turns={f['turn']}   token={b['token']}   remaining={b['distance']}")
            except Exception as e:
                print('Controller error:',e)
                failed=True
            finally:match.close()
        return int(failed)
    server=HTTPServer(('127.0.0.1',0),Handler)
    host='127.0.0.1:'+str(server.server_port)
    url='http://'+host+key
    print('Pratiyogita Team Practice  |  Open in one browser tab\n'+url+'\nCtrl+C to stop',flush=True)
    if '--no-browser' not in sys.argv:threading.Timer(.35,webbrowser.open,args=(url,)).start()
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:match.close();server.server_close()
