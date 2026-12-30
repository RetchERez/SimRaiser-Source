**Build the town. Let the Angel defend it.**

## Download and play

### [Download SimRaiser v1.2: patch + README](https://github.com/RetchERez/SimRaiser-Patch/releases/download/v1.2/simraiser_v1_2_release.zip)

This is the only download needed to play. Apply the IPS to a clean, unheadered **ActRaiser (USA)** ROM, **CRC32 EAC3358D**. The ZIP includes installation instructions and controls. No game ROM or gameplay Lua is included.

**Updating?** Existing v1.0/v1.1 battery saves are compatible. Back up your save, use Progress Log/Continue, and copy or rename the battery save to match the new ROM filename. Apply the patch to a clean ROM each time.

## What's new

- **Completed towns keep growing.** After all four monster lairs are sealed, suitable homes can keep filling without more monster kills. Roads, story conditions and population capacity still matter.
- **BUILDINGS n/128** shows used building slots in the compact Build display. Homes, production buildings and bridges count; roads, trees and rocks do not.
- **All six population caps checked in Mesen**, including villager arrivals, the original growth sound and native Save/Continue.

![Place a road and an empty home, then watch a villager arrive](https://raw.githubusercontent.com/RetchERez/SimRaiser-Patch/v1.2/media/simraiser_v1_2_building_10s.gif)

*Ten seconds at native 256x224. SELECT opens Build Mode; L/R chooses a tool and A places it.*

## Optional downloads and information

- [Screenshots and GIF](https://github.com/RetchERez/SimRaiser-Patch/releases/download/v1.2/simraiser_v1_2_media.zip): optional native-resolution media.
- [Romhacking.net BBCode](https://github.com/RetchERez/SimRaiser-Patch/blob/main/forum_posts/romhacking_net_bbcode.txt) | [RetroGameTalk BBCode](https://github.com/RetchERez/SimRaiser-Patch/blob/main/forum_posts/retrogametalk_bbcode.txt)
- [Browse screenshots](https://github.com/RetchERez/SimRaiser-Patch/tree/v1.2/media/screenshots) | [All six maximum-population towns](https://github.com/RetchERez/SimRaiser-Patch/tree/v1.2/media/max_population)
- [Testing details](https://github.com/RetchERez/SimRaiser-Patch/blob/v1.2/TESTING.txt) | [Fix details](https://github.com/RetchERez/SimRaiser-Patch/blob/v1.2/BUG_REPORT.txt) | [Download checksums](https://github.com/RetchERez/SimRaiser-Patch/blob/main/SHA256SUMS.txt)

Use the BBCode links above for the updated forum posts. The standalone GIF remains available for existing forum embeds. GitHub's automatic "Source code" downloads are snapshots of the public patch repository; use the patch ZIP to play.

<details>
<summary>Population results and test scope</summary>

| Town | Verified population |
|---|---:|
| Fillmore | 922 |
| Bloodpool | 890 |
| Kasandora | 906 |
| Aitos | 754 |
| Marahna | 538 |
| Northwall | 650 |

Each prepared late-game town admitted twelve real families, played twelve native growth sounds and stayed at its cap through three further hourglasses. All six retained their population and layout after native Save, cold Continue and town reentry. These are prepared late-game tests, not six fresh campaigns from population two.

56 release checks cover growth, building counts, progression rules, controls, saves, action entry and timing. The portable rebuild matches the release ROM exactly. Full setup and limitations are in the testing details above.

</details>

**By Retch**
