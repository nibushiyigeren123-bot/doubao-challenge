#include "dart.hpp"
#include <fstream>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <cmath>
using namespace dart;
static void require(bool ok, const char* s){ if(!ok) throw std::runtime_error(s); }
int main(int argc,char** argv) try {
    require(argc==4,"check map.txt clones lastSeed");
    std::ifstream f(argv[1]); std::ostringstream s; s<<f.rdbuf();
    auto map=std::make_shared<Map>();
    auto err=parse_map(s.str(),*map); if(!err.empty())throw std::runtime_error(err);
    const Map& m=*map;
    int n=std::stoi(argv[2]), count=std::stoi(argv[3]);
    require(n>0&&n<MAXP&&count>0,"invalid count");
    i64 clearance=INT64_MAX, pairDist=INT64_MAX, idleDead=0;
    int checked=0;
    for(int side=0;side<2;++side) {
        Config cf; cf.select_mode(M_ELIM); cf.clones=n; cf.solo_side=side;
        require(cfg_problem(cf).empty(),"bad configuration");
        const auto form=Formation::defaults(m,cf);
        // Distance from each centre to the nearest of all four map edges and all void cells.
        std::vector<std::pair<int,int>> pits;
        for(int y=0;y<m.ny;++y)for(int x=0;x<m.nx;++x)if(m.at(x,y)==C_PIT)pits.push_back({x,y});
        for(int seed=1;seed<=count;++seed){
            Game g(cf,map,false,seed,&form);
            for(int k=0;k<g.n;k++){
                auto& p=g.p[k];
                require(p.alive && p.team==cf.team_for(k),"formation or team");
                require(m.in_side_deploy(p.team,p.x,p.y),"out of bounds");
                require(!circle_hits_wall(m,cf.body_r,p.x,p.y),"wall");
                i64 dist=std::min({p.x,m.width()-p.x,p.y,m.height()-p.y});
                for(auto [x,y]:pits){
                    i64 dx=p.x-iclamp(p.x,x*CELL,(x+1)*CELL);
                    i64 dy=p.y-iclamp(p.y,y*CELL,(y+1)*CELL);
                    i64 d2=dx*dx+dy*dy;
                    if(d2<dist*dist) dist=isqrt(d2);
                }
                require(dist>=cf.body_r,"cliff at spawn");
                clearance=std::min(clearance,dist-cf.body_r);
                for(int j=0;j<k;j++){
                    i64 dx=p.x-g.p[j].x, dy=p.y-g.p[j].y;
                    pairDist=std::min(pairDist,dx*dx+dy*dy);
                    require(dx*dx+dy*dy>=4*cf.body_r*cf.body_r,"overlap");
                }
                checked++;
            }
            Action idle[MAXP]{};
            for(int i=0;i<8;i++)g.step(idle);
            idleDead+=g.n-g.alive_count();
            for(int k=0;k<g.n;k++)require(g.p[k].x==g.spx[k]&&g.p[k].y==g.spy[k],"idle displacement");
        }
    }
    require(!idleDead,"spawn death");
    std::cout<<"{\"map\":\""<<m.name<<"\",\"clones\":"<<n<<",\"seeds\":"<<count
      <<",\"sides\":2,\"spawns\":"<<checked<<",\"min_center_dist_mm\":"<<std::sqrt(double(pairDist))
      <<",\"min_rim_clearance_mm\":"<<clearance<<",\"idle_ticks\":8,\"idle_deaths\":"<<idleDead<<"}\n";
    return 0;
} catch(const std::exception& e){std::cerr<<e.what()<<"\n";return 1;}
