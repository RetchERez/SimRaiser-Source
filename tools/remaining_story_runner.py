"""Native dialogue/controller story tests, with explicitly optional prerequisite fixtures."""
import argparse
import json
import os
from pathlib import Path
import sys

p = argparse.ArgumentParser(add_help=False)
p.add_argument('--scenario', required=True, choices=('teddy', 'crops', 'crop_discovery', 'crop_use', 'music', 'plague', 'herb_chain', 'pyramid', 'tablet_take', 'tablet_use', 'tablet_finish'))
p.add_argument('--seed-prerequisites', action='store_true')
p.add_argument('--continue-story', action='store_true')
known, remaining = p.parse_known_args()
seeded = known.scenario in ('teddy', 'crops', 'crop_discovery', 'crop_use', 'music', 'plague', 'herb_chain', 'pyramid') and not known.continue_story
if seeded and not known.seed_prerequisites:
    p.error('This early milestone requires --seed-prerequisites; results must remain separate from earned campaign evidence')
os.environ['REMAINING_STORY_CASE'] = known.scenario
os.environ['REMAINING_STORY_SEED'] = '1' if seeded else '0'
os.environ['REMAINING_STORY_CONTINUE'] = '1' if known.continue_story else '0'
sys.argv = [sys.argv[0], *remaining]
runner = Path(__file__).with_name('online_campaign_runner.py')
source = runner.read_text().replace("'tools/online_campaign_controller.lua'", "'tools/remaining_story_controller.lua'")
source = source.replace("'fixtures': [], 'cheats': [],", "'fixtures': ['Explicit early-story prerequisite fixture: ' + os.environ['REMAINING_STORY_CASE']] if os.environ['REMAINING_STORY_SEED'] == '1' else [], 'cheats': [], 'story_scenario': os.environ['REMAINING_STORY_CASE'], 'story_continue': os.environ['REMAINING_STORY_CONTINUE'] == '1',")
source = source.replace("Headless Mesen; original battery SRAM copied unchanged; read-only observers and real controller input. No CPU, resource, terrain, actor, eligibility or campaign flag edits.", "Headless Mesen native dialogue, menu, targeting and save transactions. Explicit one-time early prerequisites when declared; no CPU teleport or modal bypass; then controller input only. Not a full unassisted campaign.")
exec(compile(source, str(runner), 'exec'), {'__name__': '__main__', '__file__': str(runner)})
