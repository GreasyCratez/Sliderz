// The Volume (parameter 0, in its own units) of every program, measured on the finished plugin so that this
// plugin matches the other GreasyCratez instruments. Applied last: it replaces the Volume the bank gives, so after a
// sound change measure again and write this file again; the bank's own level step no longer decides the Volume.
// Saved projects keep their own Volume. Programs that are not listed keep the bank's. MIT, (c) 2026 GreasyCratez.
#pragma once
#include <cstring>
#include <vector>

namespace gclev
{
struct Level { const char* name; float volume; };
static const Level kLevels[] = {
    {"Init Big", -4.3f},
    {"Bass Root Cellar", -1.6f},
    {"Bass Twin Pipe", -9.4f},
    {"Bass Sync Growl", -5.4f},
    {"Bass Ring Iron", 1.0f},
    {"Lead Slider Solo", -9.2f},
    {"Lead Sync Sweep", -9.1f},
    {"Lead Hollow Reed", -9.5f},
    {"Lead Whistle Self", -6.4f},
    {"Lead Octave Stack", -7.3f},
    {"Pad Slow Tide", -11.1f},
    {"Pad Glass Orbit", -6.0f},
    {"Keys Plucked Wire", 1.1f},
    {"Keys Soft Organ", -9.8f},
    {"Brass Fanfare Panel", -7.5f},
    {"Patch Wandering Steps", -8.0f},
    {"Patch Clock Run Fog", -0.3f},
    {"Patch Siren Pipe", -10.2f},
    {"Patch Metal Bell", -2.7f},
    {"Patch Ring Gong", -7.2f},
    {"Patch Wind Over Dunes", -4.3f},
    {"Patch Kick Drum Cord", 5.0f},
    {"Patch Switch Flip", -0.3f},
    {"Patch Inverted Swell", -0.8f},
    {"Patch Velocity Bite", -1.1f},
    {"Patch Wheel Opens", -10.2f},
    {"Patch Follower Wah", -2.7f},
    {"Patch Key High Fifths", -6.8f},
    {"Patch Drone Engine", 4.7f},
    {"Init Small", -0.3f},
    {"Duo Two Fingers", -2.8f},
    {"Duo Hollow Pair", -9.0f},
    {"Duo Drone and Tune", -0.7f},
    {"Duo Ring Talk", -8.9f},
    {"Duo Cross Sweep", -2.6f},
    {"Bass Pulse Motor", -7.8f},
    {"Lead Small Screamer", -5.6f},
    {"Lead Square Vibrato", -10.5f},
    {"Lead Narrow Voice", -1.4f},
    {"Lead Three Versions", -9.9f},
    {"Lead Fifth Stack", -1.1f},
    {"Pad Two Voice Haze", -7.9f},
    {"Pad Slow Sync", -0.3f},
    {"Keys Reed Couple", -6.4f},
    {"Seq Sample Steps", -0.7f},
    {"Seq Bubble Filter", -4.5f},
    {"Seq Scale Ladder", -6.1f},
    {"FX Falling Saucer", -6.4f},
    {"FX Radio Static", -1.7f},
    {"FX Robot Chorus", -1.2f},
    {"FX Sync Riser", -4.6f},
    {"Perc Noise Hat", 5.7f},
    {"Perc Zap Gun", 4.2f},
};

inline std::vector<float> level(const char* name, std::vector<float> v)
{
    for (const Level& l : kLevels)
        if (!v.empty() && std::strcmp(l.name, name) == 0) { v[0] = l.volume; break; }
    return v;
}
}
