import sys, json, types
wire = sys.stdout
sys.stdout = sys.stderr
def send(obj):
    wire.write(json.dumps(obj,allow_nan=False)+'\n')
    wire.flush()
try:
    module=types.ModuleType('entry')
    sys.modules['entry']=module
    exec(compile(json.loads(sys.stdin.readline()),'entry.py','exec'),module.__dict__)
    if not callable(module.decide):raise TypeError('decide must be a function')
    send(module.SENSORS)
    for line in sys.stdin:
        send(module.decide(json.loads(line)))
except Exception as e:
    send({'error':(type(e).__name__+' '+str(e))[:250]})
