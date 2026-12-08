"""Independent slow polling; never block the main multi-board sampler."""
import threading
from .battery import get_battery_status
from .qbittorrent import poll, frame, fallback

class Extras:
    def __init__(self, config, stop):
        self.config = config
        self.stop = stop
        self.lock = threading.Lock()
        self.battery = ("N/A","Unknown","--",[])
        self.qbt = frame(fallback("qBittorrent pending"))
        self.threads = [
            threading.Thread(target=self._loop,args=(get_battery_status,self._battery,10),daemon=True),
            threading.Thread(target=self._loop,args=(lambda:poll(config),self._qbt,2),daemon=True),
        ]

    def _battery(self, value):
        with self.lock:
            self.battery = value

    def _qbt(self, value):
        with self.lock:
            self.qbt = frame(value)

    def _loop(self, collector, store, interval):
        while not self.stop.is_set():
            try:
                store(collector())
            except Exception:
                # Leave the last valid sample intact if a device disappears.
                pass
            if self.stop.wait(interval):
                return

    def start(self):
        for thread in self.threads:
            thread.start()

    def snapshot(self):
        with self.lock:
            return self.battery, self.qbt
