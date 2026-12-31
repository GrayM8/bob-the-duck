"""The most memory and the processor time of any program: python peak.py PROGRAM ARGUMENTS"""
import sys, time, psutil
from common import LOW
p = psutil.Popen(sys.argv[1:], creationflags=LOW); top = 0; cpu = 0
while p.poll() is None:
    try: i = p.memory_info(); top = max(top, getattr(i, "peak_wset", i.rss)); cpu = sum(p.cpu_times()[:2])
    except psutil.Error: break
    time.sleep(0.02)
print(f"peak {top / 2**20:.0f} MB, processor time {cpu:.2f} s")
