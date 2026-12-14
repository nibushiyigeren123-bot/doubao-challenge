#pragma once
// Only embedded into the single contestant. Neither referee nor clone bots use this code.
#include "dart.hpp"
#include <chrono>
#include <cstdio>
#include <array>
#include <cmath>
#include <algorithm>
namespace league {
using Clock=std::chrono::steady_clock;
static Clock::time_point begin;
static bool touched=false;
static int steps=0,cut=0,peak=0,over=0,obsPeak=0;
static std::array<int,16> hist{};
inline int micros() {
    return int(std::chrono::duration_cast<std::chrono::microseconds>(Clock::now()-begin).count());
}
inline bool expired(int microseconds=4600) {
    if(micros()<microseconds) return false;
    touched=true;
    return true;
}
template<class PlayerBot> int run(){
    using namespace dart;
    std::ios::sync_with_stdio(false); std::cin.tie(nullptr);
    static GameInfo gi;
    if(!read_info(std::cin,gi))return 1;
    current_info()=&gi;
    static PlayerBot b;
    call_init(b,gi,0);
    Obs o;
    while(read_obs(std::cin,gi,o)){
        begin=Clock::now(); touched=false;
        const Action a=b.decide(o);
        const int elapsed=micros();
        if(o.t){
            ++steps;
            if(touched) ++cut;
            if(elapsed>peak) peak=elapsed;
            if(elapsed>7000) ++over;
            ++hist[std::min(15,elapsed/500)];
        }else obsPeak=elapsed;
        std::cout<<a.mx<<' '<<a.my<<' '<<a.act<<' '<<a.ax<<' '<<a.ay<<' '<<a.msg;
        if(gi.M().has_terrain_rules())std::cout<<" TERRAIN";
        std::cout<<'\n'<<std::flush;
    }
    // Emitted only on EOF, never in the timed action path. Durations here are wall time.
    std::fprintf(stderr,"LEAGUE %d %d %d %d %d",steps,cut,over,peak,obsPeak);
    for(auto v:hist)std::fprintf(stderr," %d",v);
    std::fprintf(stderr,"\n");
    return 0;
}
}
#undef DART_MAIN
#define DART_MAIN(BotType) int main(){return ::league::run<BotType>();}
