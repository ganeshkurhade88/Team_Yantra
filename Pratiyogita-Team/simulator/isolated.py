"""Linux restricted controller worker. Set limits before receiving any source."""
import sys, os, resource, ctypes, json, errno
import collections, collections.abc, math, random, heapq, functools, itertools, bisect
import statistics, typing, dataclasses, enum, copy, queue, time, re, operator
import fractions, decimal, array, string, pprint, traceback, types, hashlib
import io, contextlib, numbers, abc, inspect, textwrap
import encodings.utf_8
wire = sys.stdout
sys.stdout = sys.stderr
def send(obj):
    wire.write(json.dumps(obj,allow_nan=False)+'\n')
    wire.flush()
def restrict():
    lib=ctypes.CDLL('libseccomp.so.2')
    for key,value in [(resource.RLIMIT_CORE,0),(resource.RLIMIT_AS,160*1024**2),
                      (resource.RLIMIT_CPU,65),(resource.RLIMIT_FSIZE,0),(resource.RLIMIT_NOFILE,3)]:
        resource.setrlimit(key,(value,value))
    ptr=ctypes.c_void_p
    lib.seccomp_init.restype=ptr
    ctx=ptr(lib.seccomp_init(0x50000 | errno.EPERM))
    if not ctx: raise RuntimeError()
    for name in 'read write close fstat lseek brk mmap munmap mremap mprotect madvise futex clock_gettime gettimeofday getrandom getpid gettid rt_sigaction rt_sigreturn rt_sigprocmask sigaltstack exit exit_group sched_yield'.split():
        nr=lib.seccomp_syscall_resolve_name(name.encode())
        if nr>=0 and lib.seccomp_rule_add(ctx,0x7fff0000,nr,0):raise RuntimeError()
    if lib.seccomp_load(ctx):raise RuntimeError()
try:
    restrict()
except Exception:
    send({'error':'Linux isolation could not start. Check libseccomp2.'})
    sys.exit(1)
send('ready')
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
