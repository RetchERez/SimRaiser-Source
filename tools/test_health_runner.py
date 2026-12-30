"""Use the ordinary isolated probe runner with an explicit diagnostic Lua script."""
from pathlib import Path
import os
script=Path(__file__).with_name('run_probe.py')
source=script.read_text().replace("env['SIM_AI_SCRIPT']=(ROOT/'tools/ai_scenarios.lua').as_posix()", "env['SIM_AI_SCRIPT']=os.environ.get('SIM_HEALTH_SCRIPT',(ROOT/'tools/health_scenarios.lua').as_posix())")
exec(compile(source,str(script),'exec'),{'__name__':'__main__','__file__':str(script)})

