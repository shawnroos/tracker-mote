// Model PatchImpl_perf.cpp's synchronous delivery with an independent host.
#include <cassert>
#include <cstdio>
#include <optional>
#include <string>
#include "skan_engine.h"
struct Patch {
    enum class ParamChangeSource { kPatchAssign };
    float raw[118]{}, macro[118]{};
    int depth=0, high=0;
    std::optional<float> getParamValue(int id) const { return raw[id]; }
    void setParamValue(int id, float val, ParamChangeSource = ParamChangeSource::kPatchAssign);
};
constexpr int kDirect=57,kCount=117,kTargets=15,kLfo=22,kStride=8,kSavedSleep=56,kAmp=15;
const char* destinations[16]{};
int toIndex(float v,int end){return v<0?0:v>end?end:static_cast<int>(v+.5f);}
namespace fmt { template<class... Args> std::string format(Args...){return {};} }
std::string formatDepth(float,bool){return {};}
#include "direct_controls.h"
DirectRouting routing[4];
skan::Engine engines[4]={skan::Engine(0),skan::Engine(1),skan::Engine(2),skan::Engine(3)};
void Patch::setParamValue(int id,float val,ParamChangeSource){
    raw[id]=val;
    ++depth;
    assert(depth<=2);
    if (depth>high) high=depth;
    if (id!=117) for(int v=0;v<4;v++) routing[v].apply(engines[v],this,id,raw[id]+macro[id]);
    --depth;
}
int main(){
    Patch p;
    routing[0].owner=true;
    p.raw[117]=1;
    p.setParamValue(56,0);
    assert(p.raw[117]==0);
    p.setParamValue(56,1);
    assert(p.raw[117]==1);
    p.setParamValue(26,13); p.setParamValue(27,.11f);
    p.setParamValue(28,15); p.setParamValue(29,.22f);
    p.setParamValue(60,.25f);
    assert(!p.raw[60] && p.high==2);
    for(auto& e:engines){
        const auto& sends=e.router.routing.sends[0];
        assert(sends[0].depth==.11f && sends[1].depth==.22f);
    }
    // Free a slot after the nested rejection: the rejected pitch must
    // not reappear as a zero-base macro on voices 1..3.
    p.setParamValue(29,0);
    for (auto& e : engines)
        assert(e.router.routing.sends[0][1].destination == skan::Destination::Off);
    p.setParamValue(29,1e-6f);
    for (auto& e : engines) assert(e.router.routing.sends[0][1].depth == 1e-6f);
    p.macro[29]=.18f;
    p.setParamValue(29,1e-7f);
    assert(!p.raw[29]);
    for(auto& e:engines) assert(e.router.routing.sends[0][1].depth==.18f);
    p.setParamValue(60,-.25f);
    p.setParamValue(29,.23f);
    assert(!p.raw[29]);
    for(auto& e:engines){
        const auto& sends=e.router.routing.sends[0];
        assert(sends[0].depth==.11f && sends[1].depth==-.25f);
        assert(sends[1].destination==skan::Destination::Pitch);
    }
    puts("PASS synchronous correction on four voices, macro priority, sleep mirror, maximum notification nesting 2");
}
