"""Keep the seven meeting environments resident, with one owner thread per family."""
from concurrent.futures import ThreadPoolExecutor
import threading
import time

STAGES = ("cabinet","open","extract","long","OpenLaptop","TypeKeys","ClickMouse")


def family(stage):
    return "cabinet" if stage=="cabinet" else "package" if stage in STAGES[1:4] else "office"


class ScenePool:
    def __init__(self, cabinet, peer):
        self.cabinet, self.peer = cabinet, peer
        self.workers = {k: ThreadPoolExecutor(max_workers=1) for k in ("cabinet","package","office")}
        self.owners = {}
        self.snapshots = {}
        self.sequence = {}
        self.failures = {}
        self.lock = threading.Lock()
        self.stop = threading.Event()
        self.finished = threading.Event()
        self.warm_seconds = None
        self.active = "cabinet"
        self.loader = threading.Thread(target=self.warm, daemon=True)

    def warm(self):
        start = time.monotonic()
        for stage in STAGES:
            if self.stop.is_set():
                return
            try:
                self.frame(stage,"scene",{})
            except Exception as error:
                with self.lock:
                    self.failures[stage] = str(error)
        self.warm_seconds = round(time.monotonic()-start,3)
        self.finished.set()

    def status(self):
        with self.lock:
            return dict(ready=list(self.snapshots), failed=self.failures.copy(), warm_seconds=self.warm_seconds)

    def snapshot(self,stage):
        with self.lock:
            return self.snapshots.get(stage)

    def frame(self,stage,action,args):
        if stage not in STAGES:
            raise ValueError("未知场景")
        if action=="case" and family(stage)!="package":
            raise ValueError("此场景没有包装样点")
        def render():
            key=family(stage)
            if action=="scene":
                cached=self.snapshot(stage)
                if cached is not None:
                    return cached
            seq=args.get("seq")
            if seq is not None:
                if seq<=self.sequence.get(stage,-1):
                    return None
                self.sequence[stage]=seq
            if key not in self.owners:
                self.owners[key]=self.cabinet() if key=="cabinet" else self.peer(stage)
            reply=self.owners[key].apply("frame" if action=="scene" else action,{**args,"target":stage})
            reply["state"]["scene"]=stage
            if not args.get("preview"):
                with self.lock:
                    self.snapshots[stage]=reply
            return reply
        return self.workers[family(stage)].submit(render).result()

    def close(self):
        self.stop.set()
        self.loader.join()
        for key,worker in self.workers.items():
            if key in self.owners:
                worker.submit(self.owners[key].close).result()
            worker.shutdown(wait=True)
