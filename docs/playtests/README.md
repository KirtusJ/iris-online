# CourtSession playtest archive

The paired duel tests cover full-suit protection, cover, trades and respawn. Four reactive rounds include every accepted shot and both players’ outcomes. [Duel measurements](duel-testing.md) · [Practice data](duels/practice.json)

The November 28 practice baseline follows eight rounds on the back line and in the galleries. Open `practice/Court practice.csv` in the fixtures archive for the 16 original seat records. Each take ID names a compressed movement trace. The reading guide explains the two opening shots, visibility flags and simulated mouse sensitivity.

The archive also holds the original four practice tools, the preset control and sweep inputs, per-take observations, and four render-ready timing trials. The November 29 contact measurements cover the gallery stairs, baffles and central plinth from both spawns. The practice baseline used Iris Online revision `f479262`. The packaged contact pass used `496a7e7`.

The historical QA scripts refer to the original Windows test layout. For a new playable session, follow the [current project instructions](../../README.md).

Download the [fixtures and measurements](CourtSession-fixtures-and-measurements.zip) and the [original playtest media](https://github.com/KirtusJ/iris-online/releases/download/playtest-archive-2026-11/CourtSession-playtest-media.zip). Each ZIP contains a SHA-256 manifest. The outer ZIP checksums are in [SHA256SUMS](SHA256SUMS).

The [Court Stride and Flight film and practice records](https://github.com/KirtusJ/iris-online/releases/download/playtest-archive-2026-11/CourtSession-handoff-and-practice.zip) show the two player views in stride and in flight. The companion ledger extends the original eight rounds to twelve, with the four additional traces alongside it.

The [two-client motion audit](CourtSession-motion-audit.json) records the coast and maneuver trials, with vertical-jump samples from the server, owner and observer in each lane.

The [equipment stride comparison](CourtSession-equipment-stride.json) measures how closely each camera's railgun follows its owner's legs on the gallery approach at two frame rates.

In the south portal trial, both players linked two turns while the other seat watched. The earlier build received both playersâ€™ second presses during descent and dropped both. With buffered input, the server carried all four second presses into takeoff across two rounds with the frame-rate limits exchanged. Each owner and observer saw both arcs. The largest owner path difference was 0.915 m after aligning the first takeoff in time, compared with 0.358 m on the remote observer. This is a local network trial with scripted controls. [Per-seat measurements](CourtSession-linked-jumps.json)

In a third, filmed run at matching client frame limits, both server-side links succeeded. The east owner's path briefly differed from the server by 1.015 m, crossing the test's 1 m limit. Keep this run as a failed prediction check alongside the two passing mixed-rate rounds. The client used the corrected running-takeoff rule in all three.
