// GreasyCratez Sliderz - the voice. SPDX-License-Identifier: MIT
//
// Signal flow of one voice (mono and duophonic run at twice the host rate; Poly 4 at the host rate, to keep four
// voices affordable on the MPC, with a little more aliasing):
//   keys -> pitch (BIG: one key; SMALL: VCO1 the lowest held key, VCO2 the highest) -> glide
//   VCO1 (saw, square)  VCO2 (triangle, saw, sine, pulse; hard sync to VCO1)  VCO3 (saw, pulse; BIG only)  noise
//   ring mod (BIG: a multiplier; SMALL: exclusive-or of the two pulses)
//   -> mixer -> four-pole low-pass (two BIG types; SMALL I is two-pole) -> high-pass (SMALL) -> VCA -> out
//   ADSR, AR, sample and hold with lag, envelope follower, inverter and electronic switch feed the sources.
//
// The patch bay: src[] holds every source; each destination reads src[cord] when a cord is set and its built-in source
// otherwise. A source computed later in the same sample is read one (oversampled) sample late, about 11 microseconds.
#pragma once
#include "sz_params.h"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>

namespace sz {

constexpr int kVoices = 4, kTick = 16, kOs = 2;
constexpr float kPi = 3.14159265358979f;

inline float clampf(float x, float a, float b) { return x < a ? a : x > b ? b : x; }
inline int ifloor(float x) { const int i = (int)x; return i - ((float)i > x); }   // std::floor is a library call
inline float exp2f_(float x)                                  // 2^x, error under 0.01 cent over the range used
{
    x = clampf(x, -40.0f, 40.0f);
    const int f = ifloor(x);
    const float r = x - (float)f;
    const float p = 1.0f + r * (0.69314718f + r * (0.24022651f + r * (0.05550411f + r * (0.00961813f + r * (0.00133336f + r * 0.00015404f)))));
    union { uint32_t u; float f; } k;
    k.u = (uint32_t)(f + 127) << 23;
    return k.f * p;
}
inline float softsat(float x)                                 // tanh-like, exact slope 1 at zero
{
    x = clampf(x, -3.0f, 3.0f);
    return x * (27.0f + x * x) / (27.0f + 9.0f * x * x);
}
inline float sin01(float ph)                                  // sine of a 0..1 phase
{
    float x = ph - (float)ifloor(ph);
    x = x < 0.5f ? x : x - 1.0f;                              // -0.5 .. 0.5
    if (x > 0.25f) x = 0.5f - x; else if (x < -0.25f) x = -0.5f - x;
    const float t = x * 6.28318531f, t2 = t * t;
    return t * (1.0f - t2 * (1.0f / 6.0f - t2 * (1.0f / 120.0f - t2 * (1.0f / 5040.0f - t2 / 362880.0f))));
}
inline float tri01(float ph) { return ph < 0.5f ? 4.0f * ph - 1.0f : 3.0f - 4.0f * ph; }

// 2^x that remembers its last answer: most pitches and cutoffs hold still for many samples. Same result, less work.
struct Exp2Held
{
    float x = 0.0f, y = 1.0f;
    float operator()(float a) { if (a != x) { x = a; y = exp2f_(a); } return y; }
};

// ---------------------------------------------------------------- oscillator
// All four waves of one oscillator. Steps (wraps, pulse edges, sync resets) are corrected with a two-point polynomial
// step, so the output runs one sample behind the phase.
struct Osc
{
    float ph = 0.0f;
    float zs = 0, zp = 0, zt = 0, zn = 0;                     // saw, pulse, triangle, sine waiting to go out
    float saw = 0, pulse = 0, tri = 0, sine = 0;
    bool wrapped = false; float since = 0;                    // for the sync slave
    bool wantTri = false, wantSine = false;                   // only the second oscillator's are wired anywhere

