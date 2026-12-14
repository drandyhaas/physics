// The dashboard (HTTP on port 80) and the live stream for a laptop
// (newline-delimited JSON on TCP port 2323). Each runs in its own FreeRTOS
// task and takes app::Guard only while copying data out.
//
// HTTP:
//   GET  /              the page (page.h)
//   GET  /api/status    everything on the page except hits, the map, the curve, the history
//   GET  /api/live?since=N   hits after sequence number N, all units: {"seq","rate","more","hits":[[unit,flags,x,y],...]}
//   GET  /api/map       the cumulative hit map: {"total","cells":[[row 0: 22 columns],...21 rows]}
//   GET  /api/scan      the live scan, or the saved curve with its knee and working point
//   GET  /api/history   7 days of 10-minute records, CSV
//   POST /api/set       led=a|c|o, xy=0|1, vth=<mV>, hvcal=<0.90-1.10>, ssid=..&pass=.. (saves and restarts)
//   POST /api/do        what=rescan|fill|skipfill|clearfault|resetmap|reboot|forget
#pragma once

namespace web {
void begin();  // starts both tasks (after net::begin)
}
