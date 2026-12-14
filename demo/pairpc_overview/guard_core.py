"""One Linux process group per finite meeting session."""
import json, os, signal, subprocess, time, selectors
from pathlib import Path


def group_members(pgid):
    """Return live members of the owned group, ignoring exited zombies.

    start_new_session gives the application a fresh PGID. Never select by user
    or process name. Descendants that deliberately leave this group are outside
    this guarantee; scheduler cgroup containment is NOT established here.
    """
    live=[];zombies=[]
    for entry in os.scandir('/proc'):
        if not entry.name.isdigit():continue
        try:
            fields=(Path(entry.path)/'stat').read_text().rsplit(')',1)[1].split()
            if int(fields[2])!=pgid:continue
            (zombies if fields[0]=='Z' else live).append(int(entry.name))
        except (FileNotFoundError,ProcessLookupError):pass
    return {'live':sorted(live),'zombies':sorted(zombies)}


def cleanup_group(child, term_grace=5, kill_grace=2):
    """Leader wait is only for reaping; it never gates escalation to KILL."""
    pgid=child.pid;result={'pgid':pgid,'errors':[],'TERM_sent':False,'KILL_sent':False}
    for sig,key,grace in [(signal.SIGTERM,'TERM_sent',term_grace),(signal.SIGKILL,'KILL_sent',kill_grace)]:
        try:
            if group_members(pgid)['live']:
                os.killpg(pgid,sig);result[key]=True
        except ProcessLookupError:pass
        except Exception as exc:result['errors'].append(f'{key}: {exc}')
        deadline=time.monotonic()+grace
        while time.monotonic()<deadline:
            child.poll()  # reap leader if exited, but inspect the whole group
            if not group_members(pgid)['live']:break
            time.sleep(.025)
    try:child.wait(timeout=.2)
    except subprocess.TimeoutExpired:result['errors'].append('leader wait still pending')
    members=group_members(pgid);result.update(live_remaining=members['live'],zombie_remaining=members['zombies'])
    result['complete']=not result['live_remaining'] and not result['errors']
    return result


def run_owned(command, root, check_capacity=None, *, max_seconds=540,
              log_limit=8<<20, term_grace=5):
    """Supervise this session only, bound its log and clean up its process group."""
    root=Path(root);receipt_path=root/'guard_receipt.json'
    with receipt_path.open('xb') as reserve:reserve.write(b' '*65536)
    log=root/'logs/application.log';log.parent.mkdir(exist_ok=True)
    start=time.monotonic();reason=None;written=0;child=None;cleanup=None
    exceptions=[];drain_deadline_hit=False;sel=selectors.DefaultSelector()
    previous_term=signal.getsignal(signal.SIGTERM)
    def on_term(signum,frame):raise InterruptedError('supervisor received SIGTERM')
    signal.signal(signal.SIGTERM,on_term)
    with log.open('xb') as stream:
        def read_ready(timeout):
            nonlocal written,reason
            for key,_ in sel.select(timeout):
                try:chunk=os.read(key.fileobj.fileno(),16384)
                except BlockingIOError:continue
                if not chunk:sel.unregister(key.fileobj);continue
                keep=chunk[:max(0,log_limit-written)]
                stream.write(keep);written+=len(keep)
                if len(keep)!=len(chunk) and reason is None:reason='stdout_stderr_cap'
        try:
            child=subprocess.Popen(command,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                                   start_new_session=True,cwd=root/'source')
            (root/'owned_group.json').write_text(json.dumps({'pgid':child.pid,'session':child.pid}))
            os.set_blocking(child.stdout.fileno(),False)
            sel.register(child.stdout,selectors.EVENT_READ);last_scan=0
            while child.poll() is None:
                now=time.monotonic()
                if now-start>=max_seconds:reason='application_timeout';break
                read_ready(.05)
                if reason:break
                if check_capacity and now-last_scan>=1:
                    stop=check_capacity();last_scan=now
                    if stop:reason=stop;break
        except BaseException as exc:
            reason='supervisor_error';exceptions.append(type(exc).__name__+': '+str(exc))
        finally:
            if child is not None:
                # Always inspect PGID, including normal/nonzero leader exit.
                try:cleanup=cleanup_group(child,term_grace)
                except Exception as exc:
                    exceptions.append('cleanup: '+repr(exc))
                    # Final bounded best effort, scoped only to the fresh PGID.
                    try:os.killpg(child.pid,signal.SIGKILL)
                    except ProcessLookupError:pass
                    except Exception as err:exceptions.append('KILL fallback: '+repr(err))
                    cleanup={'pgid':child.pid,'complete':False,'errors':exceptions[:]}
                deadline=time.monotonic()+.5
                try:
                    while sel.get_map() and time.monotonic()<deadline:read_ready(.025)
                    drain_deadline_hit=bool(sel.get_map())
                except Exception as exc:exceptions.append('drain: '+repr(exc))
                if child.stdout is not None:child.stdout.close()
            sel.close()
        if cleanup and not cleanup['complete'] and reason is None:reason='cleanup_incomplete'
        receipt={'returncode':None if child is None else child.returncode,
                 'stop_reason':reason,'elapsed_seconds':time.monotonic()-start,
                 'retained_log_bytes':written,'cleanup':cleanup,'exceptions':exceptions,
                 'drain_deadline_hit':drain_deadline_hit,'drain_limit_seconds':.5,
                 'attempts':1,'job_id':os.environ.get('SLURM_JOB_ID'),
                 'physical_gpus':os.environ.get('SLURM_JOB_GPUS')}
        payload=(json.dumps(receipt,indent=2)+'\n').encode()
        if len(payload)>65536:raise RuntimeError('Receipt reservation exhausted')
        with receipt_path.open('r+b') as reserved:reserved.write(payload+b' '*(65536-len(payload)))
    signal.signal(signal.SIGTERM,previous_term)
    return receipt
