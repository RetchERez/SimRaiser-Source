"""Compose the standard observer with a controller-only starter-ring edit."""
from pathlib import Path
import os

runner=Path(__file__).with_name('online_campaign_runner.py')
source=runner.read_text()
# The copied ordinary observer sets empty input first; the appended controller
# callback supplies the sole user actions. It never sets game memory or CPU.
needle="shutil.copyfile(ROOT / 'tools/online_campaign_controller.lua', script)"
replacement="script.write_text((ROOT/'tools/online_campaign_controller.lua').read_text()+'\\n'+(ROOT/'tools/temple_ring_edits_controller.lua').read_text())"
assert needle in source
source=source.replace(needle,replacement)
exec(compile(source,str(runner),'exec'),{'__name__':'__main__','__file__':str(runner)})
