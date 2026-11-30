# First duel playtest

A duel should let two players choose when to move, take equipment, engage or disengage. The first question is whether a player can trade speed for a useful angle and survive the return shot. A repeatable input tape remains useful for checking the underlying mechanics. Keep its results in a separate series from matches played freely.

## Combat state

In CourtSession, the server owns the shot, first obstruction, target, health, equipped suit and result. The shooter and target each need feedback that distinguishes a miss, contact with cover, contact absorbed by armor, and health loss. Both screens should agree on an elimination and on the first state of the next life. Assign each life an identifier so a delayed event from the previous life cannot affect its replacement.

Use one neutral placeholder suit. Equipping it is a single pickup. Regions can report where it was hit. Track suit coverage and protection separately so spending protection does not implicitly remove the suit. In Weir the same contact can count against a hitless attempt even when armor prevents all health loss. Keep qualifying contacts, actual health loss and deaths as independent observations. [Iris Game Philosophy, pp. 16 and 24](../design/Iris%20-%20Game%20Philosophy.pdf)

Before each series, record starting health, protection, absorption rule, railgun damage, fire recovery, and the round or respawn rule. Keep infinite ammunition for the prototype and retain the rack pickup. Record the treatment of a shot at the edge of cover and the outcome of simultaneous lethal shots. The tuning profile belongs with the run so later changes remain comparable.

## From fixtures to free play

1. Use both clients to check an unarmored hit, a fully absorbed hit, a hit spilling into health, a miss and intervening cover. Check the authority and both views. Repeat across an elimination and reconnect. Exercise the corresponding contact and reset cases in Weir.
2. Play a short paired set from opposite seats, then swap sides. Both players choose their own paths, timing and shots once the round starts. Keep opposing controls independent. An agent can act from its own visible and audible information. Hidden transforms, future inputs and the other player’s private state belong only in post-round analysis.
3. Keep the whole round, including misses and early eliminations. Per shot, log tick, shooter and target life, hit region when available, protection spent, actual health lost and whether the shot ended the life. Per round, record duration, equipment collected, damage dealt and received, survival, and opponent type. Mark scripted fixtures, reactive agent duels and human games distinctly.
4. For movement practice, record approach speed, speed at the shot, first-shot accuracy after landing, and the landing sector. Store input method, sensitivity, and physical DPI when known. Compare equivalent opponents, equipment and starting conditions. Preserve a short replay when the two views disagree.

## CourtSession measurements

The optional manual seat was checked in two local 45-second sessions. With east left idle, west fired 54 accepted shots. With west left idle, east fired 55. The manual seat fired zero shots through two deaths and two respawns in each round. Both logs identified the manual side. These checks exercise input ownership. A match with someone actively playing belongs in its own record.

The Windows duel build uses server-tick contact with the current PhysX scene. In the paired contact test, a bare hit reduced health from 100 to 75. The east player fitted the full suit while staying on the floor. The next hit spent 25 protection. The following hit spent the remaining 15 and took 10 health. The suit stayed fitted through depletion. After elimination the player returned to the assigned spawn at 100 HP, with both pickups available again. A final shot through the line between the two players stopped on the south baffle. Each client reproduced all nine reported endpoints at the logged millimetre precision.

In the trade fixture both players submitted their own fourth shot. The fixture held the two remaining trigger edges until both were available and delivered them on one physics tick. Both players were eliminated on tick 1313. Both clients observed zero health, followed by 100 health and their railgun back on its rack on the next life. [Contact and trade records](duels/physics.json) · [Windows build](https://github.com/KirtusJ/iris-online/actions/runs/46407933809)

The first reactive opponents drifted away from the bay and hit court geometry on all 110 shots. Giving each a visible half-metre readout of its own bay position let it recover its route after a missed landing. The next run recorded 17 player hits on 100 shots. Both runs were loopback sessions with fixed nominal lane bearings. The change affects which engagements occur. Human aim and equipment balance require separate playtests. [Round summaries and shot records](duels/practice.json)

The two rounds on the authored build recorded 19 player hits on 97 shots and 14 on 104. The players scored five eliminations across the two rounds. Their 20 airborne shots produced zero hits. These rounds used the bay-position readout and independent input streams. Eight follow-up rounds compared immediate fire with the first shot after landing. [Shot timing results](duels/landing-timing.md)

In a fresh 45-second round, east picked up the suit after taking damage. The next cuirass contact spent 25 protection and left east at 75 HP. A helmet contact spent the last 15 protection and reduced health to 65. West used the railgun without taking a suit. Each player earned one elimination and respawned once. West hit 9 of 53 shots, including one in flight. East hit 4 of 52. The ordinary practice controllers chose when to seek equipment and fire on their lane bearings. This run checks that armor matters in open play. One round gives little evidence about its balance. [All shots, pickups and respawns](duels/armor-practice.json)
