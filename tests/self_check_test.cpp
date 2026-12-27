#include <cassert>
#include <cstring>
#include <vector>
#include "../main/self_check.h"

using self_check::Action;
using self_check::Judge;

static std::vector<uint8_t> acknowledgement(uint32_t counter, uint16_t exchange, bool source) {
    std::vector<uint8_t> out = {static_cast<uint8_t>(source ? 0x05 : 0x01), 0, 0, 0, 1, 2, 3, 4};
    out.insert(out.end(), source ? 16 : 8, 0xAB);
    const uint8_t rest[] = {0x02,
                            0x10,
                            static_cast<uint8_t>(exchange),
                            static_cast<uint8_t>(exchange >> 8),
                            0,
                            0,
                            static_cast<uint8_t>(counter),
                            static_cast<uint8_t>(counter >> 8),
                            static_cast<uint8_t>(counter >> 16),
                            static_cast<uint8_t>(counter >> 24)};
    out.insert(out.end(), rest, rest + sizeof(rest));
    return out;
}

static void messages() {
    const auto sent = self_check::question(0x01020304, 0x1122334455667788, 0xBEEF);
    const uint8_t expected[] = {0x04, 0,    0,    0,    0x04, 0x03, 0x02, 0x01, 0x88, 0x77, 0x66,
                                0x55, 0x44, 0x33, 0x22, 0x11, 0x05, 0xF0, 0xEF, 0xBE, 0,    0};
    static_assert(sizeof(expected) == self_check::kQuestionSize);
    assert(std::memcmp(sent.data(), expected, sizeof(expected)) == 0);

    for (const bool source : {false, true}) {
        const auto reply = acknowledgement(0x01020304, 0xBEEF, source);
        auto accepts = [&](size_t size, uint32_t counter, uint16_t exchange) {
            return self_check::acknowledges(reply.data(), size, counter, exchange);
        };
        assert(accepts(reply.size(), 0x01020304, 0xBEEF));
        assert(!accepts(reply.size(), 0x01020305, 0xBEEF));
        assert(!accepts(reply.size(), 0x01020304, 0xBEEE));
        for (size_t size = 0; size < reply.size(); ++size)
            assert(!accepts(size, 0x01020304, 0xBEEF));
    }
    auto encrypted = acknowledgement(1, 2, false);
    encrypted[1] = 7;
    assert(!self_check::acknowledges(encrypted.data(), encrypted.size(), 1, 2));
}

static void deaf() {
    Judge judge;
    int64_t now = 0;
    // Silence before the first answer never restarts the board.
    for (int i = 0; i < 100; ++i)
        assert(judge.step(now += 60, true, false) == Action::None);
    assert(judge.step(now += 60, true, true) == Action::None);
    // One answer in between starts the count again.
    for (int i = 0; i < 4; ++i)
        assert(judge.step(now += 60, true, false) == Action::None);
    assert(judge.step(now += 60, true, true) == Action::None);
    for (int i = 0; i < 4; ++i)
        assert(judge.step(now += 60, true, false) == Action::None);
    assert(judge.step(now += 60, true, false) == Action::RestartDeaf);
}

static void offline() {
    Judge judge;
    assert(judge.step(0, false, false) == Action::None);
    assert(judge.step(59, false, false) == Action::None);
    assert(judge.step(60, false, false) == Action::ReconnectWifi);
    assert(judge.step(599, false, false) == Action::ReconnectWifi);
    assert(judge.step(600, false, false) == Action::RestartOffline);
    // Coming back clears the outage, and an outage isn't counted as deafness.
    assert(judge.step(601, true, true) == Action::None);
    assert(judge.step(700, false, false) == Action::None);
    assert(judge.unanswered() == 0);

    Judge third(2);
    third.step(0, false, false);
    assert(third.step(2399, false, false) == Action::ReconnectWifi);
    assert(third.step(2400, false, false) == Action::RestartOffline);
    Judge many(1000);
    many.step(0, false, false);
    assert(many.step(4 * 3600 - 1, false, false) == Action::ReconnectWifi);
    assert(many.step(4 * 3600, false, false) == Action::RestartOffline);
}

int main() {
    messages();
    deaf();
    offline();
}
