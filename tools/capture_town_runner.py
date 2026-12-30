"""Ordinary cold/native town controller with a read-only fresh screenshot hook."""
from pathlib import Path
runner=Path(__file__).with_name('online_campaign_runner.py')
source=runner.read_text()
needle="shutil.copyfile(ROOT / 'tools/online_campaign_controller.lua', script)"
replacement="script.write_text((ROOT/'tools/online_campaign_controller.lua').read_text()+'\\n'+(ROOT/'tools/capture_town_screen.lua').read_text())"
assert needle in source
source=source.replace(needle,replacement)
exec(compile(source,str(runner),'exec'),{'__name__':'__main__','__file__':str(runner)})
