# Railgun timing in the south bay

Two earlier practice rounds produced 20 airborne rail shots and zero player hits. That raised a practical question. If a shot is due during a jump, does waiting for the landing help the player score more hits over a round?

## Conditions

Four seeds were chosen in advance. Each seed ran twice on a dedicated 128 Hz server with two local Vulkan clients. West and east exchanged timing rules for the return round. Each controller played for 45 seconds on its own clock, including time spent taking equipment, down, or returning to play. The eight rounds were run sequentially. Blocking by seed and exchanging seats lets us compare a given seat under both rules. The opponent’s timing rule also changes in the return round, so each comparison includes both players’ responses. [NIST handbook on blocking](https://www.itl.nist.gov/div898/handbook/pri/section3/pri332.htm)

Both controllers chose their own bay positions, jumps and camera bearings. Each used a private stream for firing intervals so a delay could not consume the movement controller’s next random draw. Each could read its own HUD, including ground contact. Neither received the opposing player’s position or a pixel target. Health, equipment and render timing could still send same-seed rounds down different paths.

- **Immediate.** Press fire when the next shot is due.
- **Landing.** If the controller is airborne, or has issued a jump in the past 120 ms, keep one shot pending. Fire on the first eligible grounded sample using the current camera bearing. Drop the pending shot on death or at the end of the round. Both rules start the next firing interval when the trigger is pressed.

The CourtSession rail traces the submitted camera bearing. Its direction calculation has no airborne accuracy penalty. Waiting can still change the height, angle, target exposure and time available for the next shot. A similar distinction between player movement and weapon spread is visible in id Software’s rail implementation, which traces along the forward direction. [CourtSession firing code](../../../Scripts/participant.lua) · [Quake III Arena rail](https://github.com/id-Software/Quake-III-Arena/blob/master/code/game/g_weapon.c#L415-L448)

## Reading the measurements

The owner logged when a shot became due and when it pressed or cancelled the trigger. The server logged each accepted trigger sequence, contact outcome, and physics ticks since touchdown. The records join on player, life and input sequence. A delayed shot counts as a miss if it struck the court. An opportunity that never produced an accepted shot stays in the denominator when reporting hits per eligible opportunity.

The first grounded shot within 16 server ticks means the first accepted grounded shot after touchdown, fired within 125 ms. This window describes the observations. The landing controller released on ground contact. Physical mouse DPI does not apply to these input-bus controllers. Their camera sensitivity was 0.0025 radians per input unit.

## Results

| Eight rounds, 45 seconds per seat | Immediate | Hold until landing |
| --- | ---: | ---: |
| All opportunities | 402 | 380 |
| Accepted shots | 401 | 375 |
| Player hits | 78 | 62 |
| Health damage dealt | 1,610 | 1,235 |
| Eliminations | 14 | 11 |
| Opportunities due in flight or on jump input | 38 | 27 |
| Player hits from those opportunities | 2 | 5 |
| Accepted triggers from those opportunities | 38 | 24 |
| First grounded shots within 125 ms, from those opportunities | 2 | 23 |

Waiting moved 23 of the 24 accepted eligible shots into the first 125 ms after server touchdown. One east-seat trigger in round eight was held for 704.2 ms and released on a locally grounded sample, but the server resolved it airborne. Two pending opportunities ended before a press and one delayed press produced no accepted shot. The median delay among the 25 delayed presses was 428 ms.

Across complete rounds, immediate fire produced 16 more hits. It led in five of the eight same-seat, same-seed comparisons. Landing fire scored more often on the small subset of eligible opportunities (5/27 versus 2/38), while generating fewer opportunities over the full rounds. The two seats shared each encounter and their decisions affected each other's survival. Four seed pairs justify keeping both options for practice. Human match balance requires a separate series.

Use immediate fire as the baseline for this bay drill. The landing rule remains an optional comparison for learning how much the sightline changes before touchdown. The playable railgun accepts ordinary midair input.

[Per-round measurements and log hashes](landing-timing.json) · [Every trigger opportunity](landing-opportunities.jsonl)