    static void step(float& out, float& next, float h, float t)   // a jump of h, t samples ago (0..1)
    {
        out += h * 0.5f * t * t;
        next -= h * 0.5f * (1.0f - t) * (1.0f - t);
    }

    void run(float dt, float pw, bool sync, float syncSince)
    {
        dt = clampf(dt, 0.0f, 0.45f);
        pw = clampf(pw, 0.02f, 0.98f);
        saw = zs; pulse = zp; tri = zt; sine = zn;
        float ns = 0, np = 0, nt = 0, nn = 0;                  // corrections for the sample being made
        const float p0 = ph;
        float p1 = ph + (sync ? dt * (1.0f - syncSince) : dt);  // up to the reset, if there is one
        const float lag = sync ? syncSince : 0.0f;
        wrapped = false;
        if (p0 < pw && p1 >= pw && dt > 0.0f) step(pulse, np, -2.0f, clampf((p1 - pw) / dt + lag, 0.0f, 1.0f));
        if (p1 >= 1.0f)
        {
            const float t = clampf((p1 - 1.0f) / (dt > 1e-9f ? dt : 1e-9f) + lag, 0.0f, 1.0f);
            p1 -= 1.0f;
            step(saw, ns, -2.0f, t);
            step(pulse, np, 2.0f, t);
            if (p1 >= pw) step(pulse, np, -2.0f, clampf((p1 - pw) / dt + lag, 0.0f, 1.0f));
            wrapped = true; since = t;
        }
        if (sync)
        {
            const float q = syncSince * dt;
            step(saw, ns, (2.0f * 0.0f - 1.0f) - (2.0f * p1 - 1.0f), syncSince);
            step(pulse, np, 1.0f - (p1 < pw ? 1.0f : -1.0f), syncSince);
            if (wantTri) step(tri, nt, tri01(0.0f) - tri01(p1), syncSince);
            if (wantSine) step(sine, nn, 0.0f - sin01(p1), syncSince);
            p1 = q;
            if (p1 >= pw) step(pulse, np, -2.0f, clampf((p1 - pw) / (dt > 1e-9f ? dt : 1e-9f), 0.0f, 1.0f));
        }
        ph = p1;
        zs = 2.0f * ph - 1.0f + ns;
        zp = (ph < pw ? 1.0f : -1.0f) + np;
        if (wantTri) zt = tri01(ph) + nt;
        if (wantSine) zn = sin01(ph) + nn;
    }
};

// ---------------------------------------------------------------- envelopes
struct Env
{
    float v = 0.0f;
    int stage = 0;                                            // 0 idle, 1 attack, 2 decay / sustain, 3 release
    void trigger() { stage = 1; }
    float run(bool gate, float a, float d, float s, float r)
    {
        if (!gate) { if (stage != 0) stage = 3; }
        else if (stage == 0 || stage == 3) stage = 1;
        if (stage == 1) { v += (1.3f - v) * a; if (v >= 1.0f) { v = 1.0f; stage = 2; } }
        else if (stage == 2) v += (s - v) * d;
        else if (stage == 3) { v -= v * r; if (v < 1e-5f) { v = 0.0f; stage = 0; } }
        return v;
    }
};

// ---------------------------------------------------------------- filters
// type: 0 = BIG early (transistor ladder), 1 = BIG late (cascade), 2 = SMALL I (two-pole), 3 = SMALL II (ladder),
// 4 = SMALL III (cascade)
struct Filter
{
    float s[4] = {0, 0, 0, 0};
    void clear() { s[0] = s[1] = s[2] = s[3] = 0.0f; }

    static float maxHz(int type)
    {
        static const float m[5] = {18000.0f, 11000.0f, 16000.0f, 16000.0f, 12500.0f};
        return m[type];
    }

