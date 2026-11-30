# Taking cover at the south baffle

Can a practice opponent give up a shot, get behind the south baffle and come back into the fight? The ordinary bay controller widens its movement after a hit. The optional cover controller uses that same HUD cue to try a different route.

The controller uses ordinary movement, its half-metre bay readout and a known landmark. It rounds the west end of the baffle and tries to reach the far face. It holds fire on the way out, waits there for about a second, and returns around the end. New hits during the same trip do not restart it. Death ends the attempt. When it returns, it picks a new bearing across the bay and resumes firing. The other player remains free to follow or change angles.

## How the runs were measured

Each seed ran three times on a local 128 Hz server with two Vulkan clients. Both played the usual 45-second round. In one run both used the ordinary bay controller. In the other two, first one seat and then the other could take cover. Both players kept the same health, railgun, full-suit pickup and ammunition rules. A retreat changes which shots occur and how the other player responds, so the return round can develop differently.

Once every 16 ticks, the server traced a line from the other living player's eye to a point 1.05 metres above the observed player's feet. The query used the railgun's first-contact code and wrote only to the authority log. Both clients chose their actions independently of the observations. The shelter area covered x from 3.25 to 4.5 and y from −5.75 to −4.75 metres. Counts include both endpoints and the interval from the first accepted shot to the last. A blocked sample establishes torso cover along that particular line. The head, feet and view from another angle may still be exposed. [O3DE scene queries](https://docs.o3de.org/docs/user-guide/interactivity/physics/nvidia-physx/scene-queries/)

Guerrilla's account of tactical position selection in *Killzone* distinguishes a position's cover from the line of fire it offers. CourtSession measures these separately. The server records whether the baffle intercepted the incoming sightline, while the shot log records what the players achieved during the whole round. [Guerrilla's presentation](https://www.guerrilla-games.com/media/News/Files/gdce05_killzone_ai.pdf)

## Six completed rounds

| Seed | Seat seeking cover | Trips started | Reached shelter | Returned to fight | Baffle contacts / shelter samples | Shots fired by that seat |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 71309 | West | 4 | 3 | 3 | 30 / 30 | 38 |
| 71309 | East | 2 | 2 | 2 | 20 / 20 | 45 |
| 17317 | West | 4 | 4 | 3 | 43 / 43 | 37 |
| 17317 | East | 2 | 2 | 2 | 21 / 21 | 45 |

Neither player entered the shelter area in the two baseline rounds. In the four cover runs, the baffle intercepted every recorded eye-to-torso line inside that area. West died on the approach once. In another round, time expired on its way back. No completed round recorded a navigation timeout.

The four seats using cover fired 165 shots. The same seats across the two baseline rounds fired 207. They recorded 29 player hits and one death with cover, compared with 18 hits and three deaths in the baseline. Two seeds and fixed lane bearings give little evidence about survival against someone who pursues the retreat. Keep the behavior available for practice. The shot cost and the route around the baffle are both visible to a human opponent.

One additional run was interrupted by Windows sleep and repeated with the same seed and seat assignment. The comparison includes only rounds in which both clients reached the end marker. The two-view film is a separate repeat. [Round records, decisions, shot totals and log hashes](baffle-practice.json)
