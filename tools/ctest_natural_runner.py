"""Read-only town observer and controller-only planner; no gameplay fixtures."""
from pathlib import Path
import os
p=Path(__file__).with_name('run_probe.py')
s=p.read_text()
s=s.replace("env['SIM_AI_SCRIPT']=(ROOT/'tools/ai_scenarios.lua').as_posix()", "env['SIM_AI_SCRIPT']=(ROOT/'tools/ctest_natural_controller.lua').as_posix()")
s=s.replace("shutil.copy2(script,out/'probe.lua')", "(out/'probe.lua').write_text(script.read_text().replace('emu.setInput(state,0)', 'if campaignInput then state=campaignInput(state) end; emu.setInput(state,0)'))")
s=s.replace("'method':'Mesen headless controller-driven diagnostic; not a human manual playthrough'", "'method':'Controller-only automated town progression from shipped Fillmore starter; read-only observation, no game memory/CPU fixtures or cheats'")
exec(compile(s,str(p),'exec'),{'__name__':'__main__','__file__':str(p)})
