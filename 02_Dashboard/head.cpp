#include "kino/servo/Pca9685ServoBus.hpp"
#include "kino/config/HeadConfig.hpp"
#include <algorithm>
#include <chrono>
#include <poll.h>
#include <unistd.h>
#include <csignal>
#include <cstdio>
#include <charconv>
#include <cstring>

// Tracking uses signed percentages. Manual commands use a separate marker.
// A lost writer, stalled camera or missed deadline releases the outputs.
int main(int argc, char** argv) {
    using namespace std::chrono;
    const bool trace = argc >= 2 && std::string(argv[1]) == "--trace";
    const bool simulate = trace || (argc >= 2 && std::string(argv[1]) == "--simulate");
    int arg = simulate ? 2 : 1;
    int pose[2] = {};
    if (argc != arg) {
        if (argc != arg+3 || std::string(argv[arg++])!="--pose") return 2;
        for (int& axis : pose) {
            const char* start = argv[arg++];
            const char* end = start+std::strlen(start);
            int steps = 0;
            auto parsed = std::from_chars(start,end,steps);
            if (parsed.ec!=std::errc{} || parsed.ptr!=end || steps<=-300 || steps>=3700)
                return 2;
            axis = steps*5;
        }
    }
    kino::core::Logger log(kino::core::LogLevel::Error);
    kino::servo::Pca9685ServoBus bus({}, log);
    if (!simulate && !bus.initialize()) return 1;
    int origin[2] = {};
    bool following = false;
    auto last = steady_clock::now();
    pollfd input{STDIN_FILENO, POLLIN, 0};
    int result = 0;
    // Keep one current target. A new packet can reverse an unfinished move.
    // Do not refresh the camera watchdog on intermediate motor ticks.
    int sent[2] = {pose[0],pose[1]};
    bool initialized = false;
    auto deadline = last + milliseconds(500);
    auto nextTick = last;
    auto tick = [&]() {
        for (int i=0;i<2;++i) {
            if (initialized && sent[i]==pose[i]) continue;
            const int next=sent[i]+std::clamp(pose[i]-sent[i],-5,5);
            if (!simulate && !bus.writePulse(i,1500+next,milliseconds(100))) return false;
            sent[i]=next;
        }
        initialized=true;
        if (trace) {
            printf("%d %d\n",1500+sent[0],1500+sent[1]);
            fflush(stdout);
        }
        nextTick=steady_clock::now()+milliseconds(24);
        return true;
    };
    while (true) {
        const bool moving = sent[0]!=pose[0] || sent[1]!=pose[1];
        const auto wake = moving ? std::min(deadline,nextTick) : deadline;
        const auto timeout = ceil<milliseconds>(wake-steady_clock::now()).count();
        const int ready = poll(&input,1,timeout>0 ? int(timeout) : 0);
        if (ready<0 || (input.revents & (POLLERR|POLLHUP|POLLNVAL)) ||
            steady_clock::now()>=deadline) break;
        if (ready==0) {
            if (!moving) continue;
            if (!tick()) { result=1; break; }
            continue;
        }
        signed char error[2];
        if (read(0, error, 2) != 2) break;
        deadline=steady_clock::now()+milliseconds(500);
        // Manual magnitude encodes 2*(steps-1)+axis+1. Zero holds.
        const bool manual = error[0] == -128 || error[0] == -127;
        // Face follow sends a range profile and two increments in [-4,4].
        // Legacy percentage commands remain available for object tracking.
        const int profile = int(error[0])+126;
        const bool calibrated = profile==12;
        const bool face = profile>=0 && profile<=12;
        if (face && (error[1]<0 || error[1]>80)) break;
        constexpr int yawRange[] = {10,30,60,90};
        const int magnitude = std::abs(int(error[1]));
        const int steps = (magnitude+1)/2;
        if (manual && steps>10) break;
        auto now = steady_clock::now();
        if (!manual && !following) {
            std::copy_n(pose,2,origin);
            last = now;
        }
        following = !manual;
        bool advance = now - last >= milliseconds(90);
        if (advance) last = now;
        for (int i=0; i<2; ++i) {
            if (manual && magnitude && (magnitude-1)%2 == i) {
                const int next = pose[i] + steps*(error[1]>0 ? 5 : -5);
                // Reject invalid waveforms before converting to unsigned microseconds.
                if (1500+next <= 0 || 1500+next >= 20000) {
                    result = 1;
                    break;
                }
                pose[i] = next;
            }
            else if (face) {
                const int delta = (i==0 ? error[1]/9 : error[1]%9)-4;
                const int radius = 5*(i==0 ? 10*(1+profile/4) : yawRange[profile%4]);
                const int next = pose[i]+delta*5;
                constexpr int low[] = {500,685}, high[] = {1410,2035};
                const bool outside = calibrated
                    ? (1500+next<low[i] || 1500+next>high[i])
                    : std::abs(next-origin[i])>radius;
                if (outside || 1500+next<=0 || 1500+next>=20000) {
                    result = 1;
                    break;
                }
                pose[i] = next;
            }
            else if (!manual && advance && std::abs(int(error[i])) > 10) {
                const int next = pose[i] + (error[i]>0 ? 5 : -5);
                if (1500+next>0 && 1500+next<20000)
                    pose[i] = std::clamp(next, origin[i]-50, origin[i]+50);
            }
        }
        if (result) break;
        // Establish both outputs on the first valid packet, even for a hold.
        if (!initialized && !tick()) { result=1; break; }
        if (simulate && !trace) printf("%d %d\n",1500+pose[0],1500+pose[1]);
    }
    if (!simulate && !bus.stopAll()) return 1;
    // Stop may interrupt a ramp. Report the last pulse pair, not its target.
    if (!simulate && !result) printf("%d %d\n",sent[0]/5,sent[1]/5);
    return result;
}
