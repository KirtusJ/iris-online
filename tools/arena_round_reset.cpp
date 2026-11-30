// Iris Online: standalone authoritative Arena round-reset specimen (C++17).
// No O3DE dependency; simulated state only. Elimination events are server-only.
#include <algorithm>
#include <array>
#include <cstdint>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <vector>

namespace iris::arena {
using U64 = std::uint64_t;
enum class Phase { Prepared, Live, RoundEnded, MatchEnded, Aborted };
enum class Result { None, West, East, Draw };
struct Vec { int x{}, y{}, z{}; };
struct Player {
    unsigned id{}, team{};
    bool alive{true}, armed{}, fireHeld{};
    int health{100}, ammo{}, cooldown{};
    Vec position{}, velocity{};
    U64 inputSequence{};
};
struct Input { U64 round; unsigned id; U64 sequence; bool fire; };
struct Elimination { U64 round; unsigned id; };
struct World {
    std::array<bool, 6> rackAvailable{};
    unsigned projectiles{}, pendingEffects{};
};
class Arena {
public:
    Arena(unsigned teamSize, unsigned winsRequired)
        : size_(teamSize), target_(winsRequired) {
        if (size_ < 1 || size_ > 3 || target_ == 0)
            throw std::invalid_argument("invalid Arena configuration");
        resetWorld();
    }
    bool start(U64 epoch) {
        if (phase_ != Phase::Prepared || epoch != round_) return false;
        phase_ = Phase::Live;
        return true;
    }
    // Called once per completed authoritative step. Batch all deaths before
    // adjudicating, including mutual eliminations at the same server tick.
    bool step(U64 tick, const std::vector<Elimination>& deaths = {},
              const std::vector<Input>& inputs = {}) {
        if (tick <= lastTick_) return false;
        lastTick_ = tick;
        if (phase_ != Phase::Live) return true;
        for (const auto& in : inputs) {
            if (in.round != round_ || in.id >= players_.size()) continue;
            auto& p = players_[in.id];
            if (!p.alive || in.sequence <= p.inputSequence) continue;
            p.inputSequence = in.sequence;
            p.fireHeld = in.fire;
        }
        for (const auto& death : deaths) {
            if (death.round != round_ || death.id >= players_.size()) continue;
            auto& p = players_[death.id];
            p.alive = false;
            p.health = 0;
            p.fireHeld = false;
            p.velocity = {};
        }
        std::array<unsigned, 2> living{};
        for (const auto& p : players_) if (p.alive) ++living[p.team];
        if (living[0] && living[1]) return true;
        result_ = !living[0] && !living[1] ? Result::Draw
                 : living[0] ? Result::West : Result::East;
        if (result_ == Result::West) ++score_[0];
        if (result_ == Result::East) ++score_[1];
        // Freeze held controls immediately. No next-round action in this step.
        for (auto& p : players_) p.fireHeld = false;
        phase_ = std::max(score_[0], score_[1]) >= target_
            ? Phase::MatchEnded : Phase::RoundEnded;
        return true;
    }
    // Explicit server reset boundary. Repeated requests cannot advance twice.
    // The next round stays Prepared until the authority opens it separately.
    bool prepareNext(U64 completedRound) {
        if (phase_ != Phase::RoundEnded || completedRound != round_ ||
            round_ == std::numeric_limits<U64>::max()) return false;
        ++round_;
        resetWorld();
        return true;
    }
    // Temporary specimen policy: never silently replace an absent participant.
    bool abortForDeparture(unsigned id) {
        if (id >= players_.size() || phase_ == Phase::MatchEnded ||
            phase_ == Phase::Aborted) return false;
        for (auto& p : players_) p.fireHeld = false;
        phase_ = Phase::Aborted;
        return true;
    }
    // Test-only simulation of accumulated runtime state; no network access.
    bool dirtyForTest(unsigned id) {
        if (phase_ != Phase::Live || id >= players_.size() || !players_[id].alive)
            return false;
        auto& p = players_[id];
        p.health = 17; p.armed = true; p.ammo = 4; p.cooldown = 9;
        p.position = {11, 22, 33}; p.velocity = {4, 5, 6}; p.fireHeld = true;
        world_.rackAvailable[id] = false;
        world_.projectiles = 3; world_.pendingEffects = 2;
        return true;
    }
    Phase phase() const { return phase_; }
    Result result() const { return result_; }
    U64 round() const { return round_; }
    U64 tick() const { return lastTick_; }
    const auto& scores() const { return score_; }
    const auto& players() const { return players_; }
    const World& world() const { return world_; }
private:
    void resetWorld() {
        players_.clear();
        world_ = {};
        for (unsigned t = 0; t < 2; ++t) {
            for (unsigned slot = 0; slot < size_; ++slot) {
                Player p;
                p.id = t * size_ + slot; p.team = t;
                // Abstract unique spawn slots, not CourtSession coordinates.
                p.position = {t == 0 ? -10 : 10, static_cast<int>(slot * 3), 0};
                players_.push_back(p);
                world_.rackAvailable[p.id] = true;
            }
        }
        result_ = Result::None;
        phase_ = Phase::Prepared;
    }
    unsigned size_, target_;
    U64 round_{1}, lastTick_{};
    std::array<unsigned, 2> score_{};
    Phase phase_{Phase::Prepared};
    Result result_{Result::None};
    std::vector<Player> players_;
    World world_;
};
} // namespace iris::arena

