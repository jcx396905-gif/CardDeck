#pragma once
// Physical rows, before Fn/Shift translation. 0: dictation; 10: key marked 0.
constexpr int mapKey(int x,int y){return y==0 && x>=1 && x<=10 ? x : 0;}