    float run(float x, float g, float reso, int type)
    {
        if (type == 2)
        {
            // two-pole state variable: resonance from Q 0.5 to self-oscillation
            const float inv = 1.0f - reso;
            const float k = 2.0f * inv * inv - 0.012f;
            const float a1 = 1.0f / (1.0f + g * (g + k));
            const float v3 = x - s[1];
            const float v1 = a1 * (s[0] + g * v3);
            const float v2 = s[1] + g * v1;
            s[0] = 2.0f * v1 - s[0];
            s[1] = 2.0f * v2 - s[1];
            if (s[0] > 0.6f || s[0] < -0.6f) s[0] = (s[0] > 0 ? 0.6f : -0.6f) + 0.5f * softsat((s[0] - (s[0] > 0 ? 0.6f : -0.6f)) * 2.0f) * 0.5f;
            return v2;
        }
        const bool casc = type == 1 || type == 4;
        const float k = reso * (casc ? 6.2f : 5.0f);
        const float comp = 1.0f + k * (casc ? 0.14f : 0.34f);
        const float a = 1.0f / (1.0f + g), G = g * a, G2 = G * G;
        const float S = (G2 * G * s[0] + G2 * s[1] + G * s[2] + s[3]) * a;
        float u = (x * comp - k * S) / (1.0f + k * G2 * G2);
        u = softsat(u);
        float y = u;
        for (int i = 0; i < 4; ++i)
        {
            const float v = (y - s[i]) * G;
            y = v + s[i];
            s[i] = y + v;
            if (casc && i == 1) y = softsat(y * 1.3f) * (1.0f / 1.3f);   // the harder, more nasal later types
        }
        return y;
    }
};

// ---------------------------------------------------------------- what the engine needs, worked out from the patch
struct Ctl
{
    bool small = false;
    int voices = 1, os = 2;                                   // os: voice samples per host sample
    int cord[DestCount] = {};
    bool lf1 = false, lf2 = false, lf3 = false, sync = false, envRepeat = false, arRepeat = false, keysSample = false, singleTrig = false;
    int w1 = 0, w2 = 0, sfm1a = 0, sfm1b = 0, sfm2a = 0, sfm2b = 0, spw1 = 0, spw2 = 0, snr = 0, skb = 0, smod = 0, senv = 0, svca = 0, sha = 0, shb = 0;
    int ftype = 0, prio = 0;

