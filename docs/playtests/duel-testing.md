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

The present movement preview covers trajectories, rack ownership and railgun impacts. Health depletion, armor absorption, eliminations and free-play duel outcomes still need live verification.
