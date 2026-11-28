"""Small in-process SSE fan-out; no keys or payloads are emitted."""
import threading, collections, time, json
class EventBus:
    def __init__(self):
        self.counter=0;self.items=collections.deque(maxlen=300);self.cv=threading.Condition()
    def emit(self,event,data):
        with self.cv:
            self.counter+=1;self.items.append((self.counter,event,data));self.cv.notify_all()
    def stream(self,last=None,seconds=25):
        if last is None:
            with self.cv:last=self.counter
        yield b"event: log\ndata: {\"level\":\"info\",\"msg\":\"connected\"}\n\n"
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            with self.cv:
                available=[x for x in self.items if x[0]>last]
                if not available:
                    self.cv.wait(timeout=5);available=[x for x in self.items if x[0]>last]
            if not available:yield b": heartbeat\n\n"
            for i,event,data in available:
                last=i;yield f"id: {i}\nevent: {event}\ndata: {json.dumps(data,ensure_ascii=False)}\n\n".encode("utf-8")
BUS=EventBus()
