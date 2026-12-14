#include "dart.hpp"
// A timing control outside the leader board. Same SDK parsing, no search.
struct Idle { dart::Action decide(const dart::Obs&) const { return {}; } };
DART_MAIN(Idle)