    float pitch1 = 0, pitch2 = 0, pitch3 = 0;                 // semitones added to the key
    float lfHz1 = 1, lfHz2 = 1, lfHz3 = 1;
    float pw1 = 0.5f, pw2 = 0.5f, pw3 = 0.5f, pwm1 = 0, pwm2 = 0;
    float fm[9] = {};                                         // octaves at full source
    float cutOct = 0, reso = 0, kbd = 0, eamt = 0, cv3 = 0, hpG = 0, drive = 1, driveOut = 1;
    float att = 0, dec = 0, sus = 0, rel = 0, aratt = 0, arrel = 0;
    float lfoHz = 5, lfoBeats = 0, shaL = 0, shbL = 0, shLev = 1, lag = 0, vpofs = 0, vpkbd = 0;
    float glide = 0, vel = 0, drift = 0;
    float noiseW = 1, noiseP = 0, noiseL = 0;
    // levels, ramped sample by sample
    enum { mRing, m1, m2, m3, mN, rA, rB, gain, vaar, vaad, vring, mxf, mxa, drv, drvOut, Levels };
    float level[Levels] = {};
};

inline float timeCoef(float seconds, float fs, float taus) { return 1.0f - std::exp(-taus / (seconds * fs)); }

inline void derive(const Patch& p, float rate, Ctl& c)        // rate = the host rate
{
    auto pick = [&](int i) { return (int)(p[(size_t)i] + 0.5f); };
    c.small = pick(k_machine) == 1;
    c.voices = pick(k_voices) == 1 ? kVoices : 1;
    c.os = c.voices > 1 ? 1 : kOs;
    const float fs = rate * (float)c.os;
    c.prio = pick(k_prio);
    c.singleTrig = pick(k_trig) == 1;
    for (int j = 0; j < DestCount; ++j) c.cord[j] = c.small ? 0 : pick(kCord0 + j);
    c.lf1 = pick(k_r1) == 1; c.lf2 = pick(k_r2) == 1; c.lf3 = pick(k_r3) == 1;
    c.sync = p[k_sync] >= 0.5f;
    c.w1 = pick(k_w1); c.w2 = pick(k_w2);
    c.sfm1a = pick(k_sfm1a); c.sfm1b = pick(k_sfm1b); c.sfm2a = pick(k_sfm2a); c.sfm2b = pick(k_sfm2b);
    c.spw1 = pick(k_spw1); c.spw2 = pick(k_spw2); c.snr = pick(k_snr); c.skb = pick(k_skb); c.smod = pick(k_smod);
    c.senv = pick(k_senv); c.svca = pick(k_svca); c.sha = pick(k_sha); c.shb = pick(k_shb);
    c.keysSample = c.small && pick(k_shtrig) == 1;
    c.envRepeat = pick(k_egate) == 1; c.arRepeat = pick(k_rgate) == 1;
    c.ftype = c.small ? 2 + pick(k_fsmall) : pick(k_fbig);

    c.pitch1 = p[k_c1] + p[k_f1] * 0.01f;
    c.pitch2 = p[k_c2] + p[k_f2] * 0.01f;
    c.pitch3 = p[k_c3] + p[k_f3] * 0.01f;
    const float lo = c.small ? 0.2f : 0.03f, span = c.small ? 100.0f : 1000.0f;
    auto lfHz = [&](float pitch) { return lo * std::pow(span, clampf((pitch + 36.0f) / 72.0f, 0.0f, 1.0f)); };
    c.lfHz1 = lfHz(c.pitch1); c.lfHz2 = lfHz(c.pitch2); c.lfHz3 = lfHz(c.pitch3);
    c.pw1 = p[k_pw1] * 0.01f; c.pw2 = p[k_pw2] * 0.01f; c.pw3 = p[k_pw3] * 0.01f;
    c.pwm1 = p[k_pwm1] * 0.01f; c.pwm2 = p[k_pwm2] * 0.01f;

    auto sq = [&](int i) { const float v = p[(size_t)i] * 0.01f; return v * v; };
    if (c.small)
    {
        c.fm[0] = sq(k_fm1a) * (c.sfm1a ? 1.5f : 0.5f);
        c.fm[1] = sq(k_fm1b) * (c.sfm1b ? 9.0f : 2.0f);
        c.fm[2] = 0.0f;
        c.fm[3] = sq(k_fm2a) * (c.sfm2a ? 2.0f : 0.5f);
        c.fm[4] = sq(k_fm2b) * (c.sfm2b ? 9.0f : 2.0f);
        c.fm[5] = c.fm[6] = c.fm[7] = c.fm[8] = 0.0f;
    }
    else
    {
        static const float depth[3] = {4.0f, 6.0f, 1.0f};
        for (int i = 0; i < 9; ++i) c.fm[i] = sq(k_fm1a + i) * depth[i % 3];
    }
    c.cutOct = std::log2(p[k_cutoff]);
    c.reso = p[k_reso] * 0.01f;
    c.kbd = p[k_kbd] * 0.01f;
    c.eamt = p[k_eamt] * 0.01f;
    c.cv3 = p[k_cv3] * 0.01f;
    const float hg = std::tan(kPi * clampf(p[k_hpf], 16.0f, 16000.0f) / fs);
    c.hpG = hg / (1.0f + hg);
    const float d = p[k_drive] * 0.01f;
    c.drive = 1.0f + 5.0f * d * d;
    c.driveOut = 1.0f / (1.0f + 1.6f * d * d);

    const float tx = 1.0f + (float)(c.small ? 0 : pick(k_envx));
    // attack: toward 1.3, so 1.0 is reached after the set time; decay and release: four time constants in the set time
    c.att = timeCoef(p[k_att] * 0.001f * tx, fs, 1.4663f);
    c.dec = timeCoef(p[k_dec] * 0.001f * tx, fs, 4.0f);
    c.sus = p[k_sus] * 0.01f;
    c.rel = timeCoef(p[k_rel] * 0.001f * tx, fs, 4.0f);
    c.aratt = timeCoef(p[k_aratt] * 0.001f, fs, 1.4663f);
    c.arrel = timeCoef(p[k_arrel] * 0.001f, fs, 4.0f);

    c.lfoHz = p[k_lfo];
    static const float beats[8] = {0.0f, 4.0f, 2.0f, 1.0f, 0.5f, 1.0f / 3.0f, 0.25f, 0.125f};
    c.lfoBeats = beats[pick(k_lsync) & 7];
    c.shaL = p[k_sha_l] * 0.01f; c.shbL = p[k_shb_l] * 0.01f; c.shLev = p[k_shlev] * 0.01f;
    const float lg = p[k_lag] * 0.01f;
    c.lag = timeCoef(0.0005f + 0.5f * lg * lg, fs, 1.0f);
    c.vpofs = p[k_vpofs] * 0.01f; c.vpkbd = p[k_vpkbd] * 0.01f;
    const float gl = p[k_glide] * 0.01f;
    c.glide = gl <= 0.0f ? 0.0f : 12.0f / (1.5f * gl * gl * fs);   // semitones per sample (up to 1.5 s an octave)
    c.vel = p[k_vel] * 0.01f;
    c.drift = p[k_drift] * 0.01f;
    const float n = clampf(p[k_ncol] * 0.02f, 0.0f, 2.0f);
    c.noiseW = clampf(1.0f - n, 0.0f, 1.0f);
    c.noiseP = n <= 1.0f ? n : 2.0f - n;
    c.noiseL = clampf(n - 1.0f, 0.0f, 1.0f);

    auto lv = [&](int i) { const float v = p[(size_t)i] * 0.01f; return v * v; };   // audio faders: square law
    c.level[Ctl::mRing] = lv(k_mring);
    c.level[Ctl::m1] = lv(k_m1);
    c.level[Ctl::m2] = lv(k_m2);
    c.level[Ctl::m3] = c.small ? 0.0f : lv(k_m3);
    c.level[Ctl::mN] = lv(k_mn);
    c.level[Ctl::rA] = lv(k_ra);
    c.level[Ctl::rB] = lv(k_rb);
    c.level[Ctl::gain] = lv(k_gain);
    c.level[Ctl::vaar] = c.small ? 0.0f : lv(k_vaar);
    c.level[Ctl::vaad] = lv(k_vaad);
    c.level[Ctl::vring] = c.small ? 0.0f : lv(k_vring);
    c.level[Ctl::mxf] = c.small ? 0.0f : lv(k_mxf);
    c.level[Ctl::mxa] = c.small ? 1.0f : lv(k_mxa);
    c.level[Ctl::drv] = c.drive;                              // ramped like the levels, so turning Drive does not step
    c.level[Ctl::drvOut] = c.driveOut;
    // a switch the other machine owns must not look like a change of wiring (it would fade the sound for nothing)
    if (c.small) c.lf3 = false;
    else
    {
        c.w1 = c.w2 = c.sfm1a = c.sfm1b = c.sfm2a = c.sfm2b = c.spw1 = c.spw2 = c.snr = c.skb = c.smod = 0;
        c.senv = c.svca = c.sha = c.shb = 0;
        c.keysSample = false;
    }
}

// ---------------------------------------------------------------- shared by all voices, one value per oversampled sample
struct Bus
{
    float noise = 0;                                          // coloured noise
    float lfoSine = 0, lfoSquare = 0;                          // square: 0 or 1
    bool clockEdge = false;
    float wheel = 0, bend = 0, tune = 0;                      // bend and tune in semitones
};

// ---------------------------------------------------------------- voice
struct Voice
{
    Osc o1, o2, o3;
    Exp2Held x1h, x2h, x3h, xfc;                              // the three pitches and the cutoff
    float gAt = -1.0f, gIs = 0.0f;                            // the filter's last frequency and its tan()
    Filter filt;
    Env adsr, ar;
    float src[SourceCount] = {};
    bool gate = false, trig = false;
    int note = 60;                                            // Poly 4: this voice's key
    float key1 = 60, key2 = 60;                               // wanted pitches
    float cur1 = 60, cur2 = 60;                               // glided pitches
    float velocity = 0.8f, vgS = 1.0f;                          // velocity and the glided loudness from it
    uint32_t age = 0;
    float hold = 0, lagS = 0, lagSh = 0, follow = 0, hpS = 0, ringDc = 0, ringIn = 0;
    float drift[3] = {0, 0, 0}, driftTo[3] = {0, 0, 0};
    uint32_t rnd = 0x1234567u;
    bool live = false;                                        // anything to hear

