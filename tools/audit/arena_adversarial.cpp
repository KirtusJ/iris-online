// Adversarial probes of Iris Online PR #2 tools/arena_round_reset.cpp
// (blob cf61278049e7de38b1d88f88d9df44e626a8d38a), compiled against the PR's
// exact source with its main() renamed. Each probe prints OBSERVED behaviour;
// "NOTE" marks behaviour that is legal for the specimen but matters for
// integration or for an open rule. Nothing here changes the specimen.
//
// The specimen is not on master. To run, place PR #2's file beside this one:
//   git show 1c96be84d5c167b8801b4a0848f3e3cf41c77595:tools/arena_round_reset.cpp \
//     > tools/audit/arena_round_reset.cpp
//   g++ -std=c++17 -Wall -Wextra -Wpedantic -O1 -g -fsanitize=address,undefined \
//     tools/audit/arena_adversarial.cpp -o arena_adversarial && ./arena_adversarial
#define main specimen_main
#include "arena_round_reset.cpp"
#undef main
#include <cstdio>

using namespace iris::arena;
static int notes = 0, fails = 0;
static void observe(bool ok, const char* what, const char* note = nullptr) {
    std::printf("%-4s %s\n", ok ? "ok" : "FAIL", what);
    if (note) { std::printf("       NOTE: %s\n", note); ++notes; }
    if (!ok) ++fails;
}
static Arena live(unsigned n) { Arena a(n, 2); a.start(1); return a; }

int main() {
    std::puts("-- clock and lifecycle");
    { Arena a = live(1);
      bool gap = a.step(1) && a.step(1000);
      observe(gap, "a non-contiguous tick (1 -> 1000) is accepted",
              "ticks need only increase. CourtClock's steps are contiguous; the specimen would not "
              "detect a skipped authoritative step."); }
    { Arena a(1, 2);
      observe(!a.step(0), "tick 0 is rejected (lastTick starts at 0)"); }
    { Arena a = live(1);
      a.step(1, {{1,1}});
      bool ended = a.phase() == Phase::RoundEnded;
      bool same = a.prepareNext(1) && a.start(2);
      observe(ended && same && a.tick() == 1,
              "round end, reset and next start all succeed within one authoritative tick",
              "'No next-round action in this step' is a caller convention; the API does not bind "
              "prepareNext/start to a later tick or to a preparation period (an open rule)."); }
    { Arena a = live(1);
      a.step(1, {{1,0}});
      bool ab = a.abortForDeparture(1) && a.phase() == Phase::Aborted && a.scores()[1] == 1;
      observe(ab, "departure after a decided round aborts the match and keeps the recorded score",
              "how an aborted match with a recorded score settles (forfeit, void, partial) is open."); }
    { Arena a(1, 2);
      observe(a.abortForDeparture(0) && !a.start(1), "departure before the first start aborts; no start afterwards"); }

    std::puts("-- stale and foreign events");
    { Arena a = live(1);
      a.step(1, {{1,1}}); a.prepareNext(1);
      bool prep = a.step(2, {{1,0},{2,0}}) && a.players()[0].alive;
      a.start(2);
      bool stale = a.step(3, {{1,0}}) && a.players()[0].alive;
      observe(prep && stale, "eliminations during Prepared, and from the previous epoch, are ignored"); }
    { Arena a = live(1);
      a.step(1, {}, {{1,0,std::numeric_limits<U64>::max(),true}});
      bool locked = a.step(2, {}, {{1,0,5,false}}) && a.players()[0].fireHeld;
      observe(locked, "an input with sequence UINT64_MAX freezes that participant's inputs for the round",
              "sequences are caller-supplied. Integration must derive them from the server's own input "
              "stream; O3DE assigns input ids and can substitute an older input on loss."); }
    { Arena a = live(2);
      bool cross = a.step(1, {}, {{1,3,1,true}}) && a.players()[3].fireHeld;
      observe(cross, "input for any participant id is accepted from any caller",
              "no connection-to-participant binding in the specimen (listed in the PR's obligations)."); }
    { Arena a = live(1);
      a.step(1, {{1,1},{1,1},{1,1}});
      observe(a.scores()[0] == 1, "a triplicated elimination of one player scores once"); }
    { Arena a = live(1);
      a.step(1, {{1,1}});
      bool late = a.step(2, {{1,0}}) && a.players()[0].alive && a.scores()[0] == 1;
      observe(late, "an elimination arriving after RoundEnded changes nothing"); }

    std::puts("-- same-tick and adjacent-tick settlement");
    { Arena a = live(1);
      a.step(1, {{1,0},{1,1}});
      observe(a.result() == Result::Draw, "mutual elimination in one tick is a draw"); }
    { Arena a = live(1);
      a.step(1, {{1,1}});
      a.step(2, {{1,0}});
      observe(a.result() == Result::West && a.players()[0].alive,
              "a trade 1/128 s apart settles as a win; the second death is discarded",
              "draw vs win turns on step ordering. Any trade window, projectile in flight or pending "
              "damage at round end is an open rule this lifecycle does not yet express."); }
    { Arena a = live(1);
      a.step(1, {{1,1}}, {{1,0,1,true}});
      observe(!a.players()[0].fireHeld, "held fire is cleared on the step that ends the round"); }

    std::puts("-- persistence and termination");
    { Arena a = live(1); U64 t = 0; unsigned rounds = 0;
      for (U64 r = 1; r <= 200; ++r) {
          a.step(++t, {{r,0},{r,1}}); ++rounds;
          if (!a.prepareNext(r) || !a.start(r + 1)) break;
      }
      observe(a.phase() == Phase::Live && a.scores()[0] == 0 && rounds == 200,
              "200 consecutive mutual draws leave the match live and scoreless",
              "with no round time limit and draws scoring nothing, rounds are unbounded. Consistent "
              "with the settled 'no forced time limit'; whether draws need a terminal rule is open."); }
    { Arena a = live(3); U64 t = 0;
      for (unsigned i = 0; i < 6; ++i) a.dirtyForTest(i);
      a.step(++t, {{1,3},{1,4},{1,5}});
      a.prepareNext(1);
      bool iso = a.world().projectiles == 0 && a.world().pendingEffects == 0;
      for (const auto& p : a.players())
          iso = iso && p.alive && p.health == 100 && !p.armed && p.ammo == 0 && p.cooldown == 0 &&
                !p.fireHeld && p.inputSequence == 0 && p.velocity.x == 0;
      observe(iso, "3v3: every dirtied player and world field is restored by prepareNext"); }
    { Arena a = live(1);
      a.step(1, {{1,1}}); a.prepareNext(1);
      observe(a.players()[0].id == 0 && a.players()[1].id == 1 && a.scores()[0] == 1,
              "slot ids and match score survive the reset; everything per-player is rebuilt",
              "per-player state is reconstructed wholesale. Any cross-round accomplishment (including a "
              "match-ending ultimate) would need attributed, idempotent events and a history that "
              "deliberately survives prepareNext; none exists in the specimen."); }
    { Arena a = live(1);
      a.step(1, {{1,1}});
      observe(true, "eliminations carry no attribution (no source, weapon or event id)",
              "sufficient for round outcome; insufficient for qualification, assists or duplicate-delivery "
              "rejection beyond the alive flag."); }

    std::printf("\n%d probes carry a NOTE; %d unexpected results\n", notes, fails);
    return fails ? 1 : 0;
}
