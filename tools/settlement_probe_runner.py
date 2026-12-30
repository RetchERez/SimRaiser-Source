"""Ordinary isolated probe with the settlement test's controller callback."""
import os
from pathlib import Path

script=Path(__file__).with_name('run_probe.py')
source=script.read_text().replace("env['SIM_AI_SCRIPT']=(ROOT/'tools/ai_scenarios.lua').as_posix()", "env['SIM_AI_SCRIPT']=os.environ.get('SIM_HEALTH_SCRIPT',(ROOT/'tools/settlement_cases.lua').as_posix())")
source=source.replace("shutil.copy2(script,out/'probe.lua')", "(out/'probe.lua').write_text(script.read_text().replace('emu.setInput(state,0)', 'if settlementInput then state=settlementInput(state) end; emu.setInput(state,0)'))")
exec(compile(source,str(script),'exec'),{'__name__':'__main__','__file__':str(script)})
