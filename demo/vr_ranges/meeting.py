"""Connect to the VR range demo through the user's existing SSH configuration."""
import argparse
from pathlib import Path
import re
import subprocess
import sys
import time
import urllib.request
import webbrowser

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--host',default='pair-server3')
    parser.add_argument('--job',type=int)
    parser.add_argument('--start',action='store_true')
    parser.add_argument('--gpu',type=int,choices=range(8),help='Physical index just checked on Monica')
    parser.add_argument('--minutes',type=int,default=60)
    parser.add_argument('--remote',default='/data/home/pb/vr-range-demo-20261214/run')
    args=parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9._-]+',args.host):parser.error('Use a configured SSH host alias')
    if not re.fullmatch(r'/[A-Za-z0-9_./-]+',args.remote):parser.error('Invalid remote path')
    ssh=['ssh','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=10']
    def remote(command):
        return subprocess.check_output(ssh+[args.host,command],text=True,stderr=subprocess.STDOUT).strip()
    jobs=remote('/opt/slurm/bin/squeue --me --noheader --format="%i %j %T"')
    existing=[line.split() for line in jobs.splitlines() if 'vr-range' in line]
    if args.start:
        if existing:
            args.job=int(existing[0][0]);print(f'Reusing existing job {args.job}')
        else:
            if args.gpu is None:parser.error('--start requires --gpu INDEX from current Monica occupancy')
            if not 5<=args.minutes<=180:parser.error('--minutes must be between 5 and 180')
            output=args.remote.rsplit('/run',1)[0]+'/job-%j.out'
            hours,minutes=divmod(args.minutes,60)
            reply=remote(f'cd {args.remote} && /opt/slurm/bin/sbatch --parsable --gres=gpu:{args.gpu} --time={hours:02d}:{minutes:02d}:00 --output={output} demo/vr_ranges/job.sh')
            matches=re.findall(r'^\d+(?:;[^\s]+)?$',reply,re.M)
            if not matches:raise RuntimeError('No job ID returned: '+reply)
            args.job=int(matches[-1].split(';')[0])
            print(f'Started job {args.job} on {args.host}, physical GPU {args.gpu}',flush=True)
    elif args.job is None and existing:
        args.job=int(existing[0][0])
    if not args.job:parser.error('No active demo job; use --start --gpu INDEX after checking Monica')
    state=remote(f'/opt/slurm/bin/squeue --me --jobs={args.job} --noheader --format="%i %j %T"')
    if str(args.job) not in state:raise RuntimeError('The requested job is not active for this user')
    tunnel=subprocess.Popen(ssh+['-N','-o','ExitOnForwardFailure=yes','-o','ServerAliveInterval=20','-L','127.0.0.1:18773:127.0.0.1:18773',args.host])
    try:
        for _ in range(40):
            if tunnel.poll() is not None:raise RuntimeError('SSH tunnel failed; check whether port 18773 is already in use')
            try:
                with urllib.request.urlopen('http://127.0.0.1:18773/api/data',timeout=2) as response:
                    if response.status==200:break
            except OSError:time.sleep(1)
        else:raise RuntimeError('Demo not ready; inspect the Slurm job log')
        print(f'Job {args.job}: http://127.0.0.1:18773/\nKeep this window open. Ctrl+C disconnects the browser tunnel only.',flush=True)
        webbrowser.open('http://127.0.0.1:18773/')
        tunnel.wait()
    except KeyboardInterrupt:pass
    finally:
        tunnel.terminate();tunnel.wait(timeout=5)

if __name__=='__main__':main()