using namespace iris::arena;
static unsigned checks = 0;
static void require(bool b, const char* message) {
    if (!b) throw std::runtime_error(message);
    ++checks;
}
static void clean(const Arena& a, unsigned n) {
    require(a.players().size() == 2 * n, "roster size");
    require(a.world().projectiles == 0 && a.world().pendingEffects == 0,
            "transient world state survived");
    for (const auto& p : a.players()) {
        require(p.alive && p.health == 100 && !p.armed && p.ammo == 0 &&
                p.cooldown == 0 && !p.fireHeld && p.inputSequence == 0,
                "player state survived");
        require(p.position.x == (p.team == 0 ? -10 : 10) &&
                p.position.y == static_cast<int>((p.id % n) * 3) &&
                p.position.z == 0 && p.velocity.x == 0 && p.velocity.y == 0 &&
                p.velocity.z == 0, "spawn or momentum survived");
        require(a.world().rackAvailable[p.id], "rack not restored");
    }
}
static void scenario(unsigned n) {
    Arena a(n, 2); // Test target only, not a gameplay decision.
    clean(a, n);
    require(!a.start(0) && a.start(1) && !a.start(1), "start gate");
    for (U64 t = 1; t <= 128 * 60 * 10; ++t)
        if (!a.step(t)) throw std::runtime_error("clock progression");
    require(a.phase() == Phase::Live && a.scores()[0] == 0 && a.scores()[1] == 0,
            "idle timeout or invented score");
    U64 t = a.tick();
    for (unsigned id = 0; id < 2 * n; ++id)
        require(a.dirtyForTest(id), "dirty fixture failed");
    require(a.step(++t, {}, {{1,0,7,true}}), "valid input");
    require(a.players()[0].inputSequence == 7, "input ignored");
    require(a.step(++t, {}, {{1,0,6,false}}) && a.players()[0].fireHeld,
            "out-of-order input accepted");
    for (unsigned slot = 0; slot + 1 < n; ++slot) {
        require(a.step(++t, {{1,n+slot}}), "partial elimination");
        require(a.phase() == Phase::Live && !a.players()[n+slot].alive,
                "premature round end or respawn");
    }
    require(a.step(++t, {{1,2*n-1},{1,2*n-1}}), "final elimination");
    require(a.phase() == Phase::RoundEnded && a.result() == Result::West &&
            a.scores()[0] == 1 && a.scores()[1] == 0, "winner or duplicate score");
    require(!a.step(t, {{1,0}}), "repeated tick accepted");
    require(a.step(++t, {{1,0}}, {{1,0,8,true}}) && a.scores()[0] == 1 &&
            !a.players()[0].fireHeld, "ended round mutated");
    require(!a.prepareNext(0) && a.prepareNext(1) && !a.prepareNext(1),
            "reset gate not idempotent");
    require(a.round() == 2 && a.tick() == t && a.scores()[0] == 1 &&
            a.phase() == Phase::Prepared, "match state not preserved");
    clean(a, n);
    require(a.step(++t, {{2,0}}, {{2,0,1,true}}) && a.players()[0].alive &&
            !a.players()[0].fireHeld, "prepared gate failed");
    require(a.start(2), "second round start");
    require(a.step(++t, {{1,0},{2,999}}, {{1,0,999,true},{2,999,1,true}}) &&
            a.players()[0].alive && a.players()[0].inputSequence == 0,
            "stale epoch or invalid participant accepted");
    require(a.step(++t, {}, {{2,0,1,true}}) && a.players()[0].fireHeld,
            "new epoch sequence rejected");
    std::vector<Elimination> mutual;
    for (unsigned id=0; id<2*n; ++id) mutual.push_back({2,id});
    require(a.step(++t, mutual) && a.result() == Result::Draw &&
            a.scores()[0] == 1 && a.scores()[1] == 0, "mutual elimination scored");
    require(a.prepareNext(2) && a.start(3), "draw reset");
    clean(a, n);
    std::vector<Elimination> east;
    for (unsigned id=n; id<2*n; ++id) east.push_back({3,id});
    require(a.step(++t, east) && a.phase() == Phase::MatchEnded &&
            a.scores()[0] == 2, "match conclusion");
    require(!a.prepareNext(3) && !a.start(3), "terminal reset accepted");
    Arena reversed(n, 2);
    require(reversed.start(1), "reversed fixture");
    std::reverse(mutual.begin(), mutual.end());
    for (auto& e : mutual) e.round = 1;
    require(reversed.step(1, mutual) && reversed.result() == Result::Draw,
            "death order changed outcome");
    Arena departure(n, 2);
    require(departure.start(1) && !departure.abortForDeparture(999) &&
            departure.abortForDeparture(0) && departure.phase() == Phase::Aborted &&
            !departure.prepareNext(1) && !departure.start(1), "departure gate");
    std::cout << n << "v" << n << ": PASS\n";
}
int main() {
    try {
        for (unsigned n=1; n<=3; ++n) scenario(n);
        bool bad = false;
        try { Arena a(4, 2); } catch (const std::invalid_argument&) { bad = true; }
        require(bad, "unsupported roster accepted");
        bad = false;
        try { Arena a(1, 0); } catch (const std::invalid_argument&) { bad = true; }
        require(bad, "invalid score target accepted");
        std::cout << checks << " assertions passed\n";
    } catch (const std::exception& e) {
        std::cerr << "FAIL: " << e.what() << '\n';
        return 1;
    }
}
