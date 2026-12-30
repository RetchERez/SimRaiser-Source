"""run_probe.py CLI with adaptive controller-only native Progress Log navigation.

Optional SIM_HEALTH_SCRIPT retains a read-only observer/diagnostic Lua script.
The Save controller owns input; --inputs is accepted for CLI compatibility.
"""
from pathlib import Path
import os
script=Path(__file__).with_name('run_probe.py')
source=script.read_text()
source=source.replace("env['SIM_AI_SCENARIOS']='1' if args.ai_scenarios else '0'", "env['SIM_AI_SCENARIOS']='1'")
source=source.replace("env['SIM_AI_SCRIPT']=(ROOT/'tools/ai_scenarios.lua').as_posix()", "env['SIM_AI_SCRIPT']=(ROOT/'tools/native_save_controller.lua').as_posix()")
source=source.replace("shutil.copy2(script,out/'probe.lua')", "(out/'probe.lua').write_text(script.read_text().replace('emu.setInput(state,0)', 'if nativeSaveInput then state=nativeSaveInput(state) end; emu.setInput(state,0)'))")
exec(compile(source,str(script),'exec'),{'__name__':'__main__','__file__':str(script)})
