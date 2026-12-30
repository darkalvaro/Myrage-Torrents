import os
os.environ["QT_QPA_PLATFORM"]="offscreen"
from myrage import *
from motor import defaults,health
from updates import version
from PySide6.QtTest import QTest
from unittest.mock import MagicMock
from types import SimpleNamespace
app=QApplication([])
for i in range(9): theme(i)
assert version("v6.10")>version("6.2.0")>version("v6.1.0")
for fifo in (True,False):
 m=Motor(defaults|dict(limit=1,fifo=fifo),[])
 m.save=MagicMock()
 m.s=MagicMock()
 for i in range(3):
  m.add("magnet:?xt=urn:btih:"+str(i+1)*40)
  j=m.jobs[m.seq]
  j.loading=True
 ids=list(m.jobs)[::1 if fifo else -1]
 first=m.jobs[ids[0]]
 m.c["skip_enabled"]=False
 first.read_since=-100
 m.update()
 assert list(m.jobs)[::1 if fifo else -1]==ids
 m.c["skip_enabled"]=True
 m.update()
 m.update()
 assert list(m.jobs)[::1 if fifo else -1]==ids
 assert list(m.deferred)==ids[:1]
 assert [m.jobs[i].attempts for i in ids]==[1,0,0]
 snapshots=[]
 m.snapshot.connect(snapshots.append)
 m.update()
 assert [row["id"] for row in snapshots[-1][0]]==ids
 assert [row["id"] for row in snapshots[-1][0] if row["active"]]==ids[1:2]
 m.command("move",(ids[0],ids[1],True))
 assert list(m.jobs)[::1 if fifo else -1]==[ids[1],ids[0],ids[2]]
 assert not m.deferred
 assert first.attempts==1
 for rate in (0,1000,100000):
  first.samples.clear()
  for t in range(91):
   status,_=health(first,SimpleNamespace(total_payload_download=t*rate,num_peers=0,download_payload_rate=rate),t)
  assert status=={0:"Sem pares",1000:"Muito lento",100000:"Baixando"}[rate]
 prefs=defaults|dict(idle_seconds=4,slow_seconds=7,slow_kib=10)
 for rate, seconds, expected in [
     (0,3,"Buscando pares"),(0,4,"Sem pares"),
     (9000,6,"Baixando"),(9000,7,"Muito lento"),(10240,7,"Baixando")
 ]:
  first.samples.clear()
  for t in range(seconds+1):
   status,_=health(first,SimpleNamespace(total_payload_download=t*rate,num_peers=0,download_payload_rate=rate),t,prefs)
  assert status==expected, status
v=QueueView()
model=Table()
proxy=Filter()
proxy.setSourceModel(model)
v.setModel(proxy)
v.setSelectionBehavior(QAbstractItemView.SelectRows)
model.sync([dict(id=i,name=str(i),status="Concluído",progress=1,total=0,down=0,up=0,seeds=0,peers=0,eta=0,done=True,active=False,paused=False,valid=True,hint="",videos=[],error="") for i in range(3)])
v.show()
app.processEvents()
moves=[]
v.moved.connect(moves.append)
for a,b in [(0,2),(2,0)]:
 pt=lambda x:v.visualRect(proxy.index(x,0)).center()
 QTest.mousePress(v.viewport(),Qt.LeftButton,Qt.NoModifier,pt(a))
 QTest.mouseMove(v.viewport(),pt(b))
 QTest.mouseRelease(v.viewport(),Qt.LeftButton,Qt.NoModifier,pt(b))
assert moves==[(0,2,True),(2,0,False)],moves
print("OK")