    float rand11() { rnd ^= rnd << 13; rnd ^= rnd >> 17; rnd ^= rnd << 5; return (float)(int32_t)rnd * (1.0f / 2147483648.0f); }

    void clear()
    {
        o1 = Osc(); o2 = Osc(); o3 = Osc(); o2.ph = 0.31f; o3.ph = 0.67f; o2.wantTri = o2.wantSine = true;
        filt.clear(); x1h = x2h = x3h = xfc = Exp2Held(); gAt = -1.0f; adsr = Env(); ar = Env();
        for (float& s : src) s = 0.0f;
        gate = trig = false; vgS = 1.0f; hold = lagS = lagSh = follow = hpS = ringDc = ringIn = 0.0f; live = false; age = 0;
    }
    void slowStep()                                           // once a tick: the oscillators' small wander
    {
        for (int i = 0; i < 3; ++i)
        {
            if (std::fabs(drift[i] - driftTo[i]) < 0.05f) driftTo[i] = rand11();
            drift[i] += (driftTo[i] - drift[i]) * 0.0012f;
        }
    }

    // One oversampled sample. vca = the loudness control (for the idle test); returns the VCF and VCA outputs.
    void run(const Ctl& c, const Bus& b, const float* lv, float invFs, float& vcfOut, float& vcaOut)
    {
        // ---- keys and envelopes
        if (c.glide <= 0.0f) { cur1 = key1; cur2 = key2; }
        else
        {
            cur1 += clampf(key1 - cur1, -c.glide, c.glide);
            cur2 += clampf(key2 - cur2, -c.glide, c.glide);
        }
        const bool clockHigh = b.lfoSquare > 0.5f;
        if (trig) { adsr.trigger(); trig = false; }
        if (c.envRepeat && b.clockEdge && gate) adsr.trigger();
        const float e = adsr.run(c.envRepeat ? gate && clockHigh : gate, c.att, c.dec, c.sus, c.rel);
        const float a = ar.run(c.arRepeat ? gate && clockHigh : gate, c.aratt, c.arrel, 1.0f, c.arrel);
        src[s_ADSR] = e;
        src[s_AR] = a;
        src[s_Clock] = b.lfoSquare;
        src[s_Noise] = b.noise;
        src[s_Wheel] = b.wheel;
        src[s_Velocity] = velocity;
        src[s_KeyCV] = (cur1 - 60.0f) * (1.0f / 30.0f);
        src[s_KeyHigh] = (cur2 - 60.0f) * (1.0f / 30.0f);

        auto in = [&](int d) { const int k = c.cord[d]; return src[k ? k : kNormalled[d]]; };

        // ---- oscillators
        float fm1, fm2, fm3 = 0.0f, pwm1, pwm2;
        if (c.small)
        {
            const float shm = src[s_SH];
            fm1 = c.fm[0] * (c.sfm1a ? b.lfoSquare : b.lfoSine) + c.fm[1] * (c.sfm1b ? e : shm);
            fm2 = c.fm[3] * (c.sfm2a ? shm : b.lfoSine) + c.fm[4] * (c.sfm2b ? e : shm);
            pwm1 = c.pwm1 * (c.spw1 ? 0.45f * e : 0.15f * b.lfoSine);
            pwm2 = c.pwm2 * (c.spw2 ? 0.45f * e : 0.15f * b.lfoSine);
        }
        else
        {
            fm1 = c.fm[0] * in(d_fm1) + c.fm[1] * e + c.fm[2] * src[s_VCO2Sine];
            fm2 = c.fm[3] * in(d_fm2) + c.fm[4] * e + c.fm[5] * src[s_VCO1Sqr];
            fm3 = c.fm[6] * in(d_fm3) + c.fm[7] * e + c.fm[8] * src[s_VCO2Sine];
            pwm1 = 0.0f;
            pwm2 = c.pwm2 * 0.45f * in(d_pwm);
        }
        const float vib = b.wheel * b.lfoSine * 0.5f + b.bend + b.tune;
        auto hz = [&](Exp2Held& held, bool lf, float lfHz, float key, float pitch, float fmOct, float drf)
        {
            if (lf) return lfHz * held(fmOct);
            return 440.0f * held((key + pitch + vib + drf * c.drift * 0.06f - 69.0f) * (1.0f / 12.0f) + fmOct);
        };
        o1.run(hz(x1h, c.lf1, c.lfHz1, cur1, c.pitch1, fm1, drift[0]) * invFs, c.pw1 + pwm1, false, 0.0f);
        o2.run(hz(x2h, c.lf2, c.lfHz2, c.small ? cur2 : cur1, c.pitch2, fm2, drift[1]) * invFs, c.pw2 + pwm2,
               c.sync && o1.wrapped, o1.since);
        src[s_VCO1Saw] = o1.saw; src[s_VCO1Sqr] = o1.pulse;
        src[s_VCO2Tri] = o2.tri; src[s_VCO2Saw] = o2.saw; src[s_VCO2Sine] = o2.sine; src[s_VCO2Pulse] = o2.pulse;
        if (!c.small)
        {
            o3.run(hz(x3h, c.lf3, c.lfHz3, cur1, c.pitch3, fm3, drift[2]) * invFs, c.pw3, false, 0.0f);
            src[s_VCO3Saw] = o3.saw; src[s_VCO3Pulse] = o3.pulse;
        }

        // ---- ring modulator
        float ring;
        if (c.small) ring = -(o1.pulse * o2.pulse);          // exclusive-or of the two pulses
        else
        {
            const float m = (in(d_ra) * lv[Ctl::rA]) * (in(d_rb) * lv[Ctl::rB]);
            ringDc += m - ringIn - ringDc * 0.0004f;          // audio coupling: no direct current
            ringIn = m;
            ring = ringDc;
        }
        src[s_RingMod] = ring;

        // ---- sample and hold, lag, follower, inverter, switch
        const bool sample = c.keysSample ? false : b.clockEdge;
        if (sample)
        {
            if (c.small) hold = c.shaL * (c.sha ? o1.pulse : o1.saw) + c.shbL * (c.shb ? o2.pulse : b.noise);
            else hold = in(d_sh) * c.shLev;
            hold = clampf(hold, -1.0f, 1.0f);
        }
        if (c.small) { lagSh += (hold - lagSh) * c.lag; src[s_SH] = lagSh; }
        else src[s_SH] = hold;
        lagS += (in(d_lag) - lagS) * c.lag;
        src[s_Lag] = lagS;
        src[s_Inverter] = clampf(c.vpofs - lagS - c.vpkbd * src[s_KeyCV], -1.0f, 1.0f);
        src[s_ESwitch] = clockHigh ? in(d_esw) : src[s_SH];

        // ---- mixer
        float mix;
        if (c.small)
        {
            mix = lv[Ctl::mN] * (c.snr ? ring : b.noise) + lv[Ctl::m1] * (c.w1 ? o1.pulse : o1.saw)
                + lv[Ctl::m2] * (c.w2 ? o2.pulse : o2.saw) + lv[Ctl::mRing] * ring;
        }
        else
        {
            mix = lv[Ctl::mRing] * in(d_in1) + lv[Ctl::m1] * o1.pulse + lv[Ctl::m2] * o2.pulse + lv[Ctl::m3] * o3.saw
                + lv[Ctl::mN] * in(d_in5);
        }
        const float am = std::fabs(mix);
        follow += (am - follow) * (am > follow ? 70.0f : 23.0f) * invFs;    // about 10 ms up, 30 ms down
        src[s_Follower] = clampf(follow, 0.0f, 1.0f);

        // ---- filter
        float oct = c.cutOct + c.vel * (velocity - 0.7f) * 2.0f;
        if (c.small)
        {
            oct += c.kbd * (c.skb ? src[s_SH] * 3.0f : (cur1 - 60.0f) * (1.0f / 12.0f));
            oct += c.cv3 * 4.0f * (c.smod ? b.lfoSine : src[s_SH]);
            oct += c.eamt * 8.0f * (c.senv ? a : e);
        }
        else
        {
            oct += c.kbd * (cur1 - 60.0f) * (1.0f / 12.0f) + c.eamt * 8.0f * in(d_cv2) + c.cv3 * 4.0f * in(d_cv3);
        }
        float fc = xfc(oct);
        const float top = std::min(Filter::maxHz(c.ftype), 0.36f / invFs);
        fc = clampf(fc, 10.0f, top);
        const float x = kPi * fc * invFs;
        if (x != gAt)
        {
            const float x2 = x * x;
            gAt = x;
            gIs = x * (1.0f + x2 * (0.33333333f + x2 * (0.13333333f + x2 * (0.05396825f + x2 * 0.0218695f))));
        }
        const float g = gIs;
        const float drive = lv[Ctl::drv] * 0.55f;
        vcfOut = filt.run(mix * drive + b.noise * 2e-5f, g, c.reso, c.ftype) * (lv[Ctl::drvOut] / 0.55f);
        src[s_VCFOut] = vcfOut;

        // ---- high-pass (SMALL) and amplifier
        float x1 = vcfOut;
        if (c.small)
        {
            const float v = (x1 - hpS) * c.hpG;
            const float low = v + hpS;
            hpS = low + v;
            x1 -= low;
        }
        float ctl, sig;
        vgS += (1.0f - c.vel * (1.0f - velocity) - vgS) * 0.004f;
        const float vg = vgS;
        if (c.small)
        {
            const float env = c.svca ? e : a;
            ctl = lv[Ctl::gain] + lv[Ctl::vaad] * env * std::sqrt(env) * vg;
            sig = x1;
        }
        else
        {
            const float cv = clampf(in(d_vacv), 0.0f, 1.0f);
            ctl = lv[Ctl::gain] + (lv[Ctl::vaar] * cv + lv[Ctl::vaad] * e * e * std::sqrt(e)) * vg;
            sig = (c.cord[d_vain] ? src[c.cord[d_vain]] : x1) + lv[Ctl::vring] * ring;
        }
        ctl = clampf(ctl, 0.0f, 1.2f);
        vcaOut = sig * ctl;
        src[s_VCAOut] = vcaOut;
        live = gate || e > 1e-4f || a > 1e-4f || ctl > 1e-5f;
    }
};

} // namespace sz
