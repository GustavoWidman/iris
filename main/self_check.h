#pragma once
#include <algorithm>
#include <array>
#include <cstddef>
#include <cstdint>

// The bridge asks its own Matter server the same small question a phone starts
// with. A phone that gets no answer shows "Unavailable", so silence here means
// the bridge is deaf, whatever the reason inside the SDK.
//
// The question is an unauthenticated secure-channel message with an opcode no
// Matter stack handles. A working server only acknowledges it. It changes no
// attribute and never leaves the board. tools/reach.py sends the same bytes
// from outside.
namespace self_check {

constexpr size_t kQuestionSize = 22;

inline std::array<uint8_t, kQuestionSize>
question(uint32_t counter, uint64_t node, uint16_t exchange) {
    std::array<uint8_t, kQuestionSize> out{};
    size_t at = 0;
    auto put = [&](uint64_t value, size_t bytes) {
        for (size_t i = 0; i < bytes; ++i)
            out[at++] = static_cast<uint8_t>(value >> (8 * i));
    };
    put(0x04, 1); // A source node follows.
    put(0, 2);    // Session 0: unauthenticated.
    put(0, 1);    // Unicast, no privacy.
    put(counter, 4);
    put(node, 8);
    put(0x05, 1); // From the initiator, please acknowledge.
    put(0xF0, 1); // An opcode nothing handles.
    put(exchange, 2);
    put(0, 2); // Secure channel protocol.
    return out;
}

// True for a message that acknowledges the question with this counter.
inline bool acknowledges(const uint8_t *data, size_t size, uint32_t counter, uint16_t exchange) {
    auto read = [&](size_t at, size_t bytes) {
        uint32_t value = 0;
        for (size_t i = 0; i < bytes; ++i)
            value |= static_cast<uint32_t>(data[at + i]) << (8 * i);
        return value;
    };
    if (size < 8 || read(1, 2) != 0)
        return false;
    const uint8_t flags = data[0];
    const size_t destination = (flags & 0x03) == 1 ? 8 : ((flags & 0x03) == 2 ? 2 : 0);
    const size_t body = 8 + ((flags & 0x04) ? 8 : 0) + destination;
    if (size < body + 10 || !(data[body] & 0x02))
        return false;
    return read(body + 2, 2) == exchange && read(body + 6, 4) == counter;
}

enum class Action : uint8_t { None, ReconnectWifi, RestartOffline, RestartDeaf };

// What one check a minute adds up to. Restarting is the last resort: it clears
// a stuck state without explaining it, so the reason is always recorded.
class Judge {
public:
    static constexpr int64_t kReconnectAfter = 60;
    static constexpr int64_t kRestartAfter = 10 * 60;
    static constexpr int64_t kRestartAtMost = 4 * 60 * 60;
    static constexpr unsigned kDeafChecks = 5;

    // `offline_restarts` counts restarts in a row that didn't bring the network
    // back. Each one doubles the wait, so a dead router doesn't mean a reboot
    // every ten minutes all night.
    explicit Judge(unsigned offline_restarts = 0)
        : offline_limit_(
              std::min(kRestartAtMost, kRestartAfter << std::min(offline_restarts, 8u))) {
    }

    // `now` is in seconds since boot. `answered` only matters while online.
    Action step(int64_t now, bool online, bool answered) {
        if (!online) {
            unanswered_ = 0;
            if (offline_since_ < 0)
                offline_since_ = now;
            const int64_t offline = now - offline_since_;
            if (offline >= offline_limit_)
                return Action::RestartOffline;
            return offline >= kReconnectAfter ? Action::ReconnectWifi : Action::None;
        }
        offline_since_ = -1;
        if (answered) {
            trusted_ = true;
            unanswered_ = 0;
            return Action::None;
        }
        ++unanswered_;
        // A check that has never worked proves nothing about the server.
        return trusted_ && unanswered_ >= kDeafChecks ? Action::RestartDeaf : Action::None;
    }

    bool trusted() const {
        return trusted_;
    }

    unsigned unanswered() const {
        return unanswered_;
    }

private:
    int64_t offline_limit_;
    int64_t offline_since_ = -1;
    unsigned unanswered_ = 0;
    bool trusted_ = false;
};

} // namespace self_check
