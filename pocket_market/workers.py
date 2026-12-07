"""Bounded daemon pools: no main-thread networking and no exit-time socket wait."""
from collections import deque
from concurrent.futures import Future
from threading import Condition,Thread

class WorkerPool:
    def __init__(self,count,name):
        self.condition=Condition();self.tasks=deque();self.stopped=False;self.limit=max(8,count*2);self.threads=[]
        for i in range(count):
            thread=Thread(target=self._run,name=f'{name}-{i}',daemon=True);thread.start();self.threads.append(thread)
    def submit(self,fn,*args):
        with self.condition:
            if self.stopped:return None
            self.tasks=deque(task for task in self.tasks if not task[0].cancelled())
            if len(self.tasks)>=self.limit:return None
            future=Future();self.tasks.append((future,fn,args));self.condition.notify();return future
    def _run(self):
        while True:
            with self.condition:
                self.condition.wait_for(lambda:self.stopped or bool(self.tasks))
                if self.stopped:return
                future,fn,args=self.tasks.popleft()
                if not future.set_running_or_notify_cancel():continue
            try:future.set_result(fn(*args))
            except BaseException as error:future.set_exception(error)
    def close(self):
        with self.condition:
            if self.stopped:return
            self.stopped=True
            for future,_,_ in self.tasks:future.cancel()
            self.tasks.clear();self.condition.notify_all()
