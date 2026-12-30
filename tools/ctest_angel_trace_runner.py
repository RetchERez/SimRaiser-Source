"""Controller-only campaign replay with read-only Angel tracing."""
from pathlib import Path
p=Path(__file__).with_name('ctest_natural_runner.py')
s=p.read_text().replace("tools/ctest_natural_controller.lua", "tools/ctest_angel_trace.lua")
exec(compile(s,str(p),'exec'),{'__name__':'__main__','__file__':str(p)})
