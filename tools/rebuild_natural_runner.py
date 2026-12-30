"""Actual controller town progression with configurable read-only planning bot."""
from pathlib import Path
import os

p=Path(__file__).with_name('run_probe.py')
s=p.read_text()
s=s.replace("env['SIM_AI_SCRIPT']=(ROOT/'tools/ai_scenarios.lua').as_posix()",
            "env['SIM_AI_SCRIPT']=os.environ.get('SIM_CAMPAIGN_CONTROLLER',(ROOT/'tools/ctest_natural_controller.lua').as_posix())")
s=s.replace("shutil.copy2(script,out/'probe.lua')",
            "(out/'probe.lua').write_text(script.read_text().replace('emu.setInput(state,0)', 'if campaignInput then state=campaignInput(state) end; emu.setInput(state,0)'))")
s=s.replace("'method':'Mesen headless controller-driven diagnostic; not a human manual playthrough'",
            "'method':'Automated real controller town progression; read-only planning/observation; no new RAM/CPU setup or cheats. See initial seed provenance for prior assistance.'")
exec(compile(s,str(p),'exec'),{'__name__':'__main__','__file__':str(p)})
