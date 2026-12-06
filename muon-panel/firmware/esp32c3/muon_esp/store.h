// What must survive a reboot (mp::Persist) in NVS, one key per field so a
// firmware update that adds fields keeps the old ones.
#pragma once
#include "controller.h"

namespace store {
void load(mp::Persist& p);
void save(const mp::Persist& p);
void wipe();  // factory reset (the dashboard's "forget everything")
}  // namespace store
